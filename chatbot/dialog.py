"""Conversation engine: slot filling, search, and lead capture."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .extractor import Entities, extract
from .leads import LeadStore, extract_email, is_skip, normalize_phone, parse_name, score_lead
from .llm import LLMClient
from .search import PropertyIndex, describe

GREETING = (
    "Hi! I'm the Property Assistant. I can help you find a property in Doha to rent or buy. "
    "Are you looking to rent or buy?"
)
HELP = (
    "I can search listings and arrange a viewing with an agent. Try something like "
    "\"2 bedroom apartment in Lusail to rent under 12000\", say \"show more\" for more results, "
    "or \"book a viewing for #5\". Say \"start over\" to reset."
)

_RESET_RE = re.compile(r"\b(start over|reset|new search|restart)\b", re.I)
_GREETING_RE = re.compile(r"^\s*(hi|hello|hey|salam|assalam\w*|good (morning|afternoon|evening))\b", re.I)
_THANKS_RE = re.compile(r"\b(thanks|thank you|shukran)\b", re.I)
_BYE_RE = re.compile(r"^\s*(bye|goodbye|see you)\b", re.I)
_HELP_RE = re.compile(r"\b(help|what can you do)\b", re.I)
_VIEWING_RE = re.compile(
    r"\b(viewing|view it|visit|book|schedule|arrange|call me|contact me|speak to|talk to|agent)\b", re.I
)
_MORE_RE = re.compile(r"\b(show more|more options|more results|next|other options|anything else)\b", re.I)
_CANCEL_RE = re.compile(r"\b(cancel|never mind|nevermind|stop)\b", re.I)
_ANY_RE = re.compile(r"\b(any|anything|no preference|doesn'?t matter|skip|not sure|flexible)\b", re.I)
_ORDINALS = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2}


@dataclass
class Session:
    """State for one conversation."""

    filters: dict = field(default_factory=dict)
    stage: str = "search"  # search | lead_name | lead_phone | lead_email
    awaiting: Optional[str] = None
    asked: set = field(default_factory=set)
    shown_ids: list = field(default_factory=list)
    offset: int = 0
    selected: Optional[int] = None
    lead: dict = field(default_factory=dict)
    history: list = field(default_factory=list)


@dataclass
class Reply:
    text: str
    properties: list = field(default_factory=list)
    stage: str = "search"


class Chatbot:
    def __init__(self, index: PropertyIndex, lead_store: LeadStore,
                 llm: Optional[LLMClient] = None, page_size: int = 3):
        self.index = index
        self.leads = lead_store
        self.llm = llm
        self.page_size = page_size

    # ------------------------------------------------------------------ public
    def new_session(self) -> Session:
        return Session()

    def handle(self, session: Session, message: str) -> Reply:
        text = (message or "").strip()
        if not text:
            return Reply("Please type a message and I'll help you find a property.", stage=session.stage)
        session.history.append(("user", text))
        reply = self._route(session, text)
        reply.stage = session.stage
        session.history.append(("bot", reply.text))
        return reply

    # ----------------------------------------------------------------- routing
    def _route(self, session: Session, text: str) -> Reply:
        if _RESET_RE.search(text):
            fresh = Session(history=session.history)
            session.__dict__.update(fresh.__dict__)
            return Reply(GREETING)

        if session.stage.startswith("lead_"):
            return self._lead_step(session, text)

        entities = self._entities_with_context(session, text)

        if _VIEWING_RE.search(text) and not entities.budget_max:
            return self._start_viewing(session, text)
        if _MORE_RE.search(text) and session.shown_ids:
            return self._show_results(session, advance=True)
        if entities:
            session.filters.update(entities.as_dict())
            session.awaiting = None
            return self._search_or_ask(session)
        if session.awaiting and _ANY_RE.search(text):
            session.asked.add(session.awaiting)
            session.awaiting = None
            return self._search_or_ask(session)

        if _GREETING_RE.match(text):
            return Reply(GREETING)
        if _THANKS_RE.search(text):
            return Reply("You're welcome! Let me know if you'd like to see more options or book a viewing.")
        if _BYE_RE.match(text):
            return Reply("Goodbye! Come back any time you'd like to look at properties.")
        if _HELP_RE.search(text):
            return Reply(HELP)
        return self._fallback(session, text)

    def _entities_with_context(self, session: Session, text: str) -> Entities:
        """Extract entities, using the question we just asked to read bare answers."""
        entities = extract(text)
        if session.awaiting == "bedrooms" and entities.bedrooms is None:
            if re.fullmatch(r"\s*[1-8]\s*", text):
                entities.bedrooms = int(text)
        if session.awaiting == "purpose" and entities.purpose is None:
            if re.fullmatch(r"\s*(rent|buy)\s*", text, re.I):
                entities.purpose = text.strip().lower()
        return entities

    def _fallback(self, session: Session, text: str) -> Reply:
        if self.llm:
            answer = self.llm.answer(text, self.index.listings, session.history)
            if answer:
                return Reply(answer)
        return Reply("Sorry, I didn't catch that. " + HELP)

    # ------------------------------------------------------------------ search
    def _search_or_ask(self, session: Session) -> Reply:
        f = session.filters
        if "purpose" not in f:
            session.awaiting = "purpose"
            return Reply("Are you looking to rent or buy?")
        if "budget_max" not in f and "budget_max" not in session.asked:
            session.awaiting = "budget_max"
            unit = "per month" if f["purpose"] == "rent" else "in total"
            return Reply(f"What is your maximum budget in QAR {unit}? (say \"any\" to skip)")
        if "bedrooms" not in f and "bedrooms" not in session.asked:
            session.awaiting = "bedrooms"
            return Reply("How many bedrooms do you need? (say \"any\" to skip)")
        session.asked.update({"budget_max", "bedrooms"})
        session.offset = 0
        return self._show_results(session)

    def _show_results(self, session: Session, advance: bool = False) -> Reply:
        matches = self.index.search(session.filters)
        note = ""
        if not matches and session.filters.get("budget_max"):
            matches = self.index.search(session.filters, budget_slack=1.25)
            if matches:
                note = "Nothing fits your budget exactly, but these are slightly above it. "
        if not matches:
            return Reply(
                "I couldn't find a match. Try a higher budget, a different area, or say \"start over\"."
            )
        if advance:
            session.offset += self.page_size
            if session.offset >= len(matches):
                session.offset = 0
                note = "That's all the matches, starting again from the top. "
        page = matches[session.offset: session.offset + self.page_size]
        session.shown_ids = [m.property["id"] for m in page]
        lines = [f"{i}. {describe(m.property)} ({', '.join(m.reasons)})" if m.reasons
                 else f"{i}. {describe(m.property)}" for i, m in enumerate(page, 1)]
        text = (
            f"{note}Here are the best matches:\n" + "\n".join(lines) +
            "\n\nSay \"show more\" for other options, refine (for example \"in West Bay\"), "
            "or \"book a viewing for #<number>\"."
        )
        return Reply(text, properties=[m.property for m in page])

    # ------------------------------------------------------------ lead capture
    def _resolve_reference(self, session: Session, text: str) -> Optional[int]:
        match = re.search(r"#\s*(\d+)|\b(?:number|no\.?|property|listing|option)\s*(\d+)\b", text, re.I)
        if match:
            prop_id = int(match.group(1) or match.group(2))
            if self.index.get(prop_id):
                return prop_id
        for word, position in _ORDINALS.items():
            if re.search(rf"\b{word}\b", text, re.I) and position < len(session.shown_ids):
                return session.shown_ids[position]
        if len(session.shown_ids) == 1:
            return session.shown_ids[0]
        return None

    def _start_viewing(self, session: Session, text: str) -> Reply:
        if not session.shown_ids and not re.search(r"#\s*\d+", text):
            return Reply("Happy to arrange a viewing. Let's find a property first. Are you looking to rent or buy?")
        selected = self._resolve_reference(session, text)
        if selected is None:
            return Reply("Which property would you like to view? Reply with its number, for example \"#5\".")
        session.selected = selected
        session.stage = "lead_name"
        return Reply(f"Great choice: {describe(self.index.get(selected))}. May I have your name?")

    def _lead_step(self, session: Session, text: str) -> Reply:
        if _CANCEL_RE.search(text):
            session.stage, session.lead = "search", {}
            return Reply("No problem, I've cancelled that. You can keep searching or say \"book a viewing\" later.")

        if session.stage == "lead_name":
            name = parse_name(text)
            if not name:
                return Reply("Sorry, I didn't catch your name. What should the agent call you?")
            session.lead["name"] = name
            session.stage = "lead_phone"
            return Reply(f"Thanks, {name}. What's the best phone number to reach you? (Qatar numbers are 8 digits)")

        if session.stage == "lead_phone":
            phone = normalize_phone(text)
            if not phone:
                return Reply("That doesn't look like a valid phone number. Please enter 8 digits, or include your country code with +.")
            session.lead["phone"] = phone
            session.stage = "lead_email"
            return Reply("Got it. What's your email address? (say \"skip\" if you prefer not to share)")

        # lead_email
        email = None
        if not is_skip(text):
            email = extract_email(text)
            if not email:
                return Reply("That email doesn't look right. Please try again, or say \"skip\".")
        return self._finish_lead(session, email)

    def _finish_lead(self, session: Session, email: Optional[str]) -> Reply:
        lead = session.lead
        score, label = score_lead(session.filters, session.selected, lead.get("phone"), email)
        lead_id = self.leads.save(lead["name"], lead["phone"], email, session.filters,
                                  session.selected, score, label)
        prop = self.index.get(session.selected)
        session.stage, session.lead = "search", {}
        return Reply(
            f"Thank you! An agent will contact you about #{prop['id']} in {prop['area']} shortly "
            f"(reference L{lead_id:04d}). Is there anything else I can help you with?"
        )
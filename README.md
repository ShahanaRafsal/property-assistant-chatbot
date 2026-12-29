# Property Assistant: a conversational lead-qualification chatbot

A Python chatbot for a real estate agency in Doha, Qatar. It understands free-text property requests, asks only for what is missing, ranks matching listings, and captures a qualified lead (name, phone, email, interest, lead score) for an agent to follow up.

It includes a web chat page (Flask), a terminal client, a SQLite lead store, an 81-test suite, and an **optional** LLM fallback for open-ended questions.

> **Note:** All listings in `data/properties.json` are fictional sample data. This is a portfolio project and is not affiliated with any real agency.

**Author:** Fathima Shahana

## Features

- **Entity extraction from natural language:** "2 bedroom flat in lusail to rent under 12k" becomes purpose, type, bedrooms, area and budget. Handles `12000`, `12,000`, `15k`, `2.5m` and `1.2 million`, and ignores bedroom counts, sizes, years and phone numbers that look like budgets.
- **Slot-filling dialogue:** asks only for missing details (purpose, budget, bedrooms), accepts bare answers such as "2" or "12k", and lets the user say "any" to skip.
- **Explainable ranking:** hard filters (purpose, type, budget, bedrooms within one) plus soft scoring (area, exact bedrooms, budget fit). Each result shows why it matched.
- **Graceful fallbacks:** if nothing fits the budget, it offers options up to 25% above and says so. "Show more" pages through results.
- **Lead capture with validation:** name, Qatar or international phone numbers (normalised to `+974...`), optional email. Leads are scored out of 10, labelled hot, warm or cold, and stored in SQLite.
- **Optional LLM fallback:** for questions the rules cannot parse, the bot can call an LLM grounded on the listing data. Supports Anthropic or OpenAI through environment variables. The bot works fully without it.
- **Web UI and API:** a single-page chat interface and a small JSON API with per-session state, input limits and session eviction.

## Example conversation (real output)

```
You: hi
Bot: Hi! I'm the Property Assistant. I can help you find a property in Doha to rent or buy. Are you looking to rent or buy?

You: I want to rent a flat in lusail
Bot: What is your maximum budget in QAR per month? (say "any" to skip)

You: 12k
Bot: How many bedrooms do you need? (say "any" to skip)

You: 2
Bot: Here are the best matches:
     1. #6 2-bed apartment in Lusail, QAR 11,000/month, 112 sqm, unfurnished (in Lusail, matches bedrooms, within budget)
     2. #5 1-bed apartment in Lusail, QAR 7,200/month, 70 sqm, furnished (in Lusail, one bedroom off your request, within budget)
     3. #12 2-bed apartment in Al Sadd, QAR 8,500/month, 105 sqm, unfurnished (matches bedrooms, within budget)

You: book a viewing for #6
Bot: Great choice: #6 2-bed apartment in Lusail, QAR 11,000/month, 112 sqm, unfurnished. May I have your name?

You: Sara Ahmed
Bot: Thanks, Sara Ahmed. What's the best phone number to reach you? (Qatar numbers are 8 digits)

You: 5512 3456
Bot: Got it. What's your email address? (say "skip" if you prefer not to share)

You: sara@example.com
Bot: Thank you! An agent will contact you about #6 in Lusail shortly (reference L0001).

Saved lead: name Sara Ahmed, phone +97455123456, property 6, score 10, label hot
```

## Architecture

```
 message --> extractor.py  (regex entity extraction)
                |
                v
            dialog.py      (session state, slot filling, intents, lead flow)
            /     |      \
   search.py   leads.py   llm.py (optional)
 (filter+rank) (validate,  (grounded answers
  listings)     score,      for open questions)
                SQLite)
                |
     app.py (Flask API + static/index.html)   cli.py (terminal)
```

## Project structure

```
chatbot/
  extractor.py   entity extraction (purpose, type, bedrooms, budget, area)
  search.py      property index, filtering and ranking
  dialog.py      conversation engine and lead-capture flow
  leads.py       phone/email/name validation, lead scoring, SQLite store
  llm.py         optional LLM client (Anthropic or OpenAI)
  cli.py         terminal chat
app.py           Flask app (web UI and /api/chat)
static/          chat page
data/            sample listings (fictional)
tests/           pytest suite
```

## Getting started

```bash
git clone https://github.com/ShahanaRafsal/property-assistant-chatbot.git
cd property-assistant-chatbot
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python app.py                 # web chat at http://127.0.0.1:5000
python -m chatbot.cli         # or chat in the terminal
python -m chatbot.cli --leads # list captured leads
```

### Optional: enable the LLM fallback

```bash
set ANTHROPIC_API_KEY=...     # Windows (macOS/Linux: export ANTHROPIC_API_KEY=...)
# or: set LLM_PROVIDER=openai and set OPENAI_API_KEY=...
python app.py
```

`GET /api/health` reports `llm_enabled`. With no key set, the bot uses its built-in help message instead. API keys are read from the environment only and are never stored in the repo (`.env` is git-ignored).

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

81 tests cover extraction edge cases, search and ranking, the full conversation and lead flow, validation, the Flask API (including session isolation), and the LLM client. **The LLM client is tested with mocked HTTP responses; it has not been benchmarked against live models.**

## Design decisions

- **Rules first, LLM second.** Search, filtering and lead capture are deterministic, so results are predictable, testable and cheap. The LLM is only used for questions the rules cannot handle, and its prompt restricts it to the provided listings so it does not invent prices.
- **Explainable ranking** instead of a black box, so an agent can see why a property was suggested.
- **Validation at the edge:** phone numbers are normalised before storage, messages are length-limited, and the web UI renders text with `textContent` rather than raw HTML.

## Limitations and next steps

- Extraction is regex-based, so unusual phrasing can be missed. A small ML or LLM extractor could replace it.
- Sessions are held in memory, so they reset when the server restarts. A production version would use Redis or a database.
- Listings are a static JSON file. A real deployment would read from a listings database or API.
- No authentication on the lead data. An admin view would need login and access control.
- Only English is supported. Arabic support would be a natural addition for Qatar.

## License

MIT
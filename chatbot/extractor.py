"""Rule-based entity extraction for property search messages."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

AREA_ALIASES = {
    "The Pearl": ["the pearl", "pearl qatar", "pearl", "porto arabia"],
    "Lusail": ["lusail"],
    "West Bay": ["west bay", "westbay"],
    "Al Sadd": ["al sadd", "alsadd", "sadd"],
    "Msheireb": ["msheireb", "musheireb", "mushaireb"],
    "Al Waab": ["al waab", "alwaab", "waab"],
}

PROPERTY_TYPES = {
    "apartment": ["apartment", "apartments", "flat", "flats", "studio"],
    "villa": ["villa", "villas", "house", "houses"],
    "townhouse": ["townhouse", "townhouses", "town house"],
    "penthouse": ["penthouse", "penthouses"],
}

WORD_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}

_RENT_RE = re.compile(r"\b(rent|renting|rental|rentals|lease|leasing)\b", re.I)
_BUY_RE = re.compile(r"\b(buy|buying|purchase|purchasing|sale|invest|investment)\b", re.I)

_BEDROOM_DIGIT_RE = re.compile(r"\b(\d{1,2})\s*-?\s*(?:bed(?:room)?s?|br|bhk|bd)\b", re.I)
_BEDROOM_WORD_RE = re.compile(
    r"\b(one|two|three|four|five|six)\s*-?\s*(?:bed(?:room)?s?|br|bhk)\b", re.I
)

_NUMBER_RE = re.compile(
    r"(?<![\w.@+])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(k|m|mil|million|thousand)?(?!\w)",
    re.I,
)
_UNIT_AFTER_RE = re.compile(
    r"^\s*(beds?|bedrooms?|br|bhk|bd|sqm|sqft|sq|m2|people|persons|years?|months?|%|percent)\b",
    re.I,
)
_BUDGET_CUE_RE = re.compile(
    r"(under|below|max|maximum|budget|up to|upto|within|around|about|qar|qr|less than)\s*$",
    re.I,
)
_MULTIPLIERS = {"k": 1_000, "thousand": 1_000, "m": 1_000_000, "mil": 1_000_000, "million": 1_000_000}


@dataclass
class Entities:
    """Structured filters found in a single message."""

    purpose: Optional[str] = None
    property_type: Optional[str] = None
    bedrooms: Optional[int] = None
    budget_max: Optional[int] = None
    area: Optional[str] = None

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v is not None}

    def __bool__(self) -> bool:
        return bool(self.as_dict())


def extract_purpose(text: str) -> Optional[str]:
    rent, buy = _RENT_RE.search(text), _BUY_RE.search(text)
    if rent and buy:
        return "rent" if rent.start() < buy.start() else "buy"
    if rent:
        return "rent"
    if buy:
        return "buy"
    return None


def extract_property_type(text: str) -> Optional[str]:
    lowered = text.lower()
    for canonical, words in PROPERTY_TYPES.items():
        for word in words:
            if re.search(rf"\b{re.escape(word)}\b", lowered):
                return canonical
    return None


def extract_bedrooms(text: str) -> Optional[int]:
    if re.search(r"\bstudio\b", text, re.I):
        return 0
    match = _BEDROOM_DIGIT_RE.search(text)
    if match:
        value = int(match.group(1))
        return value if 1 <= value <= 8 else None
    match = _BEDROOM_WORD_RE.search(text)
    if match:
        return WORD_NUMBERS[match.group(1).lower()]
    return None


def extract_area(text: str) -> Optional[str]:
    lowered = text.lower()
    best: Optional[tuple[int, str]] = None
    for canonical, aliases in AREA_ALIASES.items():
        for alias in aliases:
            if re.search(rf"\b{re.escape(alias)}\b", lowered):
                if best is None or len(alias) > best[0]:
                    best = (len(alias), canonical)
    return best[1] if best else None


def extract_budget(text: str) -> Optional[int]:
    """Return the first plausible budget in QAR, or None.

    Handles "12000", "12,000", "15k", "2.5m", "1.2 million".
    Ignores bedroom counts, sizes, phone-like digit runs, and bare years.
    """
    for match in _NUMBER_RE.finditer(text):
        number, suffix = match.group(1), (match.group(2) or "").lower()
        if _UNIT_AFTER_RE.match(text[match.end():]):
            continue
        digits_only = number.replace(",", "").replace(".", "")
        if not suffix and len(digits_only) >= 8:  # looks like a phone number
            continue
        value = float(number.replace(",", "")) * _MULTIPLIERS.get(suffix, 1)
        if value < 1_000:
            continue
        has_cue = bool(_BUDGET_CUE_RE.search(text[max(0, match.start() - 18):match.start()]))
        if not suffix and 1900 <= value <= 2100 and not has_cue:  # probably a year
            continue
        return int(value)
    return None


def extract(text: str) -> Entities:
    """Extract all supported entities from one message."""
    return Entities(
        purpose=extract_purpose(text),
        property_type=extract_property_type(text),
        bedrooms=extract_bedrooms(text),
        budget_max=extract_budget(text),
        area=extract_area(text),
    )
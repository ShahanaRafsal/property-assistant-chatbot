"""Property search with simple, explainable ranking."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data" / "properties.json"


@dataclass
class Match:
    property: dict
    score: float
    reasons: list[str] = field(default_factory=list)


def format_price(prop: dict) -> str:
    price = f"QAR {prop['price']:,}"
    return price + "/month" if prop["purpose"] == "rent" else price


def describe(prop: dict) -> str:
    beds = "Studio" if prop["bedrooms"] == 0 else f"{prop['bedrooms']}-bed"
    furnished = "furnished" if prop["furnished"] else "unfurnished"
    return (
        f"#{prop['id']} {beds} {prop['type']} in {prop['area']}, "
        f"{format_price(prop)}, {prop['size_sqm']} sqm, {furnished}"
    )


class PropertyIndex:
    """Loads listings and ranks them against a set of filters."""

    def __init__(self, listings: list[dict]):
        self.listings = listings
        self._by_id = {p["id"]: p for p in listings}

    @classmethod
    def from_file(cls, path: Path | str = DEFAULT_DATA) -> "PropertyIndex":
        with open(path, encoding="utf-8") as handle:
            return cls(json.load(handle))

    def get(self, property_id: int) -> Optional[dict]:
        return self._by_id.get(property_id)

    def search(self, filters: dict, budget_slack: float = 1.0) -> list[Match]:
        """Rank listings for the given filters.

        Hard filters: purpose, property type, budget (x budget_slack), and
        bedrooms within one of the request. Soft scoring: area, exact bedrooms
        and how well the price uses the budget.
        """
        matches: list[Match] = []
        budget = filters.get("budget_max")
        for prop in self.listings:
            if filters.get("purpose") and prop["purpose"] != filters["purpose"]:
                continue
            if filters.get("property_type") and prop["type"] != filters["property_type"]:
                continue
            if budget and prop["price"] > budget * budget_slack:
                continue
            wanted_beds = filters.get("bedrooms")
            if wanted_beds is not None and abs(prop["bedrooms"] - wanted_beds) > 1:
                continue

            score, reasons = 0.0, []
            if filters.get("area"):
                if prop["area"] == filters["area"]:
                    score += 3
                    reasons.append(f"in {prop['area']}")
                else:
                    score -= 1
            if wanted_beds is not None:
                if prop["bedrooms"] == wanted_beds:
                    score += 3
                    reasons.append("matches bedrooms")
                else:
                    score += 1
                    reasons.append("one bedroom off your request")
            if budget:
                ratio = prop["price"] / budget
                if ratio <= 1:
                    reasons.append("within budget")
                    if ratio >= 0.7:
                        score += 1
                else:
                    reasons.append("slightly above budget")
                    score -= 1
            matches.append(Match(prop, score, reasons))

        matches.sort(key=lambda m: (-m.score, m.property["price"]))
        return matches
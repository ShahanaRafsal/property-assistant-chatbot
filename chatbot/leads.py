"""Lead validation, scoring and storage."""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone
from typing import Optional

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_NAME_INTRO_RE = re.compile(
    r"(?:my name is|i am|i'm|this is|name is|name:)\s+([A-Za-z][A-Za-z .'-]{1,40})", re.I
)
_SKIP_RE = re.compile(r"^\s*(skip|no|none|no thanks|not now|n/a)\s*[.!]?\s*$", re.I)


def is_skip(text: str) -> bool:
    return bool(_SKIP_RE.match(text))


def normalize_phone(text: str) -> Optional[str]:
    """Return a normalised phone number or None.

    Accepts Qatar numbers (8 digits, optionally +974) and other international
    numbers written with a leading +.
    """
    cleaned = re.sub(r"[\s\-().]", "", text)
    if not re.fullmatch(r"\+?\d{8,15}", cleaned):
        return None
    if cleaned.startswith("+"):
        return cleaned
    if len(cleaned) == 8:
        return "+974" + cleaned
    if cleaned.startswith("974") and len(cleaned) == 11:
        return "+" + cleaned
    return None


def extract_email(text: str) -> Optional[str]:
    match = _EMAIL_RE.search(text)
    return match.group(0).lower() if match else None


def parse_name(text: str) -> Optional[str]:
    """Pull a person's name from a reply like 'my name is Sara Ahmed' or 'Sara'."""
    text = text.strip()
    match = _NAME_INTRO_RE.search(text)
    candidate = match.group(1).strip() if match else text
    candidate = re.sub(r"\s+", " ", candidate).strip(" .")
    if re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,39}", candidate):
        return candidate.title()
    return None


def score_lead(filters: dict, selected: Optional[int], phone: Optional[str], email: Optional[str]) -> tuple[int, str]:
    """Score lead quality out of 10 and label it hot/warm/cold."""
    points = 0
    points += 1 if filters.get("purpose") else 0
    points += 2 if filters.get("budget_max") else 0
    points += 1 if filters.get("bedrooms") is not None or filters.get("property_type") else 0
    points += 1 if filters.get("area") else 0
    points += 2 if selected else 0
    points += 2 if phone else 0
    points += 1 if email else 0
    label = "hot" if points >= 8 else "warm" if points >= 5 else "cold"
    return points, label


class LeadStore:
    """SQLite-backed storage for captured leads."""

    def __init__(self, path: str = "leads.db"):
        self.path = path
        with self._connect() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS leads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    email TEXT,
                    purpose TEXT,
                    budget_max INTEGER,
                    bedrooms INTEGER,
                    area TEXT,
                    property_id INTEGER,
                    score INTEGER,
                    label TEXT
                )"""
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def save(self, name: str, phone: str, email: Optional[str], filters: dict,
             property_id: Optional[int], score: int, label: str) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                """INSERT INTO leads (created_at, name, phone, email, purpose, budget_max,
                   bedrooms, area, property_id, score, label)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (datetime.now(timezone.utc).isoformat(timespec="seconds"), name, phone, email,
                 filters.get("purpose"), filters.get("budget_max"), filters.get("bedrooms"),
                 filters.get("area"), property_id, score, label),
            )
            return int(cursor.lastrowid)

    def list_leads(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]
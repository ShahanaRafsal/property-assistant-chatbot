import pytest

from chatbot.extractor import (extract, extract_area, extract_bedrooms, extract_budget,
                               extract_property_type, extract_purpose)


@pytest.mark.parametrize("text,expected", [
    ("under 12000", 12000),
    ("budget 12,000 QAR", 12000),
    ("max 15k", 15000),
    ("up to 2.5m", 2_500_000),
    ("around 1.2 million", 1_200_000),
    ("QR 8500 per month", 8500),
])
def test_budget_formats(text, expected):
    assert extract_budget(text) == expected


@pytest.mark.parametrize("text", [
    "I want 3 bedrooms",          # bedroom count is not a budget
    "around 120 sqm",             # size is not a budget
    "call me on 55123456",        # phone number is not a budget
    "I want to move in 2026",     # bare year is not a budget
    "hello",
])
def test_budget_ignores_non_budget_numbers(text):
    assert extract_budget(text) is None


def test_year_like_number_needs_a_budget_cue():
    assert extract_budget("move in 2026") is None
    assert extract_budget("under 2026") == 2026


@pytest.mark.parametrize("text,expected", [
    ("2 bedroom flat", 2), ("3BR villa", 3), ("two bedroom apartment", 2),
    ("a studio please", 0), ("4-bed house", 4), ("no preference", None),
])
def test_bedrooms(text, expected):
    assert extract_bedrooms(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("I want to rent", "rent"), ("looking to buy", "buy"), ("investment property", "buy"),
    ("rent or buy, not sure", "rent"), ("hello", None),
])
def test_purpose(text, expected):
    assert extract_purpose(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("flat in the pearl", "apartment"), ("a villa", "villa"), ("townhouse please", "townhouse"),
    ("penthouse", "penthouse"), ("hello", None),
])
def test_property_type(text, expected):
    assert extract_property_type(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("somewhere in Lusail", "Lusail"), ("the pearl", "The Pearl"), ("west bay", "West Bay"),
    ("Al Sadd area", "Al Sadd"), ("Mushaireb", "Msheireb"), ("anywhere", None),
])
def test_area(text, expected):
    assert extract_area(text) == expected


def test_full_sentence():
    e = extract("2 bedroom apartment in Lusail to rent under 12k")
    assert e.as_dict() == {"purpose": "rent", "property_type": "apartment", "bedrooms": 2,
                           "budget_max": 12000, "area": "Lusail"}
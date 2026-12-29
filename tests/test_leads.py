import pytest

from chatbot.leads import LeadStore, extract_email, normalize_phone, parse_name, score_lead


@pytest.mark.parametrize("text,expected", [
    ("55123456", "+97455123456"),
    ("5512 3456", "+97455123456"),
    ("+974 5512 3456", "+97455123456"),
    ("97455123456", "+97455123456"),
    ("+919876543210", "+919876543210"),
])
def test_valid_phones(text, expected):
    assert normalize_phone(text) == expected


@pytest.mark.parametrize("text", ["12345", "abcdefgh", "", "5512345678901234567"])
def test_invalid_phones(text):
    assert normalize_phone(text) is None


def test_email():
    assert extract_email("it's Sara.Ahmed@Example.com thanks") == "sara.ahmed@example.com"
    assert extract_email("not an email") is None


@pytest.mark.parametrize("text,expected", [
    ("my name is sara ahmed", "Sara Ahmed"), ("Sara", "Sara"), ("I'm John", "John"),
    ("12345", None), ("???", None),
])
def test_parse_name(text, expected):
    assert parse_name(text) == expected


def test_score_labels():
    full = {"purpose": "rent", "budget_max": 10000, "bedrooms": 2, "area": "Lusail"}
    assert score_lead(full, 5, "+97455123456", "a@b.com") == (10, "hot")
    assert score_lead({"purpose": "rent"}, None, None, None)[1] == "cold"


def test_store_roundtrip(tmp_path):
    store = LeadStore(str(tmp_path / "t.db"))
    lead_id = store.save("Sara", "+97455123456", None, {"purpose": "rent"}, 3, 6, "warm")
    rows = store.list_leads()
    assert rows[0]["id"] == lead_id and rows[0]["name"] == "Sara" and rows[0]["email"] is None
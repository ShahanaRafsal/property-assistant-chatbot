import pytest

from app import create_app
from chatbot import Chatbot, LeadStore, PropertyIndex


@pytest.fixture
def client(tmp_path):
    bot = Chatbot(PropertyIndex.from_file(), LeadStore(str(tmp_path / "l.db")))
    return create_app(bot).test_client()


def test_health(client):
    assert client.get("/api/health").get_json() == {"status": "ok", "llm_enabled": False}


def test_chat_round_trip(client):
    client.post("/api/chat", json={"session_id": "a", "message": "I want to rent"})
    client.post("/api/chat", json={"session_id": "a", "message": "10000"})
    data = client.post("/api/chat", json={"session_id": "a", "message": "any"}).get_json()
    assert data["properties"] and data["stage"] == "search"


def test_sessions_are_isolated(client):
    client.post("/api/chat", json={"session_id": "a", "message": "I want to rent"})
    data = client.post("/api/chat", json={"session_id": "b", "message": "10000"}).get_json()
    # session "b" never said rent/buy, so it must still be asked, not shown a's progress
    assert "rent or buy" in data["reply"].lower()
    assert data["properties"] == []


def test_validation(client):
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 400
    assert client.post("/api/chat", json={"session_id": "a", "message": "x" * 501}).status_code == 400
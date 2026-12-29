import pytest
import requests

from chatbot import Chatbot, LeadStore, LLMClient, PropertyIndex


class FakeResponse:
    def __init__(self, payload, ok=True):
        self._payload, self._ok = payload, ok

    def raise_for_status(self):
        if not self._ok:
            raise requests.HTTPError("boom")

    def json(self):
        return self._payload


def test_from_env_without_key_is_none(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert LLMClient.from_env() is None


def test_from_env_with_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    client = LLMClient.from_env()
    assert client.provider == "openai" and client.model == "gpt-4o-mini"


def test_anthropic_response_is_parsed(monkeypatch):
    seen = {}

    def fake_post(url, headers, json, timeout):
        seen.update(url=url, headers=headers, body=json)
        return FakeResponse({"content": [{"type": "text", "text": " The Pearl is a waterfront area. "}]})

    monkeypatch.setattr(requests, "post", fake_post)
    client = LLMClient("anthropic", "k")
    answer = client.answer("What is the Pearl like?", PropertyIndex.from_file().listings, [("user", "hi")])
    assert answer == "The Pearl is a waterfront area."
    assert seen["headers"]["x-api-key"] == "k" and "system" in seen["body"]


def test_openai_response_is_parsed(monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **k: FakeResponse(
        {"choices": [{"message": {"content": "Hello"}}]}))
    assert LLMClient("openai", "k").answer("q", [], []) == "Hello"


def test_failure_returns_none(monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **k: FakeResponse({}, ok=False))
    assert LLMClient("anthropic", "k").answer("q", [], []) is None


def test_unsupported_provider():
    with pytest.raises(ValueError):
        LLMClient("nope", "k")


def test_chatbot_uses_llm_for_unknown_questions(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **k: FakeResponse(
        {"content": [{"type": "text", "text": "Lusail is a newer planned city."}]}))
    bot = Chatbot(PropertyIndex.from_file(), LeadStore(str(tmp_path / "l.db")), llm=LLMClient("anthropic", "k"))
    reply = bot.handle(bot.new_session(), "tell me about family life nearby")
    assert reply.text == "Lusail is a newer planned city."


def test_chatbot_falls_back_when_llm_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **k: FakeResponse({}, ok=False))
    bot = Chatbot(PropertyIndex.from_file(), LeadStore(str(tmp_path / "l.db")), llm=LLMClient("anthropic", "k"))
    assert "didn't catch that" in bot.handle(bot.new_session(), "tell me about family life nearby").text
import os

# Set before importing the app, so tests never touch real services
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["REDIS_URL"] = "redis://localhost:6379/0"
os.environ["GROQ_API_KEY"] = "test"
os.environ["API_KEY"] = "test-key"

import pytest
from fastapi.testclient import TestClient
from groq import GroqError

from app import pipeline
from app.config import settings
from app.main import app

client = TestClient(app)
KEY = {"X-API-Key": "test-key"}


def fake_llm(prompt):
    return {
                "text": "ok",
                "prompt_tokens": 1,
                "completion_tokens": 1,
                "total_tokens": 2
           }


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    monkeypatch.setattr(pipeline, "check_rate_limit", lambda client_id: True)
    monkeypatch.setattr(pipeline, "call_groq", fake_llm)


def chat(message):
    return client.post("/v1/chat/completions", json={"message": message}, headers=KEY)


def read(trace_id):
    return client.get(f"/traces/{trace_id}", headers=KEY).json()


def test_trace_needs_api_key():
    trace_id = chat("hi").json()["trace_id"]
    assert client.get(f"/traces/{trace_id}").status_code in (401, 422)
    assert client.get(f"/traces/{trace_id}", headers={"X-API-Key": "no"}).status_code == 401


def test_blocked_prompt_is_masked_and_marked():
    r = chat("jailbreak, mail me at a@b.com or 9876543210")
    trace = read(r.json()["trace_id"])
    assert trace["status"] == "blocked"
    assert "a@b.com" not in trace["prompt"]
    assert "9876543210" not in trace["prompt"]


def test_rate_limited_status(monkeypatch):
    monkeypatch.setattr(pipeline, "check_rate_limit", lambda client_id: False)
    assert read(chat("hi").json()["trace_id"])["status"] == "rate_limited"


def test_provider_error_is_hidden(monkeypatch):
    def boom(prompt):
        raise GroqError("secret internal detail")

    monkeypatch.setattr(pipeline, "call_groq", boom)
    r = chat("hi")
    assert r.status_code == 502
    assert "secret" not in r.text
    assert read(r.json()["trace_id"])["status"] == "failed"


def test_fake_forwarded_ip_is_ignored(monkeypatch):
    seen = []
    monkeypatch.setattr(settings, "trusted_proxy_hops", 0)
    monkeypatch.setattr(pipeline, "check_rate_limit", lambda c: seen.append(c) or True)
    for ip in ("1.1.1.1", "2.2.2.2"):
        client.post("/v1/chat/completions", json={"message": "hi"},
                    headers={**KEY, "X-Forwarded-For": ip})
    assert seen[0] == seen[1]
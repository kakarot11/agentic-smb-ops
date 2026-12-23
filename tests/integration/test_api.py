"""Integration tests for the FastAPI boundary (uses TestClient, no live server)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from agentic_smb.api.app import app

client = TestClient(app)


def test_health():
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["model"] == "fake"


def test_post_then_get_roundtrip_persists_state():
    post = client.post("/tasks", json={"request": "Is the X200 in stock?", "thread_id": "it-1"})
    assert post.status_code == 200
    assert post.json()["status"] == "completed"

    got = client.get("/tasks/it-1").json()
    assert got["status"] == "completed"
    assert "validate_request" in [e.get("node") for e in got["trace"]]


def test_empty_request_is_422():
    assert client.post("/tasks", json={"request": ""}).status_code == 422


def test_unknown_thread_is_404():
    assert client.get("/tasks/does-not-exist").status_code == 404

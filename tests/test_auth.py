"""Accounts, and the rule that matters most: nobody can reach another person's data."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.routes import assistant, documents
from app.core.config import settings
from app.db import Chunk, User, session
from app.services.conversation_memory import conversation_memory
from app.services.document_store import document_store
from main import app

LOGIN = {"email": "riya@example.com", "password": "correct horse"}


def test_password_is_hashed_and_cookie_is_protected(client):
    with session() as s:
        assert "correct horse" not in s.scalar(select(User.password_hash))
    cookie = client.post("/auth/login", json=LOGIN).headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie


def test_login_and_logout(client):
    browser = TestClient(app)
    assert browser.post("/auth/login", json={**LOGIN, "password": "wrong password"}).status_code == 401
    assert browser.post("/auth/login", json={**LOGIN, "email": "Riya@Example.com"}).status_code == 200
    assert browser.get("/auth/me").json()["email"] == "riya@example.com"
    browser.post("/auth/logout")
    assert browser.get("/auth/me").status_code == 401


def test_duplicate_email_and_weak_password_are_rejected(client):
    assert client.post("/auth/register", json=LOGIN).status_code == 409
    assert client.post("/auth/register", json={"email": "a@b.co", "password": "short"}).status_code == 422


def test_changed_cookie_is_rejected(client):
    token = client.cookies["session"]
    browser = TestClient(app, cookies={"session": token[:-4] + ("aaaa" if token[-4:] != "aaaa" else "bbbb")})
    assert browser.get("/documents/").status_code == 401


def test_every_private_route_needs_login():
    public = {"/", "/health", "/auth/register", "/auth/login", "/auth/demo", "/auth/logout"}
    browser = TestClient(app)
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        if path in public:
            continue
        for method in methods:
            url = path.replace("{doc_id}", "x").replace("{session_id}", "x")
            assert browser.request(method, url).status_code == 401, f"{method} {path} is open"
            checked += 1
    assert checked >= 15


@pytest.mark.parametrize("method, path, body", [
    ("GET", "/documents/doc-1", None),
    ("GET", "/documents/doc-1/file", None),
    ("DELETE", "/documents/doc-1", None),
    ("POST", "/documents/doc-1/reprocess", None),
    ("POST", "/search/", {"query": "leave", "doc_ids": ["doc-1"]}),
    ("POST", "/assistant/ask", {"question": "leave?", "doc_ids": ["doc-1"]}),
    ("POST", "/assistant/ask/stream", {"question": "leave?", "doc_ids": ["doc-1"]}),
    ("POST", "/assistant/summarize", {"doc_id": "doc-1"}),
    ("POST", "/assistant/compare", {"doc_ids": ["doc-1", "doc-1"]}),
])
def test_cannot_reach_another_users_document(client, other_client, doc, method, path, body):
    assert other_client.request(method, path, json=body).status_code == 404
    assert client.get("/documents/doc-1").status_code == 200


def test_lists_and_chats_are_separate(client, other_client, doc):
    conversation_memory.add_exchange(client.user_id, "s1", "Hi", "Hello", [])
    assert other_client.get("/documents/").json()["total"] == 0
    assert other_client.get("/assistant/session/s1").json()["history"] == []
    other_client.delete("/assistant/session/s1")
    assert len(client.get("/assistant/session/s1").json()["history"]) == 2


def test_deleting_a_document_deletes_its_passages(client, doc):
    with session() as s:
        s.add(Chunk(document_id=doc, position=0, page=1, text="x", embedding=b""))
    assert client.delete("/documents/doc-1").status_code == 200
    with session() as s:
        assert s.scalar(select(Chunk)) is None


def test_demo_gets_a_private_sample(monkeypatch):
    monkeypatch.setattr(documents.rag_pipeline, "build_index", lambda *a: 7)
    first, second = TestClient(app), TestClient(app)
    assert first.post("/auth/demo").json()["is_demo"] is True
    second.post("/auth/demo")
    listed = first.get("/documents/").json()["documents"]
    assert [d["processing_status"] for d in listed] == ["ready"]
    assert second.get(f"/documents/{listed[0]['doc_id']}").status_code == 404
    assert first.get(f"/documents/{listed[0]['doc_id']}/file").content.startswith(b"%PDF")


def test_daily_limit_survives_clearing_the_chat(monkeypatch, client, doc):
    monkeypatch.setattr(settings, "MAX_QUESTIONS_PER_DAY", 1)
    monkeypatch.setattr(assistant, "_retrieve", lambda *a: [])
    ask = lambda: client.post("/assistant/ask/stream", json={"question": "Hi", "session_id": "s1"}).status_code
    assert ask() == 200
    client.delete("/assistant/session/s1")
    assert ask() == 429


def test_restart_does_not_leave_a_document_processing(client, doc):
    document_store.update(doc, status="processing")
    document_store.fail_unfinished()
    assert client.get("/documents/doc-1").json()["processing_status"] == "failed"

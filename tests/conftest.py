"""Keep tests away from the real API key and the real database."""

import os
import tempfile

# Set before the app is imported. load_dotenv() does not replace existing values.
os.environ["GEMINI_API_KEY"] = "test-key"
os.environ["SECRET_KEY"] = "test-secret-that-is-long-enough-for-hs256"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/test.db"

import bcrypt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db import User, session
from app.services.document_store import document_store
from main import app


@pytest.fixture(autouse=True)
def empty_database():
    with session() as s:
        s.execute(delete(User))  # Everything else belongs to a user and is deleted with them


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch):
    """bcrypt is slow on purpose. Its lowest setting keeps the tests quick."""
    gensalt = bcrypt.gensalt
    monkeypatch.setattr(bcrypt, "gensalt", lambda: gensalt(4))


def register(email: str) -> TestClient:
    """A browser logged in to a new account."""
    client = TestClient(app)
    response = client.post("/auth/register", json={"email": email, "password": "correct horse"})
    assert response.status_code == 201
    client.user_id = response.json()["id"]
    return client


@pytest.fixture
def client():
    return register("riya@example.com")


@pytest.fixture
def other_client():
    return register("sam@example.com")


@pytest.fixture
def doc(client):
    document_store.add(client.user_id, "doc-1", "policy.pdf", b"%PDF-1.4 test")
    document_store.update("doc-1", status="ready", total_pages=3, total_chunks=1)
    return "doc-1"

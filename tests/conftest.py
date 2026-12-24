"""Keep tests away from the real API key and from documents uploaded in the app."""

import os

# Set before the app is imported. load_dotenv() does not replace existing values.
os.environ["GEMINI_API_KEY"] = "test-key"

import pytest

from app.services.document_store import document_store


@pytest.fixture(autouse=True)
def empty_document_store(monkeypatch):
    monkeypatch.setattr(document_store, "_data", {})
    monkeypatch.setattr(document_store, "_save", lambda: None)

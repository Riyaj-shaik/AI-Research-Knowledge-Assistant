"""
Tests for the streaming answer endpoint and the PDF file endpoint.
Gemini and the vector search are replaced, so no API key is needed.
"""

import json

import pytest
from google.genai.errors import APIError

from app.api.routes import assistant
from app.services.conversation_memory import conversation_memory

CHUNK = {"doc_id": "doc-1", "page_number": 3, "chunk_index": 0, "text": "Notice is 30 days.", "score": 0.9}


@pytest.fixture(autouse=True)
def one_passage(monkeypatch, doc):
    monkeypatch.setattr(assistant.rag_pipeline, "hybrid_search", lambda *a, **k: [dict(CHUNK)])


@pytest.fixture
def ask(client):
    def send(**body):
        response = client.post("/assistant/ask/stream", json={"session_id": "s1", **body})
        events = []
        if response.status_code == 200:
            for block in response.text.strip().split("\n\n"):
                event, data = block.split("\n", 1)
                events.append((event[len("event: "):], json.loads(data[len("data: "):])))
        return response, events
    return send


def test_streams_sources_then_tokens_then_done(monkeypatch, ask, client):
    monkeypatch.setattr(assistant.ai_service, "stream_answer", lambda *a: iter(["30 days\n\n", "[1]"]))
    response, events = ask(question="Notice period?")
    assert response.headers["content-type"].startswith("text/event-stream")
    assert [name for name, _ in events] == ["sources", "token", "token", "done"]
    assert events[0][1][0]["page_number"] == 3
    assert events[1][1] + events[2][1] == "30 days\n\n[1]"
    assert [t["role"] for t in conversation_memory.get_history(client.user_id, "s1")] == ["user", "assistant"]


def test_failure_midway_sends_error_and_saves_nothing(monkeypatch, ask, client):
    def broken(*args):
        yield "30"
        raise RuntimeError("quota exceeded: secret detail")

    monkeypatch.setattr(assistant.ai_service, "stream_answer", broken)
    response, events = ask(question="Notice period?")
    assert events[-1][0] == "error"
    assert "secret detail" not in response.text
    assert conversation_memory.get_history(client.user_id, "s1") == []


def test_falls_back_to_keyword_search(monkeypatch, ask):
    def no_embeddings(*args, **kwargs):
        raise RuntimeError("embedding service down")

    monkeypatch.setattr(assistant.rag_pipeline, "hybrid_search", no_embeddings)
    monkeypatch.setattr(assistant.rag_pipeline, "keyword_search", lambda *a, **k: [CHUNK])
    monkeypatch.setattr(assistant.ai_service, "stream_answer", lambda *a: iter(["ok [1]"]))
    _, events = ask(question="Notice period?")
    assert len(events[0][1]) == 1
    assert events[-1][0] == "done"


def test_empty_question_is_rejected(ask):
    response, _ = ask(question="   ")
    assert response.status_code == 400


def test_unknown_document_is_rejected(ask):
    response, _ = ask(question="Hi", doc_ids=["nope"])
    assert response.status_code == 404


def test_pdf_file_is_served_inline(client):
    response = client.get("/documents/doc-1/file")
    assert response.content == b"%PDF-1.4 test"
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline")
    assert client.get("/documents/missing/file").status_code == 404



@pytest.mark.parametrize("code, expected", [(429, "usage limit"), (503, "busy"), (404, "GEMINI_MODEL"), (403, "GEMINI_API_KEY")])
def test_gemini_errors_are_explained(monkeypatch, code, expected, ask):
    def failing(*args):
        raise APIError(code, {"error": {"message": "internal detail", "status": "X"}})
        yield

    monkeypatch.setattr(assistant.ai_service, "stream_answer", failing)
    response, events = ask(question="Notice period?")
    assert events[-1][0] == "error"
    assert expected in events[-1][1]
    assert "internal detail" not in response.text

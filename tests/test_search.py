"""
Runs the real FAISS index with PyTorch loaded in the same process.
Some builds of the two libraries abort Python when used together.
"""

from types import SimpleNamespace

import httpx
import pytest
import torch
from google.genai.errors import APIError

from app.services import rag_pipeline as module
from app.services.bm25 import bm25_scores

WORDS = ["leave", "salary", "laptop"]


def test_index_and_search_work_alongside_pytorch(monkeypatch, doc):
    pipeline = module.rag_pipeline
    monkeypatch.setattr(pipeline, "get_embedding", lambda t: [0.01 + t.lower().count(w) for w in WORDS])
    monkeypatch.setattr(pipeline, "get_embeddings_batch", lambda ts: [pipeline.get_embedding(t) for t in ts])
    torch.rand(200, 200) @ torch.rand(200, 200)

    pipeline.build_index(doc, [
        {"page": 1, "chunk_index": 0, "text": "Annual leave is 20 days"},
        {"page": 2, "chunk_index": 1, "text": "Salary is paid monthly"},
    ])
    results = pipeline.semantic_search("salary date", [doc], top_k=2)
    assert [r["page_number"] for r in results] == [2, 1]


def test_bm25_prefers_rare_words_and_ignores_unrelated_text():
    scores = bm25_scores("What is the CGPA?", ["The CGPA is 8", "What is the plan", "Is the the the"])
    assert scores[0] > 0
    assert scores[1:] == [0, 0]


def test_hybrid_lifts_an_exact_match_and_keeps_similarity(monkeypatch):
    pipeline = module.rag_pipeline
    hits = [
        {"text": "About staff", "score": 0.52},
        {"text": "Policy code NX-204", "score": 0.50},
        {"text": "Something else", "score": 0.30},
    ]
    monkeypatch.setattr(pipeline, "_semantic_scores", lambda *a: [dict(h) for h in hits])
    results = pipeline.hybrid_search("NX-204", ["doc"], top_k=2)
    assert [r["text"] for r in results] == ["Policy code NX-204", "About staff"]
    assert results[0]["similarity"] == 0.50


@pytest.mark.parametrize("problem", [
    APIError(429, {"error": {"message": "limit"}}),
    httpx.ConnectError("getaddrinfo failed"),
])
def test_indexing_retries_after_a_temporary_problem(monkeypatch, problem):
    calls = []

    def embed_content(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise problem
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[1.0]) for _ in kwargs["contents"]])

    monkeypatch.setattr(module.rag_pipeline, "client", SimpleNamespace(models=SimpleNamespace(embed_content=embed_content)))
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)
    vectors = module.rag_pipeline.get_embeddings_batch(["text"] * 30)
    assert len(vectors) == 30
    assert [len(c["contents"]) for c in calls] == [25, 25, 5]

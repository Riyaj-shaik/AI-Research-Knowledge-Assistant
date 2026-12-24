"""
Runs the real FAISS index with PyTorch loaded in the same process.
Some builds of the two libraries abort Python when used together.
"""

import torch

from app.services import rag_pipeline as module

WORDS = ["leave", "salary", "laptop"]


def test_index_and_search_work_alongside_pytorch(monkeypatch, tmp_path):
    pipeline = module.rag_pipeline
    monkeypatch.setattr(module.settings, "INDEX_DIR", str(tmp_path))
    monkeypatch.setattr(pipeline, "get_embedding", lambda t: [0.01 + t.lower().count(w) for w in WORDS])
    monkeypatch.setattr(pipeline, "get_embeddings_batch", lambda ts: [pipeline.get_embedding(t) for t in ts])
    torch.rand(200, 200) @ torch.rand(200, 200)

    pipeline.build_index("doc", [
        {"page": 1, "chunk_index": 0, "text": "Annual leave is 20 days"},
        {"page": 2, "chunk_index": 1, "text": "Salary is paid monthly"},
    ])
    results = pipeline.semantic_search("salary date", ["doc"], top_k=2)
    assert [r["page_number"] for r in results] == [2, 1]

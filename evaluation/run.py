"""
run.py - Score each search mode on questions with known answers.
Usage: python -m evaluation.run

A question counts as found when a returned passage contains its evidence sentence.
Questions marked "tune" were used to choose the search settings; judge by "test".
Uses about 85 embedding requests (the free Gemini limit is 100 a minute).
"""

import functools
import json
import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///data/evaluation.db"  # Never the real database

from app.db import Base, User, engine, session
from app.services.document_store import document_store
from app.services.rag_pipeline import rag_pipeline

FOLDER = Path(__file__).parent
MODES = ["semantic", "keyword", "hybrid"]


def first_hit(results, question):
    """Position of the first correct passage, or None."""
    for position, r in enumerate(results, start=1):
        if r["doc_id"] == question["document"] and any(e in r["text"] for e in question["evidence"]):
            return position
    return None


def report(positions):
    total = len(positions)
    found = [p for p in positions if p]
    tops = "  ".join(f"top {k}: {sum(p <= k for p in found)}/{total}" for k in (1, 3, 5))
    return f"{tops}  MRR: {sum(1 / p for p in found) / total:.3f}"


def main():
    questions = json.loads((FOLDER / "questions.json").read_text(encoding="utf-8"))
    rag_pipeline.get_embedding = functools.cache(rag_pipeline.get_embedding)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with session() as s:
        user = User(email="evaluation")
        s.add(user)
    names = []
    for number, path in enumerate(sorted((FOLDER / "documents").glob("*.pdf"))):
        doc_id = f"policy-{number}"
        document_store.add(user.id, doc_id, path.name, b"")
        rag_pipeline.build_index(doc_id, rag_pipeline.chunk_pages(rag_pipeline.extract_text_from_pdf(path)), path.name)
        names.append(path.name)
    for mode in MODES:
        search = getattr(rag_pipeline, f"{mode}_search")
        positions = []
        for q in questions:
            results = search(q["question"], [f"policy-{i}" for i in range(len(names))], 10)
            for r in results:
                r["doc_id"] = names[int(r["doc_id"].split("-")[1])]
            positions.append((q["split"], first_hit(results, q)))
        for split in ("tune", "test"):
            print(f"{mode:9}{split:5} {report([p for s, p in positions if s == split])}")


if __name__ == "__main__":
    main()

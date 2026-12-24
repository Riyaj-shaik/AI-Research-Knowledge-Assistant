"""
run.py - Score each search mode on questions with known answers.
Usage: python -m evaluation.run

A question counts as found when a returned passage contains its evidence sentence.
Questions marked "tune" were used to choose the search settings; judge by "test".
Uses about 85 embedding requests (the free Gemini limit is 100 a minute).
"""

import functools
import json
import tempfile
from pathlib import Path

from app.core.config import settings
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
    with tempfile.TemporaryDirectory() as index_dir:
        settings.INDEX_DIR = index_dir
        documents = sorted((FOLDER / "documents").glob("*.pdf"))
        for path in documents:
            rag_pipeline.build_index(
                path.name, rag_pipeline.chunk_pages(rag_pipeline.extract_text_from_pdf(str(path))), path.name
            )
        names = [path.name for path in documents]
        for mode in MODES:
            search = getattr(rag_pipeline, f"{mode}_search")
            positions = [(q["split"], first_hit(search(q["question"], names, 10), q)) for q in questions]
            for split in ("tune", "test"):
                print(f"{mode:9}{split:5} {report([p for s, p in positions if s == split])}")


if __name__ == "__main__":
    main()

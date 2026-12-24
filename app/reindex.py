"""
reindex.py - Rebuild the search index of every uploaded document.
Run after a change to chunking or embeddings: python -m app.reindex
"""

import os

from app.core.config import settings
from app.services.document_store import document_store
from app.services.rag_pipeline import rag_pipeline


def main():
    for doc in document_store.all():
        path = os.path.join(settings.UPLOAD_DIR, f"{doc['doc_id']}.pdf")
        if doc["processing_status"] != "ready" or not os.path.exists(path):
            print(f"Skipped {doc['doc_name']}")
            continue
        chunks = rag_pipeline.chunk_pages(rag_pipeline.extract_text_from_pdf(path))
        count = rag_pipeline.build_index(doc["doc_id"], chunks, doc["doc_name"])
        print(f"Rebuilt {doc['doc_name']}: {count} passages")


if __name__ == "__main__":
    main()

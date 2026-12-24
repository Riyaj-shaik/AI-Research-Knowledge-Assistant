"""
reindex.py - Rebuild the search index of every document.
Run after a change to chunking or embeddings: python -m app.reindex
"""

from sqlalchemy import select

from app.api.routes.documents import process_document
from app.db import Document, session
from app.services.document_store import document_store


def main():
    with session() as s:
        rows = s.execute(select(Document.user_id, Document.id, Document.name)).all()
    for user_id, doc_id, name in rows:
        process_document(user_id, doc_id)
        print(f"{name}: {document_store.get(user_id, doc_id)['processing_status']}")


if __name__ == "__main__":
    main()

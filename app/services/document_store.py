"""
document_store.py - Stores documents. Every read for a request is limited to one user.
"""

from typing import List, Optional

from sqlalchemy import delete, func, select, update

from app.db import Document, session


def _to_dict(d: Document) -> dict:
    return {
        "doc_id": d.id,
        "doc_name": d.name,
        "upload_timestamp": d.created_at.isoformat() + "Z",
        "total_pages": d.total_pages,
        "total_chunks": d.total_chunks,
        "processing_status": d.status,
        "file_size_kb": d.size_kb,
        "category": d.category,
        "category_confidence": d.category_confidence,
        "query_count": d.query_count,
    }


class DocumentStore:

    def add(self, user_id: int, doc_id: str, name: str, pdf: bytes) -> dict:
        with session() as s:
            document = Document(id=doc_id, user_id=user_id, name=name, pdf=pdf, size_kb=round(len(pdf) / 1024, 2))
            s.add(document)
            s.flush()
            return _to_dict(document)

    def get(self, user_id: int, doc_id: str) -> Optional[dict]:
        with session() as s:
            document = s.scalar(select(Document).where(Document.id == doc_id, Document.user_id == user_id))
            return _to_dict(document) if document else None

    def get_pdf(self, user_id: int, doc_id: str) -> Optional[bytes]:
        with session() as s:
            return s.scalar(select(Document.pdf).where(Document.id == doc_id, Document.user_id == user_id))

    def all(self, user_id: int) -> List[dict]:
        with session() as s:
            query = select(Document).where(Document.user_id == user_id).order_by(Document.created_at)
            return [_to_dict(d) for d in s.scalars(query)]

    def delete(self, user_id: int, doc_id: str) -> bool:
        """Also deletes the document's passages, through the foreign key."""
        with session() as s:
            result = s.execute(delete(Document).where(Document.id == doc_id, Document.user_id == user_id))
            return result.rowcount > 0

    def count(self) -> int:
        with session() as s:
            return s.scalar(select(func.count()).select_from(Document))

    # ── Used by background processing, after the owner was checked ────────────

    def update(self, doc_id: str, **fields):
        with session() as s:
            s.execute(update(Document).where(Document.id == doc_id).values(**fields))

    def record_question(self, doc_ids: List[str]):
        with session() as s:
            s.execute(update(Document).where(Document.id.in_(doc_ids)).values(query_count=Document.query_count + 1))

    def fail_unfinished(self):
        """Processing runs inside the server, so a restart ends it. Do not leave it 'processing' forever."""
        with session() as s:
            s.execute(update(Document).where(Document.status.in_(["pending", "processing"])).values(status="failed"))


document_store = DocumentStore()

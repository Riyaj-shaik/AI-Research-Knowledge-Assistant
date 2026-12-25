"""
analytics.py - Analytics and knowledge base statistics endpoints.
"""

from fastapi import APIRouter, Depends
from app.api.auth import current_user
from app.db import User
from app.models.schemas import AnalyticsResponse
from app.services.document_store import document_store
from app.services.conversation_memory import conversation_memory

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/", response_model=AnalyticsResponse, summary="Get knowledge base analytics")
def get_analytics(user: User = Depends(current_user)):
    """
    Returns statistics about your own documents and questions.
    """
    docs  = document_store.all(user.id)

    total_chunks     = sum(d.get("total_chunks", 0) for d in docs)
    total_embeddings = total_chunks   # 1 embedding per chunk

    # Category distribution
    docs_by_category: dict = {}
    for d in docs:
        cat = d.get("category") or "Unclassified"
        docs_by_category[cat] = docs_by_category.get(cat, 0) + 1

    # Processing status breakdown
    status_counts: dict = {}
    for d in docs:
        s = d.get("processing_status", "unknown")
        status_counts[s] = status_counts.get(s, 0) + 1

    asked = sorted((d for d in docs if d["query_count"]), key=lambda d: d["query_count"], reverse=True)
    most_queried = [{key: d[key] for key in ("doc_id", "doc_name", "query_count")} for d in asked[:5]]

    return AnalyticsResponse(
        total_documents=len(docs),
        total_chunks=total_chunks,
        total_embeddings=total_embeddings,
        total_questions_answered=conversation_memory.count_questions(user.id),
        most_queried_documents=most_queried,
        documents_by_category=docs_by_category,
        processing_status_breakdown=status_counts,
    )

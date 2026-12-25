"""
assistant.py - AI assistant endpoints: QA, comparison, summarization, conversation.
"""

import json

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from google.genai.errors import APIError

from app.api.auth import current_user
from app.core.config import settings
from app.db import User, session, utc_now
from app.models.schemas import (
    QARequest, QAResponse, Citation,
    CompareRequest, CompareResponse,
    SummarizeRequest, SummarizeResponse,
    SessionResponse, ClearSessionResponse,
)
from app.services.rag_pipeline import rag_pipeline
from app.services.ai_service import ai_service
from app.services.document_store import document_store
from app.services.conversation_memory import conversation_memory
from app.core.logging import logger

router = APIRouter(prefix="/assistant", tags=["AI Assistant"])


def ready_doc_ids(user: User, requested_ids=None):
    """The user's searchable documents. Rejects any id that is not theirs."""
    if requested_ids:
        for doc_id in requested_ids:
            doc = document_store.get(user.id, doc_id)
            if not doc:
                raise HTTPException(status_code=404, detail=f"Document {doc_id} not found.")
            if doc["processing_status"] != "ready":
                raise HTTPException(status_code=400, detail=f"Document {doc_id} is not ready yet.")
        return requested_ids
    return [d["doc_id"] for d in document_store.all(user.id) if d["processing_status"] == "ready"]


def limited_user(user: User = Depends(current_user)) -> User:
    """Everyone shares one Gemini key, so no single user may use it all."""
    today = utc_now().date().isoformat()
    with session() as s:
        row = s.get(User, user.id, with_for_update=True)  # Locked, so parallel requests are all counted
        row.usage_count = row.usage_count + 1 if row.usage_day == today else 1
        row.usage_day = today
        used = row.usage_count
    if used > settings.MAX_QUESTIONS_PER_DAY:
        raise HTTPException(status_code=429, detail="You have reached today's question limit. Please come back tomorrow.")
    return user


def _name_documents(user: User, chunks):
    names = {d["doc_id"]: d["doc_name"] for d in document_store.all(user.id)}
    for chunk in chunks:
        chunk["doc_name"] = names.get(chunk["doc_id"], chunk["doc_id"])
    return chunks


def _retrieve(question: str, doc_ids):
    """Find passages for a question. Uses exact words alone if embeddings are unavailable."""
    try:
        return rag_pipeline.hybrid_search(question, doc_ids, top_k=settings.TOP_K_RESULTS)
    except Exception as e:
        logger.error(f"Hybrid search failed, using keyword search: {e}")
        return rag_pipeline.keyword_search(question, doc_ids, top_k=settings.TOP_K_RESULTS)


# ── Question Answering ────────────────────────────────────────────────────────

@router.post("/ask", response_model=QAResponse, summary="Ask a question")
def ask_question(request: QARequest, user: User = Depends(limited_user)):
    """
    Ask a question and get a grounded answer with citations.
    Supports multi-turn conversation via session_id.
    """
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    doc_ids = ready_doc_ids(user, request.doc_ids)
    if not doc_ids:
        raise HTTPException(status_code=404, detail="No processed documents available.")

    session_id = request.session_id or "default"
    history    = conversation_memory.get_context_for_llm(user.id, session_id)

    chunks = _name_documents(user, _retrieve(request.question, doc_ids))

    # Generate answer
    result = ai_service.answer_question(request.question, chunks, history)

    # Build citations
    citations = []
    seen = set()
    for chunk in chunks[:3]:
        key = f"{chunk['doc_id']}_{chunk['page_number']}"
        if key not in seen:
            citations.append(Citation(
                doc_id=chunk["doc_id"],
                doc_name=chunk.get("doc_name", chunk["doc_id"]),
                page_number=chunk["page_number"],
                excerpt=chunk["text"][:200] + "...",
            ))
            seen.add(key)

    # Update conversation memory
    conversation_memory.add_exchange(user.id, session_id, request.question, result["answer"], _numbered(chunks))
    document_store.record_question(doc_ids)

    logger.info(f"QA answered for session {session_id}")
    return QAResponse(
        question=request.question,
        answer=result["answer"],
        citations=citations,
        confidence_score=result["confidence_score"],
        session_id=session_id,
    )


def _numbered(chunks):
    """Passages in the form the web app shows them; [1] in an answer means id 1."""
    return [
        {"id": i, **{key: c[key] for key in ("doc_id", "doc_name", "page_number", "text")}}
        for i, c in enumerate(chunks, start=1)
    ]


def _sse(event: str, data) -> str:
    """Format one Server-Sent Event."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _explain(error: Exception) -> str:
    """A message the user can act on. Full details stay in the server log."""
    if isinstance(error, httpx.TransportError):
        return "Cannot reach Gemini. Check the internet connection and try again."
    code = error.code if isinstance(error, APIError) else None
    if code == 429:
        return "The Gemini usage limit has been reached. Wait a minute and try again."
    if code in (500, 503, 504):
        return "Gemini is busy right now. Please try again in a moment."
    if code == 404:
        return "The configured Gemini model is not available. Change GEMINI_MODEL in .env and restart the API."
    if code in (400, 401, 403):
        return "Gemini rejected the request. Check GEMINI_API_KEY in .env and restart the API."
    return "The answer could not be completed. Please try again."


@router.post("/ask/stream", summary="Ask a question and stream the answer")
def ask_question_stream(request: QARequest, user: User = Depends(limited_user)):
    """
    Same as /ask, but streams the answer as Server-Sent Events:

    - **sources**: numbered passages the answer may cite, sent first
    - **token**: a piece of the answer
    - **done**: the answer is complete
    - **error**: generation failed part-way
    """
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    doc_ids = ready_doc_ids(user, request.doc_ids)
    if not doc_ids:
        raise HTTPException(status_code=404, detail="No processed documents available.")

    session_id = request.session_id or "default"
    history = conversation_memory.get_context_for_llm(user.id, session_id)

    chunks = _name_documents(user, _retrieve(request.question, doc_ids))
    sources = _numbered(chunks)

    def events():
        yield _sse("sources", sources)
        parts = []
        try:
            if sources:
                for text in ai_service.stream_answer(request.question, sources, history):
                    parts.append(text)
                    yield _sse("token", text)
            else:
                parts.append("I could not find anything about this in your documents.")
                yield _sse("token", parts[0])
        except Exception as e:
            # Headers are already sent, so report the failure inside the stream.
            logger.error(f"Streaming answer failed: {e}")
            yield _sse("error", _explain(e))
            return

        # Save the turn only when the full answer was produced.
        conversation_memory.add_exchange(user.id, session_id, request.question, "".join(parts), sources)
        document_store.record_question(doc_ids)
        yield _sse("done", {"session_id": session_id})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── Summarization ─────────────────────────────────────────────────────────────

@router.post("/summarize", response_model=SummarizeResponse, summary="Summarize a document")
def summarize_document(request: SummarizeRequest, user: User = Depends(limited_user)):
    """
    Generate document summaries. Types: executive | technical | bullet | key_takeaways
    """
    doc = document_store.get(user.id, request.doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    if doc["processing_status"] != "ready":
        raise HTTPException(status_code=400, detail="Document is not ready for summarization.")

    valid_types = ["executive", "technical", "bullet", "key_takeaways"]
    if request.summary_type not in valid_types:
        raise HTTPException(status_code=400, detail=f"summary_type must be one of: {valid_types}")

    full_text = rag_pipeline.get_full_text(request.doc_id)
    if not full_text:
        raise HTTPException(status_code=400, detail="No text content found for this document.")

    summary = ai_service.summarize(doc["doc_name"], full_text, request.summary_type)

    logger.info(f"Summarized {request.doc_id} as {request.summary_type}")
    return SummarizeResponse(
        doc_id=request.doc_id,
        doc_name=doc["doc_name"],
        summary_type=request.summary_type,
        summary=summary,
    )


# ── Document Comparison ───────────────────────────────────────────────────────

@router.post("/compare", response_model=CompareResponse, summary="Compare multiple documents")
def compare_documents(request: CompareRequest, user: User = Depends(limited_user)):
    """
    Compare two or more documents on a specific aspect.
    Aspects: general | methodology | advantages | differences | similarities | conclusions
    """
    if len(request.doc_ids) < 2:
        raise HTTPException(status_code=400, detail="At least 2 document IDs required for comparison.")

    doc_names = []
    contexts  = []
    for doc_id in request.doc_ids:
        doc = document_store.get(user.id, doc_id)
        if not doc:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found.")
        if doc["processing_status"] != "ready":
            raise HTTPException(status_code=400, detail=f"Document {doc_id} is not ready.")
        doc_names.append(doc["doc_name"])

        # Get representative chunks for this document
        ctx = rag_pipeline.semantic_search(
            request.aspect or "general overview methodology findings",
            [doc_id],
            top_k=8
        )
        contexts.append(ctx)

    comparison = ai_service.compare_documents(doc_names, contexts, request.aspect or "general")

    return CompareResponse(
        doc_ids=request.doc_ids,
        doc_names=doc_names,
        aspect=request.aspect or "general",
        comparison=comparison,
    )


# ── Conversation Session Management ──────────────────────────────────────────

@router.get("/session/{session_id}", response_model=SessionResponse, summary="Get conversation history")
def get_session(session_id: str, user: User = Depends(current_user)):
    history = conversation_memory.get_history(user.id, session_id)
    return SessionResponse(session_id=session_id, history=history)


@router.delete("/session/{session_id}", response_model=ClearSessionResponse, summary="Clear conversation history")
def clear_session(session_id: str, user: User = Depends(current_user)):
    conversation_memory.clear_session(user.id, session_id)
    return ClearSessionResponse(session_id=session_id, message="Conversation history cleared.")

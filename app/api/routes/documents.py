"""
documents.py - REST endpoints for document upload, listing, and deletion.
"""

import io
import uuid
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Response, UploadFile

from app.api.auth import current_user
from app.core.config import settings
from app.core.logging import logger
from app.db import User
from app.ml.classifier import document_classifier
from app.models.schemas import DeleteResponse, DocumentListResponse, DocumentMetadata
from app.services.document_store import document_store
from app.services.rag_pipeline import rag_pipeline

router = APIRouter(prefix="/documents", tags=["Document Management"])


def owned_document(doc_id: str, user: User = Depends(current_user)) -> dict:
    """The document in the URL. Someone else's document looks the same as a missing one."""
    document = document_store.get(user.id, doc_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document


def process_document(user_id: int, doc_id: str):
    """Background task: extract → chunk → embed → index → classify."""
    try:
        document_store.update(doc_id, status="processing")
        document = document_store.get(user_id, doc_id)
        pages = rag_pipeline.extract_text_from_pdf(io.BytesIO(document_store.get_pdf(user_id, doc_id)))
        if not pages:
            raise ValueError("No text could be extracted from the PDF.")

        chunks = rag_pipeline.chunk_pages(pages)
        total_chunks = rag_pipeline.build_index(doc_id, chunks, document["doc_name"])

        category = confidence = None
        if document_classifier.is_trained():
            result = document_classifier.predict(" ".join(p["text"] for p in pages))
            category, confidence = result["category"], result["confidence"]

        document_store.update(
            doc_id,
            status="ready",
            total_pages=len(pages),
            total_chunks=total_chunks,
            category=category,
            category_confidence=confidence,
        )
        logger.info(f"Document {doc_id} processed successfully.")
    except Exception as e:
        document_store.update(doc_id, status="failed")
        logger.error(f"Processing failed for {doc_id}: {e}")


@router.post("/upload", response_model=DocumentMetadata, summary="Upload a PDF document")
def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: User = Depends(current_user),
):
    """
    Upload a PDF document. Processing (chunking, embedding, indexing) runs in the background.
    Poll GET /documents/{doc_id} to check processing status.
    """
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    if len(document_store.all(user.id)) >= settings.MAX_DOCUMENTS_PER_USER:
        raise HTTPException(status_code=409, detail="You have reached the document limit. Remove one first.")

    limit = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    content = file.file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_FILE_SIZE_MB} MB limit.")

    document = document_store.add(user.id, str(uuid.uuid4()), file.filename, content)
    background_tasks.add_task(process_document, user.id, document["doc_id"])
    return DocumentMetadata(**document)


@router.get("/", response_model=DocumentListResponse, summary="List your documents")
def list_documents(user: User = Depends(current_user)):
    docs = document_store.all(user.id)
    return DocumentListResponse(total=len(docs), documents=[DocumentMetadata(**d) for d in docs])


@router.get("/{doc_id}", response_model=DocumentMetadata, summary="Get document details")
def get_document(document: dict = Depends(owned_document)):
    return DocumentMetadata(**document)


@router.get("/{doc_id}/file", summary="Open the original PDF")
def get_document_file(document: dict = Depends(owned_document), user: User = Depends(current_user)):
    return Response(
        document_store.get_pdf(user.id, document["doc_id"]),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename*=utf-8''{quote(document['doc_name'])}",
            "Cache-Control": "private",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/{doc_id}", response_model=DeleteResponse, summary="Delete a document")
def delete_document(document: dict = Depends(owned_document), user: User = Depends(current_user)):
    document_store.delete(user.id, document["doc_id"])
    return DeleteResponse(doc_id=document["doc_id"], message="Document deleted successfully.")


@router.post("/{doc_id}/reprocess", response_model=DocumentMetadata, summary="Reprocess a document")
def reprocess_document(
    background_tasks: BackgroundTasks,
    document: dict = Depends(owned_document),
    user: User = Depends(current_user),
):
    document_store.update(document["doc_id"], status="pending")
    background_tasks.add_task(process_document, user.id, document["doc_id"])
    return DocumentMetadata(**{**document, "processing_status": "pending"})

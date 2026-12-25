"""
rag_pipeline.py - Document processing pipeline: extract → chunk → embed → index.
Also handles semantic, keyword and hybrid search.
"""

import os
import re
import time
import numpy as np
from typing import List, Dict, Optional

import faiss
import httpx
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from google import genai
from google.genai import types
from google.genai.errors import APIError
from sqlalchemy import delete, select

from app.core.config import settings
from app.core.logging import logger
from app.db import Chunk, session
from app.services.bm25 import bm25_scores

EMBED_BATCH = 25
EMBED_ATTEMPTS = 5
EMBED_WAIT_SECONDS = 20
RETRY_WAIT_SECONDS = 4
SEMANTIC_WEIGHT = 0.7


class RAGPipeline:

    def __init__(self):
        self.client = genai.Client(api_key=settings.GEMINI_API_KEY)

    # ── Text Extraction ───────────────────────────────────────────────────────

    def extract_text_from_pdf(self, source) -> List[Dict]:
        """
        Extract text page by page from a PDF (a path or an open file).
        Returns list of {"page": int, "text": str}
        """
        reader = PdfReader(source)
        pages = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            text = self._clean_text(text)
            if text.strip():
                pages.append({"page": i + 1, "text": text})
        logger.info(f"Extracted {len(pages)} pages")
        return pages

    def _clean_text(self, text: str) -> str:
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'[^\x20-\x7E\n]', '', text)
        return text.strip()

    # ── Chunking ──────────────────────────────────────────────────────────────

    def chunk_pages(self, pages: List[Dict]) -> List[Dict]:
        """
        Split each page's text into overlapping chunks.
        Returns list of {"page": int, "chunk_index": int, "text": str}
        """
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        chunks = []
        global_idx = 0
        for page_data in pages:
            page_chunks = splitter.split_text(page_data["text"])
            for chunk in page_chunks:
                if chunk.strip():
                    chunks.append({
                        "page": page_data["page"],
                        "chunk_index": global_idx,
                        "text": chunk.strip()
                    })
                    global_idx += 1
        logger.info(f"Created {len(chunks)} chunks")
        return chunks

    # ── Embedding ─────────────────────────────────────────────────────────────

    def _embed(self, texts: List[str], task_type: str) -> List[List[float]]:
        """Embed up to EMBED_BATCH texts, waiting out usage limits and short connection problems."""
        for attempt in range(EMBED_ATTEMPTS):
            try:
                response = self.client.models.embed_content(
                    model=settings.EMBEDDING_MODEL,
                    contents=texts,
                    config=types.EmbedContentConfig(task_type=task_type),
                )
                return [e.values for e in response.embeddings]
            except (APIError, httpx.TransportError) as e:
                code = e.code if isinstance(e, APIError) else None
                temporary = code in (None, 429, 500, 503, 504)  # None: no connection
                if not temporary or attempt == EMBED_ATTEMPTS - 1:
                    raise
                wait = EMBED_WAIT_SECONDS if code == 429 else RETRY_WAIT_SECONDS
                logger.warning(f"Embedding failed ({code or 'no connection'}), trying again in {wait}s")
                time.sleep(wait)

    def get_embedding(self, text: str) -> List[float]:
        """Embed a question. Fails at once on a limit, so that search can use keywords instead."""
        response = self.client.models.embed_content(
            model=settings.EMBEDDING_MODEL,
            contents=text,
            config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
        )
        return response.embeddings[0].values

    def get_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Embed document passages."""
        embeddings = []
        for i in range(0, len(texts), EMBED_BATCH):
            embeddings.extend(self._embed(texts[i:i + EMBED_BATCH], "RETRIEVAL_DOCUMENT"))
        return embeddings

    # ── Indexing ──────────────────────────────────────────────────────────────

    def build_index(self, doc_id: str, chunks: List[Dict], doc_name: str = "") -> int:
        """
        Embed all chunks of a document and save them with their vectors.
        The document name is embedded with each chunk, so that a passage such as a
        name and address at the top of a page is understood in context.
        Returns number of chunks indexed.
        """
        title = os.path.splitext(doc_name)[0].replace("_", " ")
        texts = [f"{title}\n{c['text']}" if title else c["text"] for c in chunks]
        embeddings = self.get_embeddings_batch(texts)

        vectors = np.array(embeddings, dtype="float32")
        faiss.normalize_L2(vectors)

        rows = [
            Chunk(document_id=doc_id, position=i, page=c["page"], text=c["text"], embedding=v.tobytes())
            for i, (c, v) in enumerate(zip(chunks, vectors))
        ]
        with session() as s:
            s.execute(delete(Chunk).where(Chunk.document_id == doc_id))
            s.add_all(rows)

        logger.info(f"Index built for doc {doc_id}: {len(chunks)} vectors")
        return len(chunks)

    # ── Search ────────────────────────────────────────────────────────────────

    def _load_chunks(self, doc_id: str) -> List[Dict]:
        with session() as s:
            query = select(Chunk).where(Chunk.document_id == doc_id).order_by(Chunk.position)
            return [
                {"page": c.page, "chunk_index": c.position, "text": c.text, "embedding": c.embedding}
                for c in s.scalars(query)
            ]

    def _load_index(self, doc_id: str):
        """Build the FAISS index in memory from the saved vectors."""
        chunks = self._load_chunks(doc_id)
        if not chunks:
            return None, []
        vectors = np.array([np.frombuffer(c["embedding"], dtype="float32") for c in chunks])
        index = faiss.IndexFlatIP(vectors.shape[1])   # Cosine similarity via inner product
        index.add(vectors)
        return index, chunks

    def _semantic_scores(self, query: str, doc_ids: List[str]) -> List[Dict]:
        """Every chunk with its cosine similarity to the query."""
        query_vec = np.array([self.get_embedding(query)], dtype="float32")
        faiss.normalize_L2(query_vec)

        hits = []
        for doc_id in doc_ids:
            index, chunks = self._load_index(doc_id)
            if index is None or index.ntotal == 0:
                continue
            scores, indices = index.search(query_vec, index.ntotal)
            hits += [self._hit(doc_id, chunks[i], score) for score, i in zip(scores[0], indices[0]) if i != -1]
        return hits

    @staticmethod
    def _hit(doc_id: str, chunk: Dict, score: float) -> Dict:
        return {
            "doc_id": doc_id,
            "page_number": chunk["page"],
            "chunk_index": chunk["chunk_index"],
            "text": chunk["text"],
            "score": float(score),
        }

    @staticmethod
    def _top(hits: List[Dict], top_k: int) -> List[Dict]:
        return sorted(hits, key=lambda h: h["score"], reverse=True)[:top_k]

    def semantic_search(self, query: str, doc_ids: List[str], top_k: int = 5) -> List[Dict]:
        """Rank chunks by meaning."""
        return self._top(self._semantic_scores(query, doc_ids), top_k)

    def keyword_search(self, query: str, doc_ids: List[str], top_k: int = 5) -> List[Dict]:
        """Rank chunks by exact words (BM25). Works without the embedding service."""
        chunks = [(doc_id, c) for doc_id in doc_ids for c in self._load_chunks(doc_id)]
        scores = bm25_scores(query, [c["text"] for _, c in chunks])
        return self._top([self._hit(d, c, s) for (d, c), s in zip(chunks, scores) if s > 0], top_k)

    def hybrid_search(self, query: str, doc_ids: List[str], top_k: int = 5) -> List[Dict]:
        """
        Rank by meaning (70%) and exact words (30%). The two scores use different
        scales, so each is first stretched to 0-1 across all chunks.
        "similarity" keeps the original cosine similarity.
        """
        hits = self._semantic_scores(query, doc_ids)
        if not hits:
            return []
        semantic = self._to_unit_range([h["score"] for h in hits])
        keyword = self._to_unit_range(bm25_scores(query, [h["text"] for h in hits]))
        for hit, s, k in zip(hits, semantic, keyword):
            hit["similarity"] = hit["score"]
            hit["score"] = SEMANTIC_WEIGHT * s + (1 - SEMANTIC_WEIGHT) * k
        return self._top(hits, top_k)

    @staticmethod
    def _to_unit_range(values: List[float]) -> List[float]:
        low, high = min(values), max(values)
        return [(v - low) / (high - low) if high > low else 0.0 for v in values]

    def get_full_text(self, doc_id: str) -> str:
        """Return all chunks concatenated for summarization."""
        chunks = self._load_chunks(doc_id)
        return "\n\n".join(c["text"] for c in chunks)


# Singleton
rag_pipeline = RAGPipeline()

# 🔬 AI Research & Knowledge Assistant

A production-ready REST API for intelligent document management, semantic search, RAG-powered question answering with citations, document comparison, summarization, and PyTorch document classification — built with **FastAPI**, **Google Gemini**, and **FAISS**.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    FastAPI REST API                      │
├──────────┬──────────┬───────────┬────────┬─────────────┤
│ /docs    │ /search  │/assistant │  /ml   │ /analytics  │
│ upload   │ semantic │   ask     │ train  │   stats     │
│ list     │ keyword  │ summarize │classify│             │
│ delete   │ hybrid   │ compare   │        │             │
└────┬─────┴────┬─────┴─────┬─────┴───┬────┴─────────────┘
     │          │           │         │
     ▼          ▼           ▼         ▼
┌─────────┐ ┌────────┐ ┌────────┐ ┌──────────────┐
│Document │ │ FAISS  │ │Gemini  │ │  PyTorch     │
│  Store  │ │ Index  │ │  LLM   │ │  Classifier  │
│(JSON DB)│ │(Vector)│ │  API   │ │   (.pt)      │
└─────────┘ └────────┘ └────────┘ └──────────────┘
```

---

## 📁 Project Structure

```
ai-research-assistant/
│
├── main.py                          # FastAPI app entry point
├── frontend/                        # React + TypeScript web app
├── requirements.txt
├── .env.example
│
├── app/
│   ├── api/routes/
│   │   ├── documents.py             # Upload, list, delete, reprocess
│   │   ├── search.py                # Semantic, keyword, hybrid search
│   │   ├── assistant.py             # QA, summarize, compare, sessions
│   │   ├── ml.py                    # Train, classify, predict
│   │   └── analytics.py             # Usage statistics
│   │
│   ├── core/
│   │   ├── config.py                # Centralised settings from .env
│   │   └── logging.py               # Structured logging
│   │
│   ├── models/
│   │   └── schemas.py               # Pydantic request/response models
│   │
│   ├── services/
│   │   ├── document_store.py        # JSON-backed metadata persistence
│   │   ├── rag_pipeline.py          # Extract → chunk → embed → FAISS index
│   │   ├── ai_service.py            # Gemini LLM: QA, summary, comparison
│   │   ├── conversation_memory.py   # Per-session conversation history
│   │   └── analytics.py             # Query tracking & usage metrics
│   │
│   └── ml/
│       └── classifier.py            # PyTorch model: train, save, predict
│
├── data/
│   ├── uploads/                     # Stored PDF files
│   ├── indexes/                     # FAISS indexes per document
│   └── models/                      # Saved PyTorch model + tokenizer
│
├── tests/
│   └── test_api.py                  # Integration tests
│
└── sample_docs/                     # Sample PDFs for testing
```

---

## ⚙️ Setup Instructions

### 1. Prerequisites
- Python 3.10 to 3.12
- Node.js 22 or newer (for the web app)
- A [Google Gemini API Key](https://aistudio.google.com/app/apikey)

### 2. Install
```bash
git clone https://github.com/Riyaj-shaik/AI-Research-Knowledge-Assistant.git
cd AI-Research-Knowledge-Assistant

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

### 3. Configure
```bash
cp .env.example .env
# Edit .env — add your GEMINI_API_KEY
```

### 4. Run
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 5. Run the web app
In a second terminal, with the API still running:
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. Vite forwards `/api` requests to the API on port 8000.
Set `VITE_API_URL` when building if the API is hosted on another address.

### 6. Open API Docs
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

---

## 🔑 Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | — | **Required.** Google Gemini API key |
| `GEMINI_MODEL` | `models/gemini-3.5-flash-lite` | LLM model for generation |
| `EMBEDDING_MODEL` | `models/gemini-embedding-001` | Embedding model |
| `CHUNK_SIZE` | `800` | Characters per document chunk |
| `CHUNK_OVERLAP` | `100` | Overlap between adjacent chunks |
| `TOP_K_RESULTS` | `10` | Number of chunks retrieved per query |
| `MAX_FILE_SIZE_MB` | `50` | Maximum PDF upload size |
| `LOG_LEVEL` | `INFO` | Logging verbosity |

---

## 📡 API Documentation

### Document Management

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/documents/upload` | Upload a PDF document |
| `GET` | `/documents/` | List all documents |
| `GET` | `/documents/{doc_id}` | Get document details |
| `GET` | `/documents/{doc_id}/file` | Open the original PDF |
| `DELETE` | `/documents/{doc_id}` | Delete a document |
| `POST` | `/documents/{doc_id}/reprocess` | Reprocess a document |

### Search

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/search/` | Search with semantic/keyword/hybrid mode |

### AI Assistant

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/assistant/ask` | Ask a question (with conversation memory) |
| `POST` | `/assistant/ask/stream` | Stream the answer with numbered sources (Server-Sent Events) |
| `POST` | `/assistant/summarize` | Summarize a document |
| `POST` | `/assistant/compare` | Compare multiple documents |
| `GET` | `/assistant/session/{id}` | Get conversation history |
| `DELETE` | `/assistant/session/{id}` | Clear conversation history |

### ML Classification

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/ml/train` | Train PyTorch classifier |
| `GET` | `/ml/status` | Check training status |
| `POST` | `/ml/classify/{doc_id}` | Classify an uploaded document |
| `POST` | `/ml/classify-text` | Classify raw text |

### Analytics

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/analytics/` | Get usage statistics |

---

## 🧪 Running Tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests/ -v

cd frontend
npm test
```

---

## 🔧 Design Decisions

### Chunking Strategy
- **RecursiveCharacterTextSplitter** with `chunk_size=800`, `chunk_overlap=100`
- Splits on paragraph → sentence → word boundaries to preserve semantic coherence
- Overlap prevents critical context being split across chunk boundaries

### Vector Search
- **FAISS IndexFlatIP** with L2-normalized vectors = cosine similarity
- One FAISS index per document for efficient per-document and cross-document search
- Hybrid search combines semantic (70%) + BM25 keyword (30%) scores and is used to answer questions
- Each passage is embedded together with its document title

### Measuring Search Quality
- `python -m evaluation.run` scores each search mode on 50 questions about 5 fictional policy PDFs
- After changing how passages are embedded, rebuild existing indexes with `python -m app.reindex`

### Search Mode Selection
- **Semantic**: Best for conceptual queries ("explain the methodology")
- **Keyword**: Best for exact term lookup ("find mentions of BERT")
- **Hybrid**: Best general-purpose option

### Streaming Answers
- The numbered sources are sent before the first word, so citations work while the answer is still being written
- The model cites `[1]`, `[2]`; the web app links a number only if that source was really sent
- A turn is saved to memory only if the full answer was produced

### PyTorch Classifier
- Average of word embeddings (`EmbeddingBag`, ignoring padding) → Dense(128) → Dense(64) → Softmax
- One example per category is held out for validation
- Trained on domain-representative synthetic data per category
- Automatically classifies documents on upload once trained

### Conversation Memory
- In-memory per-session store (last 20 turns)
- Last 6 turns injected into LLM context for multi-turn QA

---

## ⚠️ Limitations
- Free Gemini API tier has rate limits — large documents may slow indexing
- Conversation memory resets on server restart (no persistent session DB)
- The classifier learns from 43 short hand-written examples, so treat its categories as a demo until it is trained on real labeled documents
- PDF text extraction may struggle with scanned/image-based PDFs

---

## 🚀 Future Improvements
- PostgreSQL/SQLite for persistent document metadata
- Redis for session memory persistence
- OCR support for scanned PDFs (Tesseract)
- Docker + docker-compose for containerized deployment
- Reranking of retrieved passages
- Multi-user authentication with JWT

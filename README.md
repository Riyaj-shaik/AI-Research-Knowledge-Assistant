# AI Research & Knowledge Assistant

Upload PDFs, ask questions and get answers that link to the exact page they came from.

**[Open the live app](https://pdf-research-assistant-onnc.onrender.com)** and choose **Try the demo**. No account is needed. The free server sleeps when unused, so the first visit can take about a minute.

![An answer with numbered citations next to the cited PDF page](docs/screenshot.png)

Built with React, TypeScript, FastAPI, PostgreSQL, Google Gemini, FAISS and PyTorch.

## How it works

```
React web app  ──/api──▶  FastAPI  ──▶  PostgreSQL: users, documents, passages + vectors, chats
                             │
                             ├──▶  FAISS: ranks passages by meaning
                             ├──▶  BM25: ranks passages by exact words
                             └──▶  Gemini: creates vectors and writes the answer
```

**Upload:** extract the text of each page → split it into passages → create a vector for each → save.

**Ask:** find the 10 best passages → send them to the browser → stream Gemini's answer with `[1]`, `[2]` citations → save the chat.

## Run it

You need Python 3.12, Node.js 24 and a [Gemini API key](https://aistudio.google.com/app/apikey).

```bash
git clone https://github.com/Riyaj-shaik/AI-Research-Knowledge-Assistant.git
cd AI-Research-Knowledge-Assistant
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Then add GEMINI_API_KEY and SECRET_KEY
uvicorn main:app --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. No database setup is needed: without `DATABASE_URL`, the app uses a local SQLite file.

## Settings

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | none | **Required** |
| `SECRET_KEY` | random | Signs login cookies. Without a fixed value, a restart logs everyone out |
| `DATABASE_URL` | `sqlite:///data/app.db` | PostgreSQL address when hosted |
| `COOKIE_SECURE` | `false` | Set to `true` on HTTPS |
| `GEMINI_MODEL` | `models/gemini-3.5-flash-lite` | Writes the answers |
| `EMBEDDING_MODEL` | `models/gemini-embedding-001` | Creates the vectors |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `800` / `100` | Passage length and overlap, in characters |
| `TOP_K_RESULTS` | `10` | Passages used for each answer |
| `MAX_FILE_SIZE_MB` | `50` | Largest PDF |
| `MAX_DOCUMENTS_PER_USER` | `20` | Documents per account |
| `MAX_QUESTIONS_PER_DAY` | `100` | Questions per account per day |

## Put it online

The `Dockerfile` builds the web app and the API into one image, served at one address.

1. Create a free PostgreSQL database, for example on [Neon](https://neon.tech), and copy its address.
2. On [Render](https://render.com), choose **New → Web Service**, select this repository, then **Docker** and the free plan.
3. Add `GEMINI_API_KEY`, `DATABASE_URL`, a random `SECRET_KEY` and `COOKIE_SECURE=true`.

`render.yaml` has the same settings for Render Blueprints.

## API

All routes need a login except register, log in, log out, demo and the health check. Interactive docs: http://localhost:8000/docs

### Accounts

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/register` | Create an account |
| `POST` | `/auth/login` | Log in |
| `POST` | `/auth/demo` | Temporary account with a sample PDF |
| `POST` | `/auth/logout` | Log out |
| `GET` | `/auth/me` | Who is logged in |

### Document Management

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/documents/upload` | Upload a PDF document |
| `GET` | `/documents/` | List your documents |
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
| `GET` | `/analytics/` | Statistics about your documents and questions |

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
cd frontend && npm test
```

GitHub Actions runs them on every push, with PostgreSQL, and checks that the Docker image starts within 512 MB of memory.

`python -m evaluation.run` scores each search mode on 50 questions about 5 fictional policy PDFs.

## Design decisions

- **The PDFs and vectors are in the database.** Free hosting deletes local files on every restart. FAISS indexes are built in memory from the saved vectors for each question, which is fast for a few documents per user but would need a vector database such as pgvector for large collections.
- **The login token is in an HttpOnly cookie**, not in local storage, so page scripts cannot read it. The PDF viewer also sends it automatically.
- **Every document query includes the owner.** Another user's document returns 404, the same as a missing one.
- **Sources are sent before the first word of an answer**, so citations work while it is still being written.
- **A chat turn is saved only when the answer is complete.**
- **Each passage is embedded with its document title.** Without it, a name at the top of a resume ranked last for "what is the name of the person?".
- **Search combines meaning (70%) and exact words (30%).** If the embedding service is down, exact words alone are used.

## Limitations

- Scanned PDFs have no text to read, so they fail to index.
- There is no email verification or password reset.
- The free Gemini tier allows 100 passages a minute, so long documents take a while to index.
- The PyTorch topic classifier learns from 43 short examples, so treat its categories as a demo.

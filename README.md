# Lumen: Enterprise AI Knowledge Assistant

**Ask questions across your company's documents and get answers you can trust:** streamed in real time, every claim linked to a verified source, and an honest "not in your documents" instead of a guess.

Lumen is a full-stack **Retrieval-Augmented Generation (RAG)** platform for a company workspace. Teams upload policies and handbooks (PDF, DOCX, TXT) into shared knowledge bases. Hybrid search finds the right passages, an LLM answers only from them, and managers see which questions the documents can't answer yet. Access is governed by a role hierarchy and recorded in an audit log.

![Streaming answer with a verified citation](docs/screenshots/07-chat-answer-with-citations.png)

**Stack:** FastAPI · SQLAlchemy 2 · PostgreSQL 18 + pgvector + full-text search · Alembic · OpenAI-compatible LLM and embeddings (OpenAI, OpenRouter, Azure, local) · React 18 + TypeScript + Vite + Tailwind CSS 4 · Docker · GitHub Actions

### Results at a glance

| | |
|---|---|
| **Answer accuracy** on a labelled set of 18 questions: right document cited *and* expected facts present | **100%** |
| **Hallucinations** on 6 unanswerable questions, including a prompt-injection attempt | **0** |
| **Retrieval** hit@5 / MRR, hybrid | **100% / 0.97** |
| **Latency** p50 / p95, end to end | **1.2s / 1.7s** |
| **Automated tests**: backend (unit + pgvector integration) / frontend | **255 / 36** |

These come from [`backend/scripts/evaluate_rag.py`](backend/scripts/evaluate_rag.py). The method, per-question results and limits are in **[docs/EVALUATION.md](docs/EVALUATION.md)**.

---

## Contents
[Features](#features) · [Screenshots](#screenshots) · [Architecture](#architecture) · [RAG pipeline](#rag-pipeline) · [Roles](#roles--permissions) · [Getting started](#getting-started) · [Configuration](#configuration) · [Testing & evaluation](#testing--evaluation) · [Demo walkthrough](#demo-walkthrough) · [Design decisions](#design-decisions--trade-offs) · [Roadmap](#roadmap)

## Features

### AI and retrieval
- **Hybrid search:** pgvector semantic search plus PostgreSQL full-text search, fused with **Reciprocal Rank Fusion**. Embeddings understand meaning ("vacation" ≈ "annual leave"); keywords catch exact terms such as policy codes (`ZX4471`, `TR-204`).
- **Streaming answers** over server-sent events, with a **Stop** button. A stopped or failed answer saves nothing, and the model's internal "no answer" marker is never streamed to the user.
- **Verified citations:** every `[n]` marker is checked against the passages actually sent to the model. Invented sources are removed, and uncited answers are flagged.
- **Honest "not found":** unrelated questions never reach the LLM, because a relevance threshold applies before generation.
- **Source viewer:** click a citation to read the passage in context, with the supporting sentences highlighted.
- **Conversation memory:** follow-up questions understand earlier turns.
- **Ingestion pipeline:** page-aware PDF extraction, DOCX with tables, text cleaning, sentence-based overlapping chunks, batched embeddings, all in the background with live status.

### Product
- **Insights** (Managers and up): answer rate, groundedness, satisfaction, p50/p95 latency, questions per day, the most-cited documents and 👎 answers with comments. It also shows **knowledge gaps**: repeated questions the documents couldn't answer, so the team knows what to write next. Insights are anonymous by design.
- **Answer feedback:** 👍/👎 with an optional comment, plus copy and response time.
- **Command palette (⌘K):** jump to any page, knowledge base, document or chat, or "Ask AI" from anywhere.
- **Dark mode** (light, dark or system), a responsive layout from 390px phones to wide desktops, and keyboard and screen-reader support.

### Security and governance
- **Role hierarchy:** Viewer < Member < Manager < Admin, enforced on every endpoint, with row-level rules (Members manage only their own uploads).
- **Audit log** (Admins): sign-ins, failed and throttled sign-ins with IP, uploads, deletions, role and status changes. Entries survive account removal.
- **Login rate limiting:** 5 failures per email and IP in 5 minutes returns 429 with `Retry-After`.
- **Safe defaults:** new sign-ups are read-only Viewers; bcrypt; JWT with HS256 only; upload type sniffing and streaming size limits; path-safe storage; prompt-injection hardening; secrets only in the environment; no request bodies in logs.

## Screenshots

| Dashboard | Streaming answer with citations |
|---|---|
| ![Dashboard](docs/screenshots/03-dashboard.png) | ![Answer](docs/screenshots/07-chat-answer-with-citations.png) |
| **Source viewer: passage in context** | **Insights: knowledge gaps and quality** |
| ![Source viewer](docs/screenshots/15-source-viewer.png) | ![Insights](docs/screenshots/16-insights.png) |
| **Command palette (⌘K)** | **Audit log** |
| ![Command palette](docs/screenshots/18-command-palette.png) | ![Audit log](docs/screenshots/17-audit-log.png) |
| **Dark mode** | **Dark mode: chat** |
| ![Dark dashboard](docs/screenshots/19-dark-dashboard.png) | ![Dark chat](docs/screenshots/20-dark-chat.png) |
| **Users & roles (Admin)** | **The same knowledge base as a Viewer** |
| ![Users and roles](docs/screenshots/13-admin-users-roles.png) | ![Viewer](docs/screenshots/14-viewer-read-only.png) |
| **Knowledge base and documents** | **Mobile** |
| ![Knowledge base](docs/screenshots/05-knowledge-base-detail.png) | <img src="docs/screenshots/12-mobile-chat.png" width="260" alt="Mobile chat"> |

More: [sign in](docs/screenshots/01-login.png), [documents](docs/screenshots/06-documents.png), [conversation](docs/screenshots/08-chat-conversation.png), [new chat](docs/screenshots/09-chat-new.png), [history](docs/screenshots/10-chat-history.png), [settings](docs/screenshots/11-settings.png), [dark insights](docs/screenshots/21-dark-insights.png).

## Architecture

```
┌──────────────────────┐ JSON / SSE + JWT ┌────────────────────────────────────────┐       ┌───────────────────────────┐
│ React SPA (Vite)     │ ───────────────▶ │ FastAPI                                │  SQL  │ PostgreSQL 18             │
│ pages · UI kit       │     /api/v1      │  api/          routes, DI, permissions │ ────▶ │  pgvector HNSW (cosine)   │
│ streaming chat · ⌘K  │                  │  services/     use cases, audit        │       │  GIN full-text index      │
│ dark mode            │                  │  repositories/ data access             │       │  users · KBs · documents  │
└──────────────────────┘                  │  rag/          extract → chunk → embed │       │  chunks · conversations   │
       nginx (Docker): /api → backend,    │                hybrid retrieve (RRF) → │       │  messages · audit_events  │
       unbuffered SSE                     │                prompt → stream → verify│ ────▶ LLM + embeddings
                                          └────────────────────────────────────────┘       (any OpenAI-compatible API)
```

The backend is layered: routes parse input and check permissions; services hold the use cases and write audit events; repositories own the SQL; `rag/` holds pure, independently tested pipeline steps behind small interfaces (`EmbeddingProvider`, `LLMProvider`). See **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** for request flows and the security model, and **[docs/API.md](docs/API.md)** for all 34 endpoints. Generated from the code, the themed interactive version is at `/docs`.

## RAG pipeline

**Ingestion** (background, after upload):
```
upload → validate (extension + magic bytes + streaming size limit) → store under <user>/<doc-id>.<ext>
  → extract (pypdf per page · python-docx paragraphs + tables · UTF-8) → clean (NFKC, de-hyphenate, unwrap)
  → chunk (sentences packed to 500 tokens, 75-token overlap, page range) → embed (batched, checked)
  → replace chunks in one transaction → ready | failed (+ reason)
```

**Answering:**
```
question ─┬─ embed → pgvector top-20 (cosine ≥ 0.30)            ─┐
          └─ to_tsvector @@ OR-query → full-text top-20 (≥ 0.15) ─┴─ Reciprocal Rank Fusion → top 5
             │ nothing relevant → "not in your documents" (LLM not called)
             ▼
          prompt = grounding rules + last 6 turns + numbered <source> blocks + question
             ▼
          LLM streams tokens ──(SSE)──▶ browser          · sentinel held back, never shown
             ▼
          verify [n] against the sources sent → save answer + citations + found/grounded/latency
```

**Honesty is enforced in code, not only in the prompt:**
- Below the relevance floor, the LLM is never called.
- The model's "no answer" sentinel becomes an honest reply.
- Invented citation numbers are deleted.
- Uncited answers are flagged `grounded: false` for the UI to warn about.

## Roles & permissions

| Capability | Viewer | Member | Manager | Admin |
|---|:-:|:-:|:-:|:-:|
| Browse knowledge bases and documents; ask questions (private chats) | ✓ | ✓ | ✓ | ✓ |
| Upload documents; manage **own** uploads | | ✓ | ✓ | ✓ |
| Manage **anyone's** documents; create, rename and delete knowledge bases | | | ✓ | ✓ |
| **Insights** (anonymous answer analytics and knowledge gaps) | | | ✓ | ✓ |
| Users and roles, **audit log** | | | | ✓ |

The single source of truth is `app/core/permissions.py`, enforced on the server for every request. `/auth/me` returns the user's permissions so the UI only offers what's allowed. The first account becomes Admin and later sign-ups are Viewers (configurable). Admins can't change themselves, and the last active admin can't be removed.

## Getting started

### Option A: Docker (whole stack)
```bash
cp .env.example .env && cp backend/.env.example backend/.env   # set OPENAI_API_KEY (+ OPENAI_BASE_URL for OpenRouter)
docker compose up --build                                        # → http://localhost:8080
docker compose exec backend python scripts/seed_demo.py           # demo data: demo@example.com / Password123
```

### Option B: Local development
**Prerequisites:** Python 3.11+, Node 20+, and PostgreSQL 16+ with pgvector (`brew install postgresql@18 pgvector`), or just `docker compose up -d db`.

```bash
# Database (once; the pgvector extension needs a superuser)
psql -d postgres -c "CREATE ROLE kb_user LOGIN PASSWORD 'kb_password'" -c "CREATE DATABASE kb_assistant OWNER kb_user"
psql -d kb_assistant -c "CREATE EXTENSION IF NOT EXISTS vector"

# Backend → http://localhost:8000/docs
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env   # set OPENAI_API_KEY
alembic upgrade head && uvicorn app.main:app --reload
python scripts/seed_demo.py                                    # optional demo data

# Frontend → http://localhost:5173
cd frontend && npm install && npm run dev
```

## Configuration

All settings come from environment variables. See [`backend/.env.example`](backend/.env.example).

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://kb_user:kb_password@localhost:5432/kb_assistant` | Connection string |
| `JWT_SECRET_KEY` | `change-me` (rejected when `ENVIRONMENT=production`) | Token signing |
| `DEFAULT_SIGNUP_ROLE` | `viewer` | Role for self-registered users |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` | — / OpenAI | Any OpenAI-compatible endpoint (e.g. `https://openrouter.ai/api/v1`) |
| `LLM_MODEL` / `EMBEDDING_MODEL` | `gpt-4o-mini` / `text-embedding-3-small` | Prefix with `openai/` on OpenRouter |
| `RETRIEVAL_TOP_K` / `RETRIEVAL_MIN_SCORE` / `RETRIEVAL_KEYWORD_SLACK` | `5` / `0.30` / `0.15` | Hybrid retrieval |
| `CHUNK_SIZE_TOKENS` / `CHUNK_OVERLAP_TOKENS` | `500` / `75` | Chunking |
| `LLM_TEMPERATURE` / `LLM_CONTEXT_MAX_TOKENS` | `0.1` / `3500` | Generation |
| `MAX_UPLOAD_SIZE_MB` / `UPLOAD_DIR` | `20` / `./storage/uploads` | Uploads |

## Testing & evaluation

```bash
cd backend && pytest --cov=app                      # 255 tests
cd frontend && npm test                             # 36 tests
cd backend && python scripts/evaluate_rag.py --output ../docs/EVALUATION.md   # live quality evaluation
```

- **Unit tests** run on SQLite with mocked AI providers: a deterministic hashing embedder and a scripted, streaming fake LLM.
- **Integration tests** run on **real PostgreSQL + pgvector**. They cover hybrid retrieval and RRF, keyword rescue below the semantic threshold, HNSW filtered search, streaming over SSE (sentinel hidden, errors save nothing), conversations and analytics.
- **Security tests:** every role against every protected endpoint; Member own-upload rules; admin safeguards; login throttling; audit coverage and pagination; tampered, expired and `none`-algorithm JWTs; upload attacks (renamed binaries, size, path traversal).
- **Frontend tests:**
  - SSE parsing, including events split across network chunks
  - the command palette respecting permissions
  - feedback, the source viewer and its highlight
  - dialog focus trapping, and a regression test for the Stop button
- **CI** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)): lint; migrations up, down and up plus `alembic check`; the full suite on a pgvector service; frontend tests and build.
- **Browser checks** (headless Chrome, live models): 13 end-to-end feature checks, and every page measured at 390, 768, 1054 and 1440px with no overflow.

## Demo walkthrough

A five-minute script for interviews. Run `scripts/seed_demo.py` first, then sign in as `demo@example.com` / `Password123`.

1. **Dashboard:** workspace stats, upload activity and library health. Press **⌘K** to show the command palette.
2. **Streaming plus exact-term search:** ask *"What approval is needed for ZX4471 trips, and what is the hotel limit in London?"*
   - *Point:* tokens stream in, and keyword search catches the code `ZX4471`.
3. **Trust:** click the citation card to open the **source viewer**, with the cited sentences highlighted. Rate the answer 👍.
4. **Honesty:** ask *"What is the stock option vesting schedule?"* to get "No answer in your documents". Then ask *"Who won the World Cup?"*: the LLM isn't even called.
5. **Stop:** ask for a long summary and press Stop. Nothing is saved, and the question returns to the box.
6. **Insights:** answer rate, satisfaction and latency, and the **knowledge gap** you just created, with "Add documents".
7. **Governance:**
   - In **Users & Roles**, make someone a Viewer, then sign in as them: there's no upload area, and the API returns 403s.
   - The **Audit log** shows every change, including failed sign-ins with IP.
8. **Quality:** open [docs/EVALUATION.md](docs/EVALUATION.md): 24 labelled questions, semantic vs hybrid retrieval, 0 hallucinations.
9. **Engineering:** the themed API docs at `/docs`, the CI run, toggling dark mode, and resizing to phone width.

## Design decisions & trade-offs

| Decision | Why | Trade-off |
|---|---|---|
| pgvector + Postgres full-text in one DB | One datastore; filters, joins and both searches in SQL; transactional | A dedicated search engine scales further |
| RRF to fuse semantic and keyword | No score calibration needed; robust | Can demote a semantic winner when common words match (see the evaluation) |
| Relevance floor before the LLM, with keyword slack | Honest "not found" and no spend on noise, while exact terms still count | Needs calibration per embedding model |
| Verify citations in code | Prompts can't guarantee behaviour | Small parser to maintain |
| SSE streaming via `fetch` | Works with POST, auth headers and cancellation; simple through proxies | One-way only (enough for answers) |
| Save the exchange only when streaming completes | A stopped or failed answer leaves no half-written history | A stopped answer can't be resumed |
| No LangChain | The pipeline is about 400 lines, fully tested and explainable | More code to own |
| Background tasks for ingestion | No extra infrastructure | Single process; a durable queue is on the roadmap |
| In-memory login limiter | Zero dependencies | Per process; Redis for multiple instances |
| JWT in `localStorage` | Simple SPA auth | XSS exposure; httpOnly cookies are on the roadmap |
| Anonymous insights | Useful to managers without surveilling individuals | Can't follow up with a specific person |

## Roadmap
- A durable job queue for ingestion, with progress for large files; OCR for scanned PDFs
- A cross-encoder re-ranker on top of RRF; per-knowledge-base permissions and multiple workspaces
- httpOnly cookie sessions with refresh tokens; SSO (OIDC/SAML)
- Object storage (S3/GCS) for uploads, behind the existing `FileStorage` interface
- Scheduled evaluation runs in CI against a fixed corpus, to catch quality regressions

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Macharla Naga Manoj Reddy.

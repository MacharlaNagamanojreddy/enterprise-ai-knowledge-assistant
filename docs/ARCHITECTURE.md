# Architecture

## System overview

```
Browser ──▶ React SPA ──/api/v1──▶ FastAPI ──SQL──▶ PostgreSQL + pgvector
                                     │
                                     └──HTTPS──▶ LLM + embedding provider (OpenAI-compatible)
```

In Docker, nginx serves the built SPA and proxies `/api/` to the backend, so the browser talks to one origin. In development, Vite's dev server does the same proxying.

## Backend layers

| Layer | Folder | Rules |
|---|---|---|
| API | `app/api` | Parse input with Pydantic, call one service, return a schema. No business logic or SQL. Dependencies are wired in `deps.py`. |
| Services | `app/services` | The use cases (auth, knowledge bases, documents, processing, search, QA, conversations, dashboard). They raise domain errors from `core/exceptions.py` and never import FastAPI. |
| Repositories | `app/repositories` | Every query takes an `owner_id` and filters by it. This is the main user-isolation boundary. |
| RAG | `app/rag` | Pure steps: `extraction`, `cleaning`, `chunking`, `tokens`, `embeddings`, `retrieval`, `prompts`, `llm`, `citations` and `pipeline`. Providers sit behind `EmbeddingProvider` and `LLMProvider` protocols. |
| Core | `app/core` | Settings (`pydantic-settings`), bcrypt and JWT, domain exceptions, logging. |
| Data | `app/models`, `app/db`, `alembic/` | SQLAlchemy 2 models; Alembic is the only way the schema changes. |

Domain errors map to HTTP in a single handler in `main.py`:

| Error | HTTP status |
|---|---|
| `NotFoundError` | 404 |
| `ConflictError` | 409 |
| `AuthenticationError` | 401 |
| `PermissionDeniedError` | 403 |
| `ServiceUnavailableError` | 503 |
| invalid upload | 422 |
| file too large | 413 |

## Request flows

### Upload and ingestion
1. `POST /knowledge-bases/{id}/documents` checks ownership and validates the file: the extension, the magic bytes, and a size limit enforced while streaming.
2. The file is stored under a key the server generates. A `documents` row is created with status `pending`, and the API responds **201** right away.
3. A `BackgroundTasks` job runs `DocumentProcessor.process`, which opens its own database session:
   - mark the document `processing`
   - extract and clean the text, then chunk it
   - embed **all** chunks
   - in one transaction, delete the old chunks, insert the new ones and mark the document `ready`
4. Any failure marks the document `failed` with a message safe to show users. Unexpected errors are logged in full but shown generically.

### Hybrid retrieval
1. Embed the question, then run two searches in the same transaction, both filtered to processed documents and the chosen knowledge bases:
   - **semantic:** pgvector cosine distance on the HNSW index, with iterative scan
   - **keyword:** `to_tsvector('english', content) @@ query` on a GIN expression index, with OR semantics and ranked by `ts_rank_cd`
2. Keep semantic hits with cosine ≥ `RETRIEVAL_MIN_SCORE`, and keyword hits with cosine ≥ `min_score - RETRIEVAL_KEYWORD_SLACK`.
3. Fuse the two ranked lists with Reciprocal Rank Fusion (`Σ 1/(60 + rank)`), take the top-k, and record which method found each passage.

### Streaming answer (`POST /conversations/{id}/messages/stream`)
1. Check ownership before streaming, so a missing or foreign conversation returns a normal 404.
2. A generator with **its own database session** (the request's session ends before the stream does):
   - prepares the sources (or emits `done` with "not found")
   - streams LLM tokens as `event: token`, holding back output while it could still be the "no answer" sentinel
   - finalizes: verifies citations, then saves the question and the answer with `found`, `grounded`, `latency_ms` and `model`
   - emits `event: done` with the saved messages
3. On provider errors it emits `event: error` and saves nothing. A client abort also saves nothing.

### Question in a conversation
1. `POST /conversations/{id}/messages` checks ownership and loads the last 6 messages as history.
2. `RAGPipeline.answer`:
   - **retrieve:** owner, ready documents, optional KB scope, score ≥ minimum
   - if nothing was found, return the "not found" answer without calling the LLM
   - **select sources** within the token budget, then **build the prompt** and call the **LLM**
   - turn the sentinel into "not found", and **verify citations**
3. Both messages are stored with their citations. If the AI fails, the endpoint returns 503 and nothing is stored.

## Analytics, feedback and audit
- **Answer analytics:** assistant messages store `found`, `grounded`, `latency_ms`, `model` and `feedback` (±1 with an optional comment). `InsightsService` pairs each question with its answer and aggregates over a window. Knowledge gaps are unanswered questions grouped by normalised text. The output is anonymous.
- **Audit:** `audit_service.record()` is called after an action succeeds. Rows keep `actor_email`, and `actor_id` is SET NULL, so the trail survives account removal. Rows are stamped in Python with microsecond precision, so the newest-first order and the cursor pagination (`before=`) are unambiguous.

## Security model
- **Authentication:** bcrypt hashes. JWTs signed with HS256, and only HS256 is accepted (`none` is rejected). A token's `type` and `exp` are checked, and the user must exist and be active on every request.
- **Isolation:** owner filters in every repository query and inside the vector search SQL. Another user's IDs return 404.
- **Uploads:**
  - the type is decided by the server, not by the client's header
  - size limits are enforced while streaming
  - storage keys are generated, so path traversal isn't possible
  - writes are atomic, and orphaned files are cleaned up
- **LLM:**
  - source text sits inside `<source>` tags it can't close
  - the system prompt tells the model to treat source text as data
  - citations are verified against the sources that were actually sent
- **Login throttling:** 5 failed sign-ins per (email, IP) within 5 minutes returns 429 with `Retry-After`. Failed and throttled attempts are audited with the IP.
- **Secrets:** read only from the environment. The dev JWT secret is rejected in production. `/system/info` exposes configuration, never keys. HTTP and SDK loggers are kept at WARNING, so request bodies never reach the logs.

## Testing strategy
- Unit tests on SQLite with fake providers (`tests/fakes.py`).
- PostgreSQL + pgvector integration tests by **overriding the `engine` fixture**, so the same fixtures and API client run against the real database.
- The migration is checked offline (rendered SQL) and online in CI (`upgrade`, `downgrade`, `upgrade`, `alembic check`).
- Frontend: Vitest + Testing Library for rendering logic that matters, such as citation chips, HTML safety, answer states, the composer and error parsing.

## Key decisions
See the trade-off table in the [README](../README.md#design-decisions--trade-offs).

# KB Handover And Code Review Guide

This document is meant to be handed to another LLM or engineer for a code
review. It describes what the product does, how each user flow moves through
the code, which files own each behavior, and where the likely bottlenecks or
improvement opportunities are.

Use this as the review prompt:

```text
You are reviewing a Turbo + pnpm monorepo for a RAG knowledge base called Saga.
Read this handover first, then inspect the referenced files in the repository.
Focus on correctness, scalability, security, deployment simplicity, data model
quality, queue reliability, RAG quality, and frontend/backend contract issues.
Return concrete improvements with file names, function names, risks, and a
suggested implementation order.
```

## 1. Product Summary

Saga is a personal knowledge base. A user signs up, adds sources, waits for
ingestion jobs to finish, sees processed documents in the library, then asks
questions across those documents. The backend retrieves relevant chunks from
Postgres/pgvector, sends them to an LLM, stores the chat messages, and returns
answer citations to the frontend.

Active source types:

- YouTube URL: transcript ingestion.
- GitHub public repository URL: README/docs/text files ingestion.
- PDF upload: server-side text extraction.
- Local text upload: `.txt`, `.md`, `.markdown`.

Visible but disabled source types:

- Website.
- Notion.
- Google Docs.
- Audio.
- Other document formats.

The API prefix is `/api`. There is no `/api/v1`.

## 2. Monorepo Shape

The repo is a Turbo workspace controlled from the root with pnpm.

```text
apps/api      FastAPI API, SQLAlchemy models, services, repositories, source adapters, Celery task definitions
apps/web      Next.js app-router frontend, Zustand store, API client, Saga UI
apps/worker   Celery worker package wrapper that reuses apps/api code
apps/redis    Local Redis helper package
```

Root workspace files:

- `package.json`: root pnpm command surface.
- `pnpm-workspace.yaml`: includes `apps/*`.
- `turbo.json`: defines `dev`, `start`, `build`, `test`, DB tasks.
- `requirements.txt`: Python dependencies shared by API and worker.
- `pyproject.toml`: Python project/test config.
- `.env.example`: expected runtime environment variables.
- `README.md`: quick start and hosting notes.
- `arch.md`: high-level architecture.
- `CODE_GUIDE.md`: this handover.

Root commands:

```bash
pnpm install
pnpm run db:init
pnpm run dev
pnpm run db:migrate
pnpm run db:migration -- -m "message"
pnpm run queue:inspect
pnpm run queue:ui
pnpm run queue:enqueue-pending
pnpm run test --force
pnpm run build --force
```

## 3. Runtime Architecture

```text
Browser
  -> Next.js web app
  -> FastAPI API
  -> Postgres stores durable state
  -> Redis dispatches ingestion work
  -> Celery worker processes ingestion jobs
  -> Postgres stores sources, documents, chunks, chats, jobs
```

Important rule:

```text
Postgres is the source of truth.
Redis is only the queue/broker.
Flower is only an operator UI for Celery.
```

Production should run these as separate services:

- Web: Next.js.
- API: FastAPI/Uvicorn.
- Worker: Celery.
- Redis: queue broker/result backend.
- Postgres: app data plus pgvector.
- Flower: optional internal dashboard only.

## 4. Configuration

Main settings file:

- `apps/api/app/config/settings.py`
  - `ROOT_DIR`
  - `ENV_FILE`
  - `Settings`
  - `get_settings()`
  - `settings`

Settings read from the repo-root `.env`.

Important env vars:

- `API_PREFIX=/api`
- `DATABASE_URL`
- `REDIS_URL`
- `INGESTION_QUEUE_NAME`
- `CORS_ORIGINS`
- `JWT_SECRET_KEY`
- `ACCESS_TOKEN_EXPIRE_MINUTES`
- `REFRESH_TOKEN_EXPIRE_DAYS`
- `LLM_PROVIDER`
- `LLM_MODEL`
- `EMBEDDING_PROVIDER`
- `EMBEDDING_MODEL`
- `EMBEDDING_DIMENSIONS`
- `AICREDITS_BASE_URL`
- `AICREDITS_API_KEY`
- `FLOWER_PORT`
- `FLOWER_UNAUTHENTICATED_API`

Current embedding defaults:

```text
EMBEDDING_MODEL=baai/bge-en-icl
EMBEDDING_DIMENSIONS=4096
```

Review note: pgvector `ivfflat` does not support vectors above 2000 dimensions,
so the current 4096-dimension setup uses exact cosine ordering, not an ANN
index. This is one of the biggest scale bottlenecks.

## 5. Backend Application Boot

Entry point:

- `apps/api/app/main.py`
  - `create_app()`
  - creates FastAPI app.
  - adds CORS from `settings.cors_origin_list`.
  - adds request logging middleware.
  - registers exception handlers.
  - includes `api_router` under `settings.api_prefix`.
  - exports `app = create_app()`.

Router composition:

- `apps/api/app/api/router.py`
  - includes `health`, `auth`, `providers`, `sources`, `jobs`, `documents`,
    `retrieval`, `chat`.

Database session:

- `apps/api/app/db/session.py`
  - creates async SQLAlchemy engine with `create_async_engine`.
  - creates `AsyncSessionLocal`.
- `apps/api/app/db/deps.py`
  - `get_db()` FastAPI dependency.

Error response shape:

- `apps/api/app/core/exceptions.py`
  - `AppError`, `AuthError`, `NotFoundError`, `ProviderError`,
    `ValidationError`.
- `apps/api/app/core/exception_handlers.py`
  - converts `AppError` into:

```json
{
  "error": {
    "code": "validation_error",
    "message": "..."
  }
}
```

Frontend error parsing expects this shape in:

- `apps/web/src/lib/api.js`
  - `request()`

## 6. Frontend Application Boot

Entry files:

- `apps/web/app/layout.js`
  - imports global CSS.
  - mounts `Toaster`.
  - sets metadata.
- `apps/web/app/page.js`
  - redirects `/` to `/app/library`.
- `apps/web/app/app/layout.jsx`
  - wraps protected app routes in `Workspace`.

Protected shell:

- `apps/web/src/components/Workspace.jsx`
  - checks `token` in Zustand.
  - redirects to `/auth` when missing.
  - calls `refreshWorkspace()` when token exists.
  - renders the fixed `Sidebar` plus main route content.

Global frontend state:

- `apps/web/src/store/useSagaStore.js`
  - Zustand store.
  - persisted auth state key: `saga.auth`.
  - persists only `token` and `user`.
  - keeps non-persisted runtime state for documents, jobs, source types,
    sessions, active session, messages, loading, error.

API client:

- `apps/web/src/lib/api.js`
  - `API_BASE = NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000/api"`
  - `request(path, options)`
  - attaches `Authorization: Bearer <token>` for protected calls.
  - handles JSON and multipart `FormData`.

Review note: access tokens are stored in browser persisted state. This is
simple, but an httpOnly cookie approach would be more secure for production.

## 7. Authentication Flow

User flow:

```text
User opens /auth
User signs up or logs in
Frontend stores token and user
Frontend refreshes workspace data
Frontend redirects to /app/library
```

Frontend files:

- `apps/web/app/auth/page.jsx`
  - `AuthPage()`
  - local `mode` state: login/signup.
  - local `form` state.
  - `submit(event)` calls `signup()` or `login()` from Zustand.
- `apps/web/src/store/useSagaStore.js`
  - `signup({ name, email, password })`
  - `login({ email, password })`
  - `logout()`
  - `refreshWorkspace()`
- `apps/web/src/lib/api.js`
  - `api.signup(body)` -> `POST /auth/signup`
  - `api.login(body)` -> `POST /auth/login`

Backend files:

- `apps/api/app/api/auth.py`
  - `POST /api/auth/signup`
  - `POST /api/auth/login`
- `apps/api/app/features/auth/service.py`
  - `AuthService.signup(email, password, name)`
  - `AuthService.login(email, password)`
  - `AuthService._token_pair(user_id, email, name)`
- `apps/api/app/core/security.py`
  - `hash_password(password)`
  - `verify_password(password, hashed_password)`
  - `create_access_token(subject)`
  - `create_refresh_token(subject)`
  - `decode_token(token, expected_type="access")`
- `apps/api/app/repositories/user_repository.py`
  - `get_by_email(email)`
  - `get_by_id(user_id)`
  - `create(email, hashed_password, name)`
- `apps/api/app/features/auth/dependencies.py`
  - `get_current_user()`

Database tables:

- `users`

Auth code path:

```text
AuthPage.submit
-> useSagaStore.signup/login
-> api.signup/login
-> POST /api/auth/signup or POST /api/auth/login
-> AuthService
-> UserRepository
-> security helpers
-> TokenPair
-> Zustand persists access token and user
```

Review notes:

- Refresh tokens are generated but there is no refresh endpoint in the current
  API client/route set.
- Access token expiry is finite, but the frontend does not currently have a
  refresh/re-auth flow beyond logging out or failing requests.
- Local dev defaults use placeholder JWT secrets; production must replace them.

## 8. Workspace Refresh Flow

User flow:

```text
User enters any /app route
Workspace validates token exists
Workspace fetches current library, jobs, source catalog, and chat sessions
Sidebar and route content render from the Zustand store
```

Frontend files:

- `apps/web/src/components/Workspace.jsx`
  - `useEffect()` calls `refreshWorkspace()`.
- `apps/web/src/store/useSagaStore.js`
  - `refreshWorkspace()`
    - `api.documents(token)`
    - `api.jobs(token)`
    - `api.sourceTypes(token)`
    - `api.chatSessions(token)`
- `apps/web/src/components/Sidebar.jsx`
  - reads `jobs`, `sessions`, `activeSessionId`, `user`.
  - shows active job count.
  - opens chat sessions.
  - deletes chats.
  - signs out.

Backend endpoints used:

- `GET /api/documents`
- `GET /api/jobs`
- `GET /api/sources/types`
- `GET /api/chat/sessions`

Review notes:

- `refreshWorkspace()` uses `Promise.all`; a single failing endpoint fails the
  whole refresh.
- There is no `/api/auth/me` call. The stored user is trusted until requests
  fail.

## 9. Source Catalog Flow

User flow:

```text
User opens /app/sources
Frontend fetches source types
Active source cards can submit
Coming-soon source cards are visible but disabled
```

Frontend files:

- `apps/web/app/app/sources/page.jsx`
  - `SourcesPage()`
  - calls `refreshWorkspace()`.
  - renders URL form, upload buttons, source catalog, recent jobs.
- `apps/web/src/lib/sources.js`
  - `SOURCE_STYLE`
  - `styleForSource(id)`
  - `detectUrlSource(url)`
- `apps/web/src/components/TypeTag.jsx`
  - renders source type labels.

Backend files:

- `apps/api/app/api/sources.py`
  - `GET /api/sources/types`
- `apps/api/app/features/sources/catalog.py`
  - `SourceTypeInfo`
  - `SOURCE_CATALOG`

Catalog contract:

```text
id: source type id
label: display label
kind: "url" or "file"
active: whether ingestion is enabled
description: short description
accept: file accept string for upload sources
coming_soon: true for disabled types
```

Review note: frontend also hardcodes some source detection and styling in
`apps/web/src/lib/sources.js`. If backend catalog grows, the frontend may drift
unless the catalog becomes the single source of truth for labels, icons, and
supported kinds.

## 10. URL Ingestion Flow: YouTube And GitHub

User flow:

```text
User opens /app/sources
User pastes YouTube or GitHub repository URL
Frontend detects the type
Frontend creates an ingestion job
API persists queued job in Postgres
API enqueues Celery task in Redis
Worker processes source into document chunks
Jobs page polls status
Library page shows completed document
```

Frontend files:

- `apps/web/app/app/sources/page.jsx`
  - `detected = detectUrlSource(url)`
  - `submitUrl(event)`
  - calls `enqueueUrl(url, detected)`
- `apps/web/src/store/useSagaStore.js`
  - `enqueueUrl(url, sourceType)`
- `apps/web/src/lib/api.js`
  - `api.ingestUrl(token, body)` -> `POST /sources/url`

Backend route:

- `apps/api/app/api/sources.py`
  - `ingest_url(payload, user, db)`
  - validates optional `source_type`.
  - calls `DocumentService.create_url_job(...)`.
  - calls `dispatch_ingestion_job(...)`.

Backend service:

- `apps/api/app/services/document_service.py`
  - `create_url_job(user, url, source_type=None)`
  - `_detect_url_source_type(url)`
  - `process_job(job_id)`
  - `_source_for_job(job)`

Queue dispatch:

- `apps/api/app/services/job_dispatcher.py`
  - `dispatch_ingestion_job(db, user_id, job_id)`
  - loads the job scoped by user.
  - calls `enqueue_ingestion_job(job.id)`.
  - if enqueue fails, marks job failed with `Queue unavailable: ...`.
- `apps/api/app/queue/ingestion.py`
  - `enqueue_ingestion_job(job_id)`
  - calls Celery `process_ingestion_job.delay(job_id)`.

Worker:

- `apps/api/app/workers/celery_app.py`
  - creates `celery_app`.
  - uses `settings.redis_url`.
  - includes `app.workers.ingestion_worker`.
  - sets default queue from `settings.ingestion_queue_name`.
- `apps/api/app/workers/ingestion_worker.py`
  - Celery task `ingestion.process_job`.
  - `process_ingestion_job(job_id)`
  - `_process_ingestion_job(job_id)`
  - creates DB session and calls `DocumentService.process_job(...)`.

YouTube source adapter:

- `apps/api/app/features/sources/youtube/source.py`
  - `YouTubeSource.load(identifier)`
  - `extract_text(raw)`
  - `metadata(raw)`
- `apps/api/app/features/sources/youtube/transcript_loader.py`
  - loads transcript through LangChain/community YouTube loader boundary.

GitHub source adapter:

- `apps/api/app/features/sources/github/source.py`
  - `parse_github_repo_url(url)`
  - `should_ingest_path(path)`
  - `GitHubSource.load(identifier)`
  - `extract_text(raw)`
  - `metadata(raw)`

GitHub behavior:

- Only public `github.com/<owner>/<repo>` repository URLs.
- Calls GitHub REST API for repo metadata.
- Reads default branch.
- Reads recursive tree.
- Selects README, root `.md/.markdown/.txt/.rst`, and common docs folders.
- Skips `.github`.
- Caps files with `MAX_FILES = 30`.
- Caps content with `MAX_BYTES_PER_FILE = 120_000`.
- Stores metadata such as owner, repo, branch, file paths, source URL.

Database tables touched:

- `ingestion_jobs`
- `sources`
- `documents`
- `chunks`

Review notes:

- GitHub has no token support, so public API rate limits can bite.
- GitHub ingestion concatenates selected files into one document. This is
  simple, but citations only know a list of file paths, not the exact path per
  chunk.
- The API still has a legacy synchronous `POST /api/sources/youtube` endpoint
  using `DocumentService.ingest_youtube(...)`. The frontend does not use it.
  Review whether to remove it or keep it as a debugging/internal route.

## 11. File Ingestion Flow: PDF, TXT, MD

User flow:

```text
User opens /app/sources
User clicks PDF or Text/Markdown upload
Frontend sends multipart file
API writes upload to local disk
API creates queued ingestion job
API enqueues Celery task
Worker reads local file path
Worker extracts text, chunks, embeds, stores document
```

Frontend files:

- `apps/web/app/app/sources/page.jsx`
  - hidden file input with `accept=".pdf,.txt,.md,.markdown"`.
  - `submitFile(file)`.
- `apps/web/src/store/useSagaStore.js`
  - `enqueueFile(file)`.
- `apps/web/src/lib/api.js`
  - `api.ingestFile(token, file)`
  - creates `FormData` with `file`.
  - calls `POST /sources/file`.

Backend route:

- `apps/api/app/api/sources.py`
  - `ingest_file(file, source_type, user, db)`
  - reads entire upload with `await file.read()`.
  - calls `DocumentService.create_file_job(...)`.
  - calls `dispatch_ingestion_job(...)`.

Backend service:

- `apps/api/app/services/document_service.py`
  - `UPLOAD_DIR = ROOT_DIR / "apps" / "api" / "uploads"`
  - `create_file_job(user, filename, content)`
  - `_detect_file_source_type(filename)`
  - `_source_for_job(job)`
  - `process_job(job_id)`

PDF adapter:

- `apps/api/app/features/sources/pdf/source.py`
  - `PdfSource.load(identifier)`
  - uses `pypdf.PdfReader`.
  - prefixes extracted text with `[page N]`.
  - stores `filename` and `page_count` metadata.

Local file adapter:

- `apps/api/app/features/sources/local_file/source.py`
  - `LocalFileSource.load(identifier)`
  - reads text using UTF-8 with `errors="ignore"`.
  - supports `.txt`, `.md`, `.markdown`.
  - stores filename and extension metadata.

Review notes:

- Uploads are read fully into memory in the API.
- Uploads are written to local disk and the worker reads that local path.
  This works when API and worker share a filesystem. For production with
  separate containers/services, use shared object storage, a shared volume, or
  store upload bytes/text somewhere durable before enqueueing.
- Uploaded files are not cleaned up after successful or failed ingestion.
- There is no file size limit or malware scanning.
- PDF extraction quality depends on embedded text; scanned PDFs need OCR.

## 12. Ingestion Worker Internals

Primary function:

- `apps/api/app/services/document_service.py`
  - `DocumentService.process_job(job_id)`

Processing sequence:

```text
load job
if job missing or not queued/failed: return
mark job running, progress 10, step "Loading source"
choose adapter from job.source_type
create Source row
set Source status processing
update job progress 25, step "Extracting text"
adapter.load(identifier)
adapter.extract_text(raw)
adapter.metadata(raw)
reject empty text
update job progress 45, step "Chunking"
create Document row
split text into token chunks
reject zero chunks
update job progress 65, step "Embedding chunks"
call embedding provider for all chunk texts
bulk insert Chunk rows
update Document.chunk_count
set Source status done
mark job completed
commit
on any exception: rollback, mark Source failed if present, mark job failed
```

Chunking:

- `apps/api/app/features/chunking/chunker.py`
  - `TokenChunker(chunk_size=500, overlap=100)`
  - `split(text)`
  - uses `tiktoken` `cl100k_base` when available.
  - falls back to word-count-like tokens if tiktoken fails.
  - chunk metadata includes `token_start` and `token_end`.

Embedding:

- `apps/api/app/features/embeddings/base.py`
  - `EmbeddingProvider`
- `apps/api/app/features/embeddings/factory.py`
  - `get_embedding_provider()`
- `apps/api/app/features/embeddings/aicredits_provider.py`
  - `AICreditsEmbeddingProvider.embed(texts)`
  - calls `${AICREDITS_BASE_URL}/embeddings`.
  - validates returned vector length equals `settings.embedding_dimensions`.

Storage:

- `apps/api/app/repositories/chunk_repository.py`
  - `bulk_create(document_id, chunks)`
- `apps/api/app/repositories/document_repository.py`
  - `create_source(...)`
  - `set_source_status(...)`
  - `create_document(...)`
  - `update_chunk_count(document)`
- `apps/api/app/repositories/job_repository.py`
  - `mark_running(...)`
  - `update_progress(...)`
  - `mark_completed(...)`
  - `mark_failed(...)`

Review notes:

- All chunk embeddings are sent in one provider request. Large documents can
  exceed provider payload or rate limits. Add batching and retry/backoff.
- No Celery retry policy is used (`max_retries=0`).
- A worker crash can leave jobs stuck in `running`; there is no stale-running
  recovery command.
- Progress values are coarse and not based on actual chunk count.
- The source row is created only when the worker starts. Before that, the job
  exists without `source_id`.

## 13. Jobs Page Flow

User flow:

```text
User opens /app/jobs
Frontend polls jobs every 2.5 seconds
User can filter all/active/completed/failed
User can retry failed jobs
User can cancel queued jobs
User can clear completed jobs
```

Frontend files:

- `apps/web/app/app/jobs/page.jsx`
  - `JobsPage()`
  - `refreshJobs()`
  - tab state: all/active/completed/failed.
  - action wrapper for toast handling.
- `apps/web/src/store/useSagaStore.js`
  - `refreshJobs()`
  - `retryJob(id)`
  - `cancelJob(id)`
  - `clearCompleted()`
- `apps/web/src/lib/api.js`
  - `api.jobs(token)`
  - `api.retryJob(token, id)`
  - `api.cancelJob(token, id)`
  - `api.clearCompleted(token)`

Backend files:

- `apps/api/app/api/jobs.py`
  - `GET /api/jobs`
  - `GET /api/jobs/{job_id}`
  - `POST /api/jobs/{job_id}/retry`
  - `DELETE /api/jobs/{job_id}`
  - `DELETE /api/jobs/completed`
- `apps/api/app/repositories/job_repository.py`
  - `list_for_user(user_id)`
  - `get_for_user(job_id, user_id)`
  - `reset(job)`
  - `delete_queued(job)`
  - `clear_completed(user_id)`

Job statuses:

```text
queued
running
completed
failed
cancelled
```

Current transitions:

```text
queued -> running -> completed
queued -> running -> failed
failed -> queued through retry
cancelled -> queued through retry, although current cancel deletes queued jobs
```

Review notes:

- The model includes `cancelled`, and retry accepts cancelled jobs, but
  `DELETE /jobs/{job_id}` currently deletes queued jobs instead of marking them
  cancelled. This makes cancelled retry mostly theoretical.
- Polling every 2.5 seconds is simple but can become chatty. Consider SSE,
  WebSockets, or longer interval/backoff later.

## 14. Library Flow

User flow:

```text
User opens /app/library
Frontend fetches documents
User searches client-side
User toggles table/grid
User deletes a document
Deleting a document cascades chunks through DB relationships
```

Frontend files:

- `apps/web/app/app/library/page.jsx`
  - `LibraryPage()`
  - local `query`
  - local `view`
  - `remove(id)`
- `apps/web/src/store/useSagaStore.js`
  - `refreshDocuments()`
  - `deleteDocument(id)`
- `apps/web/src/lib/api.js`
  - `api.documents(token)`
  - `api.deleteDocument(token, id)`

Backend files:

- `apps/api/app/api/documents.py`
  - `GET /api/documents`
  - `DELETE /api/documents/{document_id}`
- `apps/api/app/services/document_service.py`
  - `list_documents(user_id)`
  - `delete_document(user_id, document_id)`
  - `serialize_document(document)`
- `apps/api/app/repositories/document_repository.py`
  - `list_for_user(user_id)`
  - `delete_for_user(document_id, user_id)`

Database tables:

- `documents`
- `sources`
- `chunks`

Review notes:

- Deleting a document does not delete the `Source` row because the FK direction
  is `documents.source_id -> sources.id`. The document deletion cascades chunks,
  but source cleanup should be reviewed.
- Search is client-side only across currently loaded documents.
- There is no document detail page or chunk preview endpoint.

## 15. Chat Flow

User flow:

```text
User opens /app/chat
Frontend loads chat sessions and documents
User asks a question
Frontend adds optimistic user message
Backend retrieves similar chunks
Backend builds prompt and calls LLM
Backend stores user and assistant messages
Backend returns answer plus citations
Frontend appends assistant message
Frontend refreshes sessions
User clicks citation badge
Frontend opens citation drawer with snippet/source metadata
```

Frontend files:

- `apps/web/app/app/chat/page.jsx`
  - `ChatPage()`
  - `send(text)`
  - `EmptyChat(...)`
  - `Message(...)`
  - `CitationDrawer(...)`
  - `citationLabel(citation, max)`
- `apps/web/src/store/useSagaStore.js`
  - `loadSessions()`
  - `selectSession(id)`
  - `newChat()`
  - `ask(message)`
  - `deleteChat(id)`
- `apps/web/src/lib/api.js`
  - `api.chatSessions(token)`
  - `api.chatMessages(token, id)`
  - `api.ask(token, body)`
  - `api.deleteChat(token, id)`

Backend route:

- `apps/api/app/api/chat.py`
  - `GET /api/chat/sessions`
  - `GET /api/chat/sessions/{session_id}/messages`
  - `DELETE /api/chat/sessions/{session_id}`
  - `POST /api/chat`

Backend service:

- `apps/api/app/features/chat/service.py`
  - `ChatService.ask(user, message, chat_session_id=None, limit=5)`
  - `list_sessions(user)`
  - `list_messages(user, chat_session_id)`
  - `delete_session(user, chat_session_id)`
  - `_citation_locator(metadata)`
- `apps/api/app/features/chat/graph.py`
  - `build_rag_messages(question, chunks)`
  - `run_rag_graph(question, chunks, llm_provider)`

Retrieval:

- `apps/api/app/features/retrieval/service.py`
  - `RetrievalService.retrieve(user, query, limit=5)`
- `apps/api/app/repositories/chunk_repository.py`
  - `similarity_search(user_id, query_embedding, limit)`
- `apps/api/app/features/retrieval/ranking.py`
  - `distance_to_score(distance)`

LLM:

- `apps/api/app/features/llm/base.py`
  - `LLMProvider`
- `apps/api/app/features/llm/factory.py`
  - `get_llm_provider()`
- `apps/api/app/features/llm/aicredits_provider.py`
  - `AICreditsLLMProvider.complete(messages, **kwargs)`
  - `stream(...)` exists but is not used by chat route.

Database tables:

- `chat_sessions`
- `messages`
- `chunks`
- `documents`

Citation response shape:

```text
chunk_id
document_id
document_title
source_type
snippet
locator
score
metadata
```

Review notes:

- Chat is request/response only; there is no streaming route.
- The prompt includes raw chunks, but does not include explicit numbered
  citation instructions beyond returned citations.
- Assistant citations are always all retrieved chunks, not only chunks actually
  used by the answer.
- Session title is the first 80 characters of the first message.
- Optimistic frontend user message gets a local ID. After ask completes, the
  frontend appends assistant response but does not replace the optimistic user
  message with the DB-stored message.

## 16. Direct Retrieval Flow

This is a backend utility flow, not currently a main frontend page.

Endpoint:

- `POST /api/retrieval`

Backend files:

- `apps/api/app/api/retrieval.py`
  - `retrieve(payload, user, db)`
- `apps/api/app/features/retrieval/schemas.py`
  - `RetrievalRequest`
  - `RetrievedChunk`
  - `RetrievalResponse`
- `apps/api/app/features/retrieval/service.py`
  - `RetrievalService.retrieve(...)`
- `apps/api/app/repositories/chunk_repository.py`
  - `similarity_search(...)`

Flow:

```text
query text
-> embedding provider
-> pgvector cosine distance query scoped by document.user_id
-> score conversion
-> chunk content and metadata response
```

Review notes:

- Exact vector search will slow down with many chunks.
- Retrieval has no document filters, recency weighting, reranker, or hybrid
  keyword/vector search.

## 17. Queue And Operator Flow

User/operator flow:

```text
pnpm run dev
or
pnpm run redis:dev
pnpm run worker:dev
pnpm run queue:inspect
pnpm run queue:ui
```

Package scripts:

- `apps/redis/package.json`
  - `dev`: `python3 ../api/scripts/redis_dev.py`
- `apps/worker/package.json`
  - `dev`: setup, wait for Redis, enqueue queued jobs, run Celery worker.
  - `start`: same idea with higher default concurrency.
  - `queue:ui`: starts Flower.
- `apps/api/package.json`
  - `queue:inspect`
  - `queue:enqueue-pending`

Scripts:

- `apps/api/scripts/redis_dev.py`
  - starts/reuses local Redis.
- `apps/api/scripts/wait_for_redis.py`
  - waits until Redis is reachable.
- `apps/api/scripts/enqueue_queued_jobs.py`
  - loads DB jobs where `status=queued`.
  - calls `enqueue_ingestion_job(job_id)` for each.
- `apps/api/scripts/queue_inspect.py`
  - prints queue list length and Celery/Kombu metadata keys.
- `apps/api/scripts/run_celery_worker.py`
  - starts Celery worker with `-Q <queue>`.
- `apps/api/scripts/run_flower.py`
  - starts Flower on `FLOWER_PORT`.
  - defaults `FLOWER_UNAUTHENTICATED_API=true` locally.

Review notes:

- Flower unauthenticated API is only acceptable for local dev. Production must
  use auth or private networking.
- Celery result metadata in Redis can grow unless expiration/result settings
  are managed.
- The worker imports API app code directly. That keeps the monorepo simple, but
  means API and worker deploys must use the same code revision.

## 18. Database Schema And Migrations

Models:

- `apps/api/app/models/user.py`
  - `User`
- `apps/api/app/models/source.py`
  - `SourceType`
  - `SourceStatus`
  - `Source`
- `apps/api/app/models/document.py`
  - `Document`
- `apps/api/app/models/chunk.py`
  - `Chunk`
- `apps/api/app/models/ingestion_job.py`
  - `IngestionJobStatus`
  - `IngestionJob`
- `apps/api/app/models/chat_session.py`
  - `ChatSession`
- `apps/api/app/models/message.py`
  - `MessageRole`
  - `Message`

Migrations:

- `apps/api/alembic/versions/0001_initial_schema.py`
  - creates vector extension.
  - creates users, sources, documents, chunks, chat sessions, messages.
  - creates `chunks.embedding` as `Vector(4096)`.
- `apps/api/alembic/versions/0002_jobs_and_document_metadata.py`
  - adds `users.name`.
  - adds `documents.chunk_count`.
  - adds `documents.metadata`.
  - adds `chat_sessions.updated_at`.
  - creates `ingestion_jobs`.
- `apps/api/alembic/versions/0003_embedding_dimension_4096.py`
  - migrates embedding dimension to 4096.
  - drops old vector index.
  - asserts existing embeddings match target dimensions.

Important relationships:

```text
users 1 -> many sources
users 1 -> many documents
users 1 -> many chat_sessions
users 1 -> many ingestion_jobs
sources 1 -> 0/1 document
documents 1 -> many chunks
chat_sessions 1 -> many messages
ingestion_jobs optionally -> source
ingestion_jobs optionally -> document
```

Review notes:

- There is no unique constraint preventing duplicate ingestion of the same
  source for the same user.
- Source deletion/cascade semantics should be reviewed alongside document
  deletion.
- `ingestion_jobs.updated_at` uses `onupdate` in the ORM model, but the
  migration does not add a DB trigger. ORM updates should maintain it; direct
  SQL updates will not.

## 19. API Contract Summary

All successful APIs generally return either:

```json
{ "data": ... }
```

or for message-style deletes:

```json
{ "message": "..." }
```

Frontend `request()` unwraps `payload.data ?? payload`.

Public:

- `GET /api/health`

Auth:

- `POST /api/auth/signup`
- `POST /api/auth/login`

Protected source/job/document/chat utilities:

- `GET /api/providers`
- `GET /api/sources/types`
- `POST /api/sources/url`
- `POST /api/sources/file`
- `POST /api/sources/youtube` legacy synchronous YouTube ingestion.
- `GET /api/jobs`
- `GET /api/jobs/{job_id}`
- `POST /api/jobs/{job_id}/retry`
- `DELETE /api/jobs/{job_id}`
- `DELETE /api/jobs/completed`
- `GET /api/documents`
- `DELETE /api/documents/{document_id}`
- `POST /api/retrieval`
- `GET /api/chat/sessions`
- `GET /api/chat/sessions/{session_id}/messages`
- `DELETE /api/chat/sessions/{session_id}`
- `POST /api/chat`

Review notes:

- API has no OpenAPI auth helper docs beyond FastAPI generated schema.
- There is no refresh endpoint despite refresh token generation.
- There are no pagination params for documents, jobs, or chat sessions.

## 20. Frontend Route Summary

Routes:

- `/`
  - `apps/web/app/page.js`
  - redirects to `/app/library`.
- `/auth`
  - `apps/web/app/auth/page.jsx`
  - signup/login.
- `/app/library`
  - `apps/web/app/app/library/page.jsx`
  - document list, search, delete.
- `/app/sources`
  - `apps/web/app/app/sources/page.jsx`
  - URL and file source ingestion.
- `/app/jobs`
  - `apps/web/app/app/jobs/page.jsx`
  - ingestion job status and actions.
- `/app/chat`
  - `apps/web/app/app/chat/page.jsx`
  - conversations, ask, citations drawer.

Shared UI:

- `apps/web/src/components/Workspace.jsx`
- `apps/web/src/components/Sidebar.jsx`
- `apps/web/src/components/Topbar.jsx`
- `apps/web/src/components/TypeTag.jsx`
- `apps/web/app/globals.css`
- `apps/web/src/lib/format.js`
- `apps/web/src/lib/sources.js`

Review notes:

- Frontend is plain JavaScript, not TypeScript.
- API responses are not runtime-validated on the frontend.
- Store functions are broad and all live in one Zustand store; this is simple,
  but may become hard to reason about as features grow.

## 21. Provider Boundaries

Embedding provider:

- `apps/api/app/features/embeddings/base.py`
- `apps/api/app/features/embeddings/factory.py`
- `apps/api/app/features/embeddings/aicredits_provider.py`

LLM provider:

- `apps/api/app/features/llm/base.py`
- `apps/api/app/features/llm/factory.py`
- `apps/api/app/features/llm/aicredits_provider.py`

Storage provider:

- `apps/api/app/features/storage/base.py`
- `apps/api/app/features/storage/factory.py`
- `apps/api/app/features/storage/mega_provider.py`

Review notes:

- Storage provider files exist, but ingestion currently stores parsed document
  state in Postgres and upload files on local disk. `mega_path` is present on
  documents, but current ingestion passes `mega_path=None`.
- If MEGA storage is intended for source files, wire it into upload ingestion
  or remove dead storage wiring until needed.

## 22. Testing

Test files:

- `apps/api/tests/unit/test_chat_graph.py`
- `apps/api/tests/unit/test_chunker.py`
- `apps/api/tests/unit/test_provider_factories.py`
- `apps/api/tests/unit/test_security.py`
- `apps/api/tests/unit/test_sources.py`
- `apps/api/tests/unit/test_youtube_source.py`

Commands:

```bash
pnpm run test --force
pnpm --filter @kb/api test
pnpm run build --force
pnpm --filter @kb/web build
```

Review notes:

- Current tests are mostly unit tests.
- Missing or thin areas:
  - API integration tests with auth and DB.
  - Celery worker integration tests.
  - File upload tests through `POST /sources/file`.
  - Job retry/cancel/clear behavior tests.
  - Retrieval tests against pgvector.
  - Frontend component or Playwright smoke tests.

## 23. Known Bottlenecks And Review Targets

High priority:

- Exact vector search on 4096-dimension embeddings will not scale well.
- Embedding all chunks in one request risks provider payload/rate failures.
- Local upload disk path requires API and worker shared filesystem.
- No stale-running job recovery after worker crash.
- Refresh tokens exist but no refresh flow exists.
- Frontend stores access token in local persisted state.

Medium priority:

- No pagination for documents, jobs, sessions, or messages.
- Jobs page polls every 2.5 seconds.
- GitHub ingestion lacks auth/token support and exact per-chunk file path
  provenance.
- Citations are retrieved chunks, not necessarily answer-used citations.
- Source cleanup on document delete should be clarified.
- Duplicate source ingestion is allowed.

Low priority / cleanup:

- Legacy synchronous `/api/sources/youtube` route may be removed.
- Storage/MEGA provider appears mostly unused in current ingestion flow.
- Frontend source labels/styles can drift from backend catalog.
- Frontend is not TypeScript and does not validate API response shape.

## 24. Suggested Review Questions

Ask the reviewing LLM/engineer:

1. Which current implementation choices will fail first at 10k, 100k, and 1M
   chunks?
2. What is the safest production upload architecture if API and worker are
   separate services?
3. Should the product keep 4096-dimension embeddings, or switch to a smaller
   model to regain pgvector ANN indexing?
4. Should jobs be append-only state records instead of deleting queued jobs on
   cancel?
5. What is the minimal auth hardening path: refresh endpoint, httpOnly cookies,
   CSRF, or shorter access tokens?
6. How should citations be improved so each chunk knows exact PDF page,
   GitHub file path, YouTube timestamp, or text-file line range?
7. Should chat become streaming now, or remain request/response until retrieval
   quality is improved?
8. What should be removed as unused/dead code before more features are added?

## 25. All Important Files By Area

Root:

- `package.json`: root pnpm scripts.
- `pnpm-workspace.yaml`: workspace packages.
- `turbo.json`: task definitions.
- `requirements.txt`: Python dependencies.
- `pyproject.toml`: Python tooling.
- `.env.example`: environment template.
- `README.md`: quick start.
- `setup.md`: setup notes.
- `arch.md`: architecture overview.
- `CODE_GUIDE.md`: this handover.

API app:

- `apps/api/app/__init__.py`: API app package marker.
- `apps/api/package.json`: API package scripts.
- `apps/api/app/main.py`: FastAPI app factory.
- `apps/api/app/config/settings.py`: settings/env.
- `apps/api/app/db/base.py`: SQLAlchemy base.
- `apps/api/app/db/session.py`: async engine/session.
- `apps/api/app/db/deps.py`: DB dependency.
- `apps/api/app/core/exceptions.py`: app exception types.
- `apps/api/app/core/exception_handlers.py`: JSON error handling.
- `apps/api/app/core/logging.py`: request logging.
- `apps/api/app/core/security.py`: password/JWT helpers.
- `apps/api/app/schemas/common.py`: shared API response schemas.

API routes:

- `apps/api/app/api/__init__.py`: API route package marker.
- `apps/api/app/api/router.py`: router composition.
- `apps/api/app/api/health.py`: health endpoint.
- `apps/api/app/api/auth.py`: signup/login.
- `apps/api/app/api/sources.py`: source catalog and ingestion creation.
- `apps/api/app/api/jobs.py`: job list/actions.
- `apps/api/app/api/documents.py`: library list/delete.
- `apps/api/app/api/retrieval.py`: direct retrieval.
- `apps/api/app/api/chat.py`: chat sessions/messages/ask.
- `apps/api/app/api/providers.py`: provider config endpoint.

API features:

- `apps/api/app/features/auth/dependencies.py`: bearer-token current user.
- `apps/api/app/features/auth/schemas.py`: auth schemas.
- `apps/api/app/features/auth/service.py`: auth service.
- `apps/api/app/features/ingestion/schemas.py`: source/job/document schemas.
- `apps/api/app/features/sources/base/source.py`: source adapter interface.
- `apps/api/app/features/sources/base/types.py`: raw source metadata types.
- `apps/api/app/features/sources/catalog.py`: active/coming-soon source catalog.
- `apps/api/app/features/sources/youtube/source.py`: YouTube adapter.
- `apps/api/app/features/sources/youtube/transcript_loader.py`: transcript loading.
- `apps/api/app/features/sources/github/source.py`: GitHub adapter.
- `apps/api/app/features/sources/pdf/source.py`: PDF adapter.
- `apps/api/app/features/sources/local_file/source.py`: text/markdown adapter.
- `apps/api/app/features/chunking/chunker.py`: token chunker.
- `apps/api/app/features/embeddings/base.py`: embedding interface.
- `apps/api/app/features/embeddings/factory.py`: embedding factory.
- `apps/api/app/features/embeddings/aicredits_provider.py`: embedding provider.
- `apps/api/app/features/retrieval/schemas.py`: retrieval schemas.
- `apps/api/app/features/retrieval/ranking.py`: score conversion.
- `apps/api/app/features/retrieval/service.py`: retrieval service.
- `apps/api/app/features/chat/schemas.py`: chat schemas.
- `apps/api/app/features/chat/graph.py`: prompt/LLM boundary.
- `apps/api/app/features/chat/service.py`: chat service.
- `apps/api/app/features/llm/base.py`: LLM interface.
- `apps/api/app/features/llm/factory.py`: LLM factory.
- `apps/api/app/features/llm/aicredits_provider.py`: LLM provider.
- `apps/api/app/features/storage/base.py`: storage interface.
- `apps/api/app/features/storage/factory.py`: storage factory.
- `apps/api/app/features/storage/mega_provider.py`: MEGA provider.

API models:

- `apps/api/app/models/user.py`
- `apps/api/app/models/source.py`
- `apps/api/app/models/document.py`
- `apps/api/app/models/chunk.py`
- `apps/api/app/models/ingestion_job.py`
- `apps/api/app/models/chat_session.py`
- `apps/api/app/models/message.py`
- `apps/api/app/models/__init__.py`

API repositories:

- `apps/api/app/repositories/user_repository.py`
- `apps/api/app/repositories/document_repository.py`
- `apps/api/app/repositories/chunk_repository.py`
- `apps/api/app/repositories/job_repository.py`
- `apps/api/app/repositories/chat_repository.py`

API services and queue:

- `apps/api/app/services/document_service.py`: ingestion/document orchestration.
- `apps/api/app/services/job_dispatcher.py`: DB job to Celery enqueue.
- `apps/api/app/queue/__init__.py`: queue package marker.
- `apps/api/app/queue/ingestion.py`: enqueue Celery ingestion task.
- `apps/api/app/workers/celery_app.py`: Celery app config.
- `apps/api/app/workers/ingestion_worker.py`: Celery ingestion task.

API scripts:

- `apps/api/scripts/setup_env.py`: shared `.venv` setup with lock.
- `apps/api/scripts/db_init.py`: local DB create/init.
- `apps/api/scripts/redis_dev.py`: local Redis helper.
- `apps/api/scripts/wait_for_redis.py`: wait for Redis readiness.
- `apps/api/scripts/enqueue_queued_jobs.py`: re-dispatch queued DB jobs.
- `apps/api/scripts/queue_inspect.py`: inspect Redis/Celery keys.
- `apps/api/scripts/run_celery_worker.py`: Celery worker wrapper.
- `apps/api/scripts/run_flower.py`: Flower wrapper.

Migrations:

- `apps/api/alembic.ini`
- `apps/api/alembic/env.py`
- `apps/api/alembic/script.py.mako`
- `apps/api/alembic/versions/0001_initial_schema.py`
- `apps/api/alembic/versions/0002_jobs_and_document_metadata.py`
- `apps/api/alembic/versions/0003_embedding_dimension_4096.py`

Web package:

- `apps/web/package.json`: Next scripts.
- `apps/web/next.config.js`: Next config.
- `apps/web/jsconfig.json`: path aliases.
- `apps/web/app/layout.js`: root layout.
- `apps/web/app/page.js`: root redirect.
- `apps/web/app/globals.css`: entire app styling/layout.
- `apps/web/app/auth/page.jsx`: auth page.
- `apps/web/app/app/layout.jsx`: protected app layout.
- `apps/web/app/app/library/page.jsx`: library page.
- `apps/web/app/app/sources/page.jsx`: sources page.
- `apps/web/app/app/jobs/page.jsx`: jobs page.
- `apps/web/app/app/chat/page.jsx`: chat page.
- `apps/web/src/store/useSagaStore.js`: Zustand state/actions.
- `apps/web/src/lib/api.js`: frontend API client.
- `apps/web/src/lib/sources.js`: source styling/detection.
- `apps/web/src/lib/format.js`: formatting helpers.
- `apps/web/src/components/Workspace.jsx`: auth gate/shell.
- `apps/web/src/components/Sidebar.jsx`: app nav and chat list.
- `apps/web/src/components/Topbar.jsx`: route header.
- `apps/web/src/components/TypeTag.jsx`: source type pill.

Worker and Redis packages:

- `apps/worker/package.json`: Celery worker and Flower commands.
- `apps/redis/package.json`: local Redis command.

Tests:

- `apps/api/tests/unit/test_chat_graph.py`
- `apps/api/tests/unit/test_chunker.py`
- `apps/api/tests/unit/test_provider_factories.py`
- `apps/api/tests/unit/test_security.py`
- `apps/api/tests/unit/test_sources.py`
- `apps/api/tests/unit/test_youtube_source.py`

## 26. Fast Reading Order For Review

Recommended order:

1. `README.md`
2. `arch.md`
3. `package.json`
4. `apps/api/app/config/settings.py`
5. `apps/api/app/main.py`
6. `apps/api/app/api/router.py`
7. `apps/api/app/api/auth.py`
8. `apps/api/app/api/sources.py`
9. `apps/api/app/services/document_service.py`
10. `apps/api/app/workers/celery_app.py`
11. `apps/api/app/workers/ingestion_worker.py`
12. `apps/api/app/features/sources/*/source.py`
13. `apps/api/app/features/retrieval/service.py`
14. `apps/api/app/features/chat/service.py`
15. `apps/api/app/models/*.py`
16. `apps/api/alembic/versions/*.py`
17. `apps/web/src/lib/api.js`
18. `apps/web/src/store/useSagaStore.js`
19. `apps/web/app/app/sources/page.jsx`
20. `apps/web/app/app/jobs/page.jsx`
21. `apps/web/app/app/library/page.jsx`
22. `apps/web/app/app/chat/page.jsx`

## 27. Final Reviewer Output Wanted

The ideal review should return:

- Bugs or correctness risks first, with file/function references.
- Security issues second.
- Scalability bottlenecks third.
- Deployment/hosting issues fourth.
- Frontend/backend contract mismatches fifth.
- Suggested implementation plan ordered by impact and effort.
- Tests that should be added for each proposed fix.

Do not only suggest broad architecture rewrites. Prefer concrete improvements
that fit the current monorepo and root pnpm command workflow.

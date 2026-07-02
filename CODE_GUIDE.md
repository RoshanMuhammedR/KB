# Saga Handover And Production Review Guide

## 1. Purpose Of This Guide

This guide is a handover document for reviewing Saga, a Turbo + pnpm monorepo
for a RAG-based personal knowledge base. It is designed for another engineer or
LLM reviewer to inspect the real codebase and produce concrete production
readiness feedback.

Saga currently includes:

- FastAPI backend.
- Next.js frontend.
- Zustand frontend state.
- Celery worker.
- Redis queue.
- Postgres with pgvector.
- PDF, text/Markdown, YouTube, and GitHub ingestion.
- RAG chat with citations.

Treat this guide as a map, not guaranteed truth. The reviewer must verify every
important claim against the actual files. If this guide and the code disagree,
report the mismatch as a review finding.

## 2. Strong Review Prompt

Use this prompt for the reviewer:

```text
You are reviewing Saga, a Turbo + pnpm monorepo for a RAG personal knowledge
base. Your job is to perform a production-readiness review across backend,
frontend, worker, database, security, deployment, RAG quality, and testing.

Use CODE_GUIDE.md as a navigation map only. Verify every important claim in the
actual repository. If the guide is stale or conflicts with the code, report the
mismatch with the correct file/function evidence.

Do not return vague advice. For every issue, include:

- Severity: blocker, high, medium, or low.
- Area: backend, frontend, worker, database, security, deployment, RAG, or testing.
- File(s).
- Function(s), class(es), route(s), or model(s).
- Evidence from code.
- What can break.
- How to reproduce or verify.
- Recommended fix.
- Tests to add.
- Implementation priority.

Prioritize concrete risks over style. Focus first on correctness, data safety,
security, scalability, deployment assumptions, queue reliability, RAG grounding,
and frontend/backend contract mismatches. Prefer improvements that fit the
current monorepo and root pnpm workflow. Avoid broad rewrites unless the current
design creates a clear production risk.
```

## 3. Product Summary

Saga lets a user build a personal knowledge base from sources, then ask
questions across the ingested content.

Primary user flow:

```text
Sign up or login
-> Add a source
-> Backend creates an ingestion job
-> Worker extracts text, chunks it, embeds it, and stores it
-> User sees processed documents in Library
-> User asks questions in Chat
-> Backend retrieves relevant chunks and calls LLM
-> Frontend shows answer with citation badges/drawer
```

Active source types:

- YouTube URL: transcript ingestion.
- GitHub public repository URL: README/docs/text file ingestion.
- PDF upload: server-side text extraction.
- Local text upload: `.txt`, `.md`, `.markdown`.

Visible but disabled source types:

- Website.
- Notion.
- Google Docs.
- Audio.
- Other document formats.

The public API prefix is `/api`. There is no `/api/v1`.

## 4. Critical Production Risks

The reviewer should start here before reading individual flows.

### 4.1 Vector Search Scalability

Current defaults use:

```text
EMBEDDING_MODEL=openai/text-embedding-3-small
EMBEDDING_DIMENSIONS=1536
```

Key files:

- `apps/api/app/config/settings.py`
- `apps/api/app/models/chunk.py`
- `apps/api/app/repositories/chunk_repository.py`
- `apps/api/alembic/versions/0001_initial_schema.py`
- `apps/api/alembic/versions/0003_embedding_dimension_4096.py`

Risk:

- The current 1536-dimension setup can use a pgvector `ivfflat` cosine index.
- Development migrations are reset-oriented; changing embedding dimensions still
  requires DB reset/re-ingestion or a dedicated migration plan.
- Retrieval latency and query plans should still be measured at larger chunk
  counts.

Reviewer must verify:

- Query plan for retrieval at realistic chunk counts.
- Whether `ix_chunks_embedding` is used after `ANALYZE`.
- Whether a future hybrid/rerank/vector-DB path is needed.

### 4.2 Upload Storage Assumption

Key files:

- `apps/api/app/services/document_service.py`
- `apps/api/app/api/sources.py`
- `apps/api/app/features/sources/pdf/source.py`
- `apps/api/app/features/sources/local_file/source.py`

Risk:

- Uploads are capped at 25 MB and staged in Filebase through S3-compatible
  object storage.
- Jobs store durable object keys in metadata; the worker materializes temporary
  local files only while processing.
- Successful file ingestion deletes the staged object.

Reviewer must verify:

- Filebase bucket credentials and endpoint configuration.
- Missing-object failure behavior.
- Cleanup after successful ingestion, failed ingestion, retry, and deletion.

### 4.3 Worker Reliability And Idempotency

Key files:

- `apps/api/app/workers/celery_app.py`
- `apps/api/app/workers/ingestion_worker.py`
- `apps/api/app/services/document_service.py`
- `apps/api/app/services/job_dispatcher.py`
- `apps/api/app/repositories/job_repository.py`
- `apps/api/scripts/enqueue_queued_jobs.py`

Risk:

- Celery automatic retry/backoff is intentionally deferred.
- Stale `running` jobs older than `INGESTION_STALE_AFTER_MINUTES` are marked
  failed for manual retry.
- Manual retry cleans partial source/document/chunk rows before re-queueing.

Reviewer must verify:

- What happens if the worker dies after source creation but before chunk insert.
- What happens if embedding provider fails midway.
- Whether repeated retry creates duplicate documents or orphaned rows.
- Whether automatic retry/backoff should be added after more production data.

### 4.4 Auth And Session Gaps

Key files:

- `apps/web/src/store/useSagaStore.js`
- `apps/web/src/lib/api.js`
- `apps/api/app/features/auth/service.py`
- `apps/api/app/core/security.py`
- `apps/api/app/features/auth/dependencies.py`

Risk:

- Frontend stores the access token only in memory.
- Refresh tokens live in an httpOnly cookie with `/auth/refresh`, `/auth/me`,
  and `/auth/logout` support.
- Production JWT secrets must not use defaults.

Reviewer must verify:

- Cookie security flags and CSRF expectations for the deployment domain.
- Token expiry and one-time frontend 401 refresh behavior.

### 4.5 Citation Correctness And RAG Grounding

Key files:

- `apps/api/app/features/chat/service.py`
- `apps/api/app/features/chat/graph.py`
- `apps/api/app/features/retrieval/service.py`
- `apps/api/app/features/sources/github/source.py`
- `apps/api/app/features/sources/pdf/source.py`
- `apps/api/app/features/sources/youtube/source.py`
- `apps/web/app/app/chat/page.jsx`

Risk:

- Citations are returned only for retrieved chunks referenced by explicit answer
  markers such as `[1]`.
- PDF and GitHub chunk locator metadata is best-effort and should be verified
  against real files.
- YouTube citations do not currently expose timestamp-level citation support.
- RAG prompt quality is minimal.

Reviewer must verify:

- Whether answers can cite unrelated retrieved chunks.
- Whether source-specific metadata survives chunking.
- Whether the prompt strongly prevents unsupported answers.

### 4.6 Data Lifecycle

Key files:

- `apps/api/app/models/*.py`
- `apps/api/app/repositories/document_repository.py`
- `apps/api/app/repositories/job_repository.py`
- `apps/api/app/repositories/chat_repository.py`
- `apps/api/app/services/document_service.py`

Risk:

- Document deletion may leave source rows depending on relationship direction.
- Uploaded files are not clearly cleaned up after ingestion or deletion.
- Chat citations store chunk/document IDs and snippets; after document deletion,
  old chat citations may reference deleted data.
- Jobs may be deleted/cleared even if audit history is desired.

Reviewer must verify:

- Exact cascade behavior in DB.
- Whether soft delete is needed.
- Whether audit/history requirements exist.
- Whether deleting a document should also update or invalidate related chat
  citations.

## 5. Reviewer Must Verify, Not Assume

This document may become stale. The reviewer must inspect the real repository.

Required verification rules:

- If a file/function mentioned here does not exist, report it.
- If a route behaves differently than this guide says, report it.
- If a model relationship or cascade differs from this guide, report it.
- If frontend and backend contracts differ, report the exact mismatch.
- If a production risk is already solved in code, cite the solving code and
  mark the guide as stale.

## 6. Runtime Architecture

Repo layout:

```text
apps/api      FastAPI API, models, services, repositories, source adapters, Celery task definitions
apps/web      Next.js app-router frontend, Zustand store, API client, Saga UI
apps/worker   Celery worker package wrapper that reuses apps/api code
apps/redis    Local Redis helper package
```

Runtime services:

```text
Browser
  -> Next.js web app
  -> FastAPI API
  -> Postgres stores durable state
  -> Redis dispatches ingestion work
  -> Celery worker processes ingestion jobs
  -> Postgres stores sources, documents, chunks, chats, jobs
```

Operational rule:

```text
Postgres is source of truth.
Redis is queue/broker, not durable product state.
Flower is an operator dashboard, not product state.
```

Production should run separate services:

- Web: Next.js.
- API: FastAPI/Uvicorn.
- Worker: Celery.
- Redis: queue broker/result backend.
- Postgres: app DB and pgvector.
- Flower: optional internal dashboard only.

Key app entry points:

- `apps/api/app/main.py`
  - `create_app()`
  - adds CORS.
  - registers logging middleware.
  - registers exception handlers.
  - includes `api_router` under `settings.api_prefix`.
- `apps/api/app/api/router.py`
  - includes health, auth, providers, sources, jobs, documents, retrieval, chat.
- `apps/web/app/layout.js`
  - root Next layout.
- `apps/web/app/page.js`
  - redirects `/` to `/app/library`.
- `apps/web/app/app/layout.jsx`
  - wraps protected app routes in `Workspace`.

## 7. Local Setup And Reviewer Commands

Root workspace files:

- `package.json`
- `pnpm-workspace.yaml`
- `turbo.json`
- `requirements.txt`
- `pyproject.toml`
- `.env.example`

Commands:

```bash
pnpm install
pnpm run db:init
pnpm run db:migrate
pnpm run dev
pnpm run test --force
pnpm run build --force
pnpm run queue:inspect
pnpm run queue:ui
pnpm run queue:enqueue-pending
pnpm run db:current
pnpm run db:sql
```

Package-level commands:

```bash
pnpm --filter @kb/api dev
pnpm --filter @kb/api test
pnpm --filter @kb/web build
pnpm --filter @kb/worker dev
pnpm --filter @kb/redis dev
```

Manual scenarios the reviewer should run:

- Signup and login.
- Upload a small PDF.
- Upload a large PDF, for example 10MB and 100MB if feasible.
- Upload `.txt`, `.md`, and unsupported file types.
- Ingest a public GitHub repository.
- Ingest a YouTube URL.
- Kill the worker during ingestion and restart it.
- Retry a failed job.
- Cancel a queued job.
- Clear completed jobs.
- Delete a document and inspect related `sources`, `chunks`, jobs, upload files,
  and chat citations.
- Ask a chat question and verify citations against source text.
- Simulate expired access token.
- Simulate embedding provider failure.
- Simulate LLM provider failure.
- Stop Redis and attempt ingestion.
- Start Flower and verify it is not publicly exposed in production.

## 8. Environment And Configuration

Settings file:

- `apps/api/app/config/settings.py`
  - `ROOT_DIR`
  - `ENV_FILE`
  - `Settings`
  - `get_settings()`
  - `settings`

Settings read from repo-root `.env`.

Important environment variables:

- `API_PREFIX=/api`
- `DATABASE_URL`
- `REDIS_URL`
- `INGESTION_QUEUE_NAME`
- `CORS_ORIGINS`
- `JWT_SECRET_KEY`
- `JWT_ALGORITHM`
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
- `STORAGE_PROVIDER`
- `MEGA_EMAIL`
- `MEGA_PASSWORD`
- `MEGA_ROOT_FOLDER`

Reviewer checks:

- Defaults are safe for local dev only.
- Production secrets are not committed.
- CORS origins match deployed web origins.
- API and worker use the same env values.
- Embedding dimension matches DB vector dimension.
- Redis URL points to the intended broker/result backend.
- Flower unauthenticated API is not exposed publicly.

## 9. Data Model And Lifecycle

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

Repositories:

- `apps/api/app/repositories/user_repository.py`
- `apps/api/app/repositories/document_repository.py`
- `apps/api/app/repositories/chunk_repository.py`
- `apps/api/app/repositories/job_repository.py`
- `apps/api/app/repositories/chat_repository.py`

Migrations:

- `apps/api/alembic/versions/0001_initial_schema.py`
- `apps/api/alembic/versions/0002_jobs_and_document_metadata.py`
- `apps/api/alembic/versions/0003_embedding_dimension_4096.py`

Core relationships to verify:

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

Ingestion creates:

```text
IngestionJob
-> Source
-> Document
-> Chunks
```

Important functions:

- `DocumentService.create_url_job(...)`
- `DocumentService.create_file_job(...)`
- `DocumentService.process_job(...)`
- `DocumentRepository.create_source(...)`
- `DocumentRepository.create_document(...)`
- `ChunkRepository.bulk_create(...)`
- `JobRepository.create(...)`
- `JobRepository.mark_running(...)`
- `JobRepository.mark_completed(...)`
- `JobRepository.mark_failed(...)`

Deletion flow:

- Frontend calls `deleteDocument(id)` in `apps/web/src/store/useSagaStore.js`.
- API route is `DELETE /api/documents/{document_id}` in
  `apps/api/app/api/documents.py`.
- Backend calls `DocumentService.delete_document(...)`.
- Repository calls `DocumentRepository.delete_for_user(...)`.

Reviewer must verify:

- What rows are deleted when a document is deleted.
- Whether `chunks` are deleted through cascade.
- Whether `sources` become orphaned.
- Whether `ingestion_jobs.document_id` or `source_id` becomes null.
- Whether uploaded source files are cleaned up.
- Whether old chat citations still show deleted document snippets.
- Whether jobs should be retained for audit instead of cleared.
- Whether soft delete is needed for documents, sources, jobs, or chats.
- Whether duplicate source ingestion should be blocked or deduplicated.

## 10. Auth And Session Flow

Frontend files:

- `apps/web/app/auth/page.jsx`
  - `AuthPage()`
  - `submit(event)`
- `apps/web/src/store/useSagaStore.js`
  - `signup({ name, email, password })`
  - `login({ email, password })`
  - `logout()`
  - `refreshWorkspace()`
- `apps/web/src/lib/api.js`
  - `api.signup(body)`
  - `api.login(body)`
  - `request(path, options)`
- `apps/web/src/components/Workspace.jsx`
  - redirects to `/auth` if no token.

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
- `apps/api/app/features/auth/dependencies.py`
  - `get_current_user()`
- `apps/api/app/repositories/user_repository.py`
  - `get_by_email(email)`
  - `get_by_id(user_id)`
  - `create(email, hashed_password, name)`

Flow:

```text
AuthPage.submit
-> useSagaStore.signup/login
-> api.signup/login
-> POST /api/auth/signup or POST /api/auth/login
-> AuthService
-> UserRepository
-> security helpers
-> TokenPair
-> backend sets httpOnly refresh cookie
-> Zustand keeps access token in memory and persists user only
-> router.push("/app/library")
```

Reviewer must verify:

- Refresh-cookie flags, SameSite behavior, and CSRF expectations.
- `/auth/refresh`, `/auth/me`, and session rehydration behavior.
- Token expiry behavior in frontend.
- Password hashing parameters and bcrypt/passlib warnings.
- JWT secret handling in all environments.
- Whether all protected routes use `get_current_user`.
- Whether repositories scope queries by `user_id`.

## 11. Source Ingestion Flows

### 11.1 Source Catalog

Frontend:

- `apps/web/app/app/sources/page.jsx`
- `apps/web/src/lib/sources.js`
- `apps/web/src/components/TypeTag.jsx`

Backend:

- `apps/api/app/api/sources.py`
  - `GET /api/sources/types`
- `apps/api/app/features/sources/catalog.py`
  - `SourceTypeInfo`
  - `SOURCE_CATALOG`

Reviewer must verify:

- Frontend active/disabled source handling matches backend catalog.
- Backend validates source types independently of UI.
- Frontend hardcoded styles/detection do not drift from backend catalog.

### 11.2 URL Ingestion: YouTube And GitHub

Frontend files:

- `apps/web/app/app/sources/page.jsx`
  - `detectUrlSource(url)`
  - `submitUrl(event)`
- `apps/web/src/store/useSagaStore.js`
  - `enqueueUrl(url, sourceType)`
- `apps/web/src/lib/api.js`
  - `api.ingestUrl(token, body)`

Backend files:

- `apps/api/app/api/sources.py`
  - `ingest_url(payload, user, db)`
- `apps/api/app/services/document_service.py`
  - `create_url_job(user, url, source_type=None)`
  - `_detect_url_source_type(url)`
  - `_source_for_job(job)`
  - `process_job(job_id)`
- `apps/api/app/services/job_dispatcher.py`
  - `dispatch_ingestion_job(db, user_id, job_id)`

YouTube adapter:

- `apps/api/app/features/sources/youtube/source.py`
  - `YouTubeSource.load(identifier)`
  - `extract_text(raw)`
  - `metadata(raw)`
- `apps/api/app/features/sources/youtube/transcript_loader.py`

GitHub adapter:

- `apps/api/app/features/sources/github/source.py`
  - `parse_github_repo_url(url)`
  - `should_ingest_path(path)`
  - `GitHubSource.load(identifier)`
  - `extract_text(raw)`
  - `metadata(raw)`

GitHub behavior to verify:

- Public GitHub repos only.
- Reads default branch.
- Reads recursive tree.
- Selects README, root docs/text files, and common docs folders.
- Skips `.github`.
- Caps selected files with `MAX_FILES`.
- Caps per-file bytes with `MAX_BYTES_PER_FILE`.

Reviewer must verify:

- URL validation prevents SSRF or unexpected host fetches.
- GitHub API rate-limit behavior.
- YouTube transcript failure behavior.
- Source metadata quality for citations.
- Duplicate URL ingestion behavior.
- Legacy synchronous route `POST /api/sources/youtube` is still present and
  should be reviewed as a cleanup candidate.

### 11.3 File Ingestion: PDF, TXT, MD

Frontend:

- `apps/web/app/app/sources/page.jsx`
  - `submitFile(file)`
  - hidden input with `accept=".pdf,.txt,.md,.markdown"`
- `apps/web/src/store/useSagaStore.js`
  - `enqueueFile(file)`
- `apps/web/src/lib/api.js`
  - `api.ingestFile(token, file)`

Backend:

- `apps/api/app/api/sources.py`
  - `ingest_file(file, source_type, user, db)`
- `apps/api/app/services/document_service.py`
  - `create_file_job(user, filename, content, content_type)`
  - `_detect_file_source_type(filename)`
  - `_materialize_upload(job)`
  - `_delete_upload_for_metadata(metadata)`
  - object-storage job metadata
- `apps/api/app/features/sources/pdf/source.py`
  - `PdfSource.load(identifier)`
- `apps/api/app/features/sources/local_file/source.py`
  - `LocalFileSource.load(identifier)`

Reviewer must verify:

- 25 MB file size limit.
- MIME/type validation, not just extension validation.
- Filename/path traversal safety.
- PDF parser safety and failure handling.
- Memory usage of capped chunked upload reads.
- Cleanup of Filebase objects and worker temporary files.
- Production storage assumption between API and worker.
- Behavior for unsupported file types.
- Behavior for scanned PDFs with no extractable text.

## 12. Worker And Queue Flow

Queue files:

- `apps/api/app/workers/celery_app.py`
  - `celery_app`
- `apps/api/app/workers/ingestion_worker.py`
  - `process_ingestion_job(job_id)`
  - `_process_ingestion_job(job_id)`
- `apps/api/app/queue/ingestion.py`
  - `enqueue_ingestion_job(job_id)`
- `apps/api/app/services/job_dispatcher.py`
  - `dispatch_ingestion_job(...)`
- `apps/api/scripts/enqueue_queued_jobs.py`
- `apps/api/scripts/queue_inspect.py`
- `apps/api/scripts/run_celery_worker.py`
- `apps/api/scripts/run_flower.py`
- `apps/api/scripts/wait_for_redis.py`
- `apps/api/scripts/redis_dev.py`

Worker processing sequence:

```text
API creates queued ingestion_jobs row
API calls enqueue_ingestion_job(job_id)
Celery task ingestion.process_job is pushed to Redis
Worker receives job_id
Worker opens AsyncSessionLocal
Worker calls DocumentService.process_job(UUID(job_id))
DocumentService updates job/source/document/chunk state
```

Job states:

```text
queued
running
completed
failed
cancelled
```

Current transition expectations:

```text
queued -> running -> completed
queued -> running -> failed
failed -> queued via retry
cancelled -> queued via retry, although current queued cancel deletes the job
```

Reviewer must verify:

- `cancelled` status usage versus deletion behavior.
- Worker crash behavior.
- Duplicate enqueue behavior.
- Idempotency of `process_job`.
- Whether queue loss is recovered by `enqueue_queued_jobs.py`.
- Whether `running` jobs can be recovered.
- Celery result expiration.
- Redis key growth.
- Flower security.

## 13. Retrieval And RAG Chat Flow

Retrieval files:

- `apps/api/app/features/retrieval/service.py`
  - `RetrievalService.retrieve(user, query, limit=5)`
- `apps/api/app/repositories/chunk_repository.py`
  - `similarity_search(user_id, query_embedding, limit)`
- `apps/api/app/features/retrieval/ranking.py`
  - `distance_to_score(distance)`
- `apps/api/app/features/retrieval/schemas.py`

Chat files:

- `apps/api/app/api/chat.py`
  - `GET /api/chat/sessions`
  - `GET /api/chat/sessions/{session_id}/messages`
  - `DELETE /api/chat/sessions/{session_id}`
  - `POST /api/chat`
- `apps/api/app/features/chat/service.py`
  - `ChatService.ask(...)`
  - `list_sessions(user)`
  - `list_messages(user, chat_session_id)`
  - `delete_session(user, chat_session_id)`
  - `_citation_locator(metadata)`
- `apps/api/app/features/chat/graph.py`
  - `build_rag_messages(question, chunks)`
  - `run_rag_graph(question, chunks, llm_provider)`
- `apps/api/app/repositories/chat_repository.py`
  - `get_or_create_session(...)`
  - `list_sessions(...)`
  - `add_message(...)`
  - `list_messages(...)`
  - `delete_session(...)`

Provider files:

- `apps/api/app/features/embeddings/aicredits_provider.py`
  - `AICreditsEmbeddingProvider.embed(texts)`
- `apps/api/app/features/llm/aicredits_provider.py`
  - `AICreditsLLMProvider.complete(messages, **kwargs)`
  - `stream(...)`

Chat sequence:

```text
POST /api/chat
-> ChatService.ask
-> get_or_create_session
-> RetrievalService.retrieve
-> embedding provider embeds query
-> ChunkRepository.similarity_search
-> run_rag_graph
-> LLM provider complete
-> filter citations to explicit answer markers
-> store user message
-> store assistant message with citations
-> return answer and citations
```

Reviewer must verify:

- Retrieval is scoped by user.
- Empty library behavior.
- Prompt says "I don't know" when context is insufficient.
- Citations correspond to answer-used evidence.
- Chat session ordering by `updated_at`.
- Message persistence behavior after provider failure.
- Streaming support is unused despite provider stream method.
- Query embedding and LLM latency impact request timeouts.

## 14. Frontend App Flow

Frontend routes:

- `/`
  - `apps/web/app/page.js`
  - redirects to `/app/library`.
- `/auth`
  - `apps/web/app/auth/page.jsx`
  - signup/login.
- `/app/library`
  - `apps/web/app/app/library/page.jsx`
  - documents, search, grid/table, delete.
- `/app/sources`
  - `apps/web/app/app/sources/page.jsx`
  - source submission, catalog, recent jobs.
- `/app/jobs`
  - `apps/web/app/app/jobs/page.jsx`
  - job polling, filters, retry/cancel/clear.
- `/app/chat`
  - `apps/web/app/app/chat/page.jsx`
  - conversations, ask, citation drawer.

Shared frontend files:

- `apps/web/src/store/useSagaStore.js`
- `apps/web/src/lib/api.js`
- `apps/web/src/lib/sources.js`
- `apps/web/src/lib/format.js`
- `apps/web/src/components/Workspace.jsx`
- `apps/web/src/components/Sidebar.jsx`
- `apps/web/src/components/Topbar.jsx`
- `apps/web/src/components/TypeTag.jsx`
- `apps/web/app/globals.css`

Workspace refresh:

```text
Workspace initializes auth
-> refresh cookie recovery if needed
-> refreshWorkspace() with Promise.allSettled
-> api.documents
-> api.jobs
-> api.sourceTypes
-> api.chatSessions
-> Sidebar and pages render Zustand state
```

Reviewer must verify:

- `refreshWorkspace()` partial failure behavior when one endpoint fails.
- Frontend auth redirect behavior on expired/invalid token.
- Job polling interval impact.
- Chat optimistic message behavior.
- Citation drawer behavior for missing/deleted source data.
- Mobile layout behavior.
- API base URL behavior in deployed environments.
- Whether frontend should use TypeScript or runtime API validation.

## 15. API Contract Examples

Frontend API client:

- `apps/web/src/lib/api.js`
  - `request(path, options)`
  - unwraps `payload.data ?? payload`.
  - attaches bearer token when provided.

Successful API shape is generally:

```json
{
  "data": {}
}
```

Error shape from app exceptions:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Human-readable message"
  }
}
```

### 15.1 `POST /api/auth/signup`

Request:

```json
{
  "name": "Jane Reader",
  "email": "jane@example.com",
  "password": "password123"
}
```

Response:

	```json
	{
	  "data": {
	    "access_token": "jwt-access-token",
	    "token_type": "bearer",
	    "user": {
      "id": "user-uuid",
      "name": "Jane Reader",
      "email": "jane@example.com"
    }
  }
	}
	```

The response also sets an httpOnly `saga_refresh` cookie.

### 15.2 `POST /api/auth/login`

Request:

```json
{
  "email": "jane@example.com",
  "password": "password123"
}
```

Response:

	```json
	{
	  "data": {
	    "access_token": "jwt-access-token",
	    "token_type": "bearer",
	    "user": {
      "id": "user-uuid",
      "name": "Jane Reader",
      "email": "jane@example.com"
    }
  }
	}
	```

The response also sets an httpOnly `saga_refresh` cookie.

### 15.3 `POST /api/sources/url`

Request:

```json
{
  "url": "https://github.com/owner/repo",
  "source_type": "github"
}
```

Alternative:

```json
{
  "url": "https://www.youtube.com/watch?v=VIDEO_ID",
  "source_type": "youtube"
}
```

Response:

```json
{
  "data": {
    "id": "job-uuid",
    "source_id": null,
    "document_id": null,
    "source_type": "github",
    "source_kind": "url",
    "source_value": "https://github.com/owner/repo",
    "status": "queued",
    "step": "Waiting in queue",
    "progress": 0,
    "error": null,
    "metadata": {},
    "created_at": "2026-07-01T00:00:00Z",
    "started_at": null,
    "completed_at": null
  }
}
```

### 15.4 `POST /api/sources/file`

Request:

```text
multipart/form-data
file=<uploaded pdf/txt/md file>
```

Response:

```json
{
  "data": {
    "id": "job-uuid",
    "source_id": null,
    "document_id": null,
    "source_type": "pdf",
    "source_kind": "file",
    "source_value": "resume.pdf",
    "status": "queued",
    "step": "Waiting in queue",
    "progress": 0,
    "error": null,
    "metadata": {
      "storage_key": "uploads/user-id/generated.pdf",
      "storage_provider": "s3",
      "filename": "resume.pdf",
      "content_type": "application/pdf",
      "size_bytes": 12345
    },
    "created_at": "2026-07-01T00:00:00Z",
    "started_at": null,
    "completed_at": null
  }
}
```

### 15.5 `GET /api/jobs`

Response:

```json
{
  "data": [
    {
      "id": "job-uuid",
      "source_id": "source-uuid",
      "document_id": "document-uuid",
      "source_type": "pdf",
      "source_kind": "file",
      "source_value": "resume.pdf",
      "status": "completed",
      "step": "Ready",
      "progress": 100,
      "error": null,
      "metadata": {
        "filename": "resume.pdf"
      },
      "created_at": "2026-07-01T00:00:00Z",
      "started_at": "2026-07-01T00:00:01Z",
      "completed_at": "2026-07-01T00:00:15Z"
    }
  ]
}
```

### 15.6 `GET /api/documents`

Response:

```json
{
  "data": [
    {
      "id": "document-uuid",
      "source_id": "source-uuid",
      "source_type": "pdf",
      "source_value": "resume.pdf",
      "title": "resume.pdf",
      "status": "done",
      "mega_path": null,
      "raw_text_length": 12000,
      "chunk_count": 24,
      "metadata": {
        "filename": "resume.pdf",
        "page_count": 4
      },
      "created_at": "2026-07-01T00:00:15Z"
    }
  ]
}
```

### 15.7 `POST /api/retrieval`

Request:

```json
{
  "query": "What are the key ideas?",
  "limit": 5
}
```

Response:

```json
{
  "data": {
    "query": "What are the key ideas?",
    "results": [
      {
        "chunk_id": "chunk-uuid",
        "document_id": "document-uuid",
        "content": "Relevant chunk text...",
        "score": 0.82,
        "metadata": {
          "source_type": "pdf",
          "source_title": "resume.pdf",
          "token_start": 0,
          "token_end": 500
        }
      }
    ]
  }
}
```

### 15.8 `POST /api/chat`

Request:

```json
{
  "message": "Summarize this source",
  "chat_session_id": null,
  "limit": 5
}
```

Response:

```json
{
  "data": {
    "chat_session_id": "chat-session-uuid",
    "answer": "The source says...",
    "citations": [
      {
        "chunk_id": "chunk-uuid",
        "document_id": "document-uuid",
        "document_title": "resume.pdf",
        "source_type": "pdf",
        "snippet": "Relevant cited text...",
        "locator": "token 0",
        "score": 0.82,
        "metadata": {
          "source_type": "pdf",
          "source_title": "resume.pdf"
        }
      }
    ]
  }
}
```

Reviewer must verify examples against current Pydantic schemas:

- `apps/api/app/features/auth/schemas.py`
- `apps/api/app/features/ingestion/schemas.py`
- `apps/api/app/features/retrieval/schemas.py`
- `apps/api/app/features/chat/schemas.py`
- `apps/api/app/schemas/common.py`

## 16. Observability And Operations

Current observability files:

- `apps/api/app/core/logging.py`
- `apps/api/app/core/exception_handlers.py`
- `apps/api/scripts/queue_inspect.py`
- `apps/api/scripts/run_flower.py`

Reviewer should check for:

- Request IDs or correlation IDs.
- Job ID in worker logs.
- User-safe public error messages versus internal logs.
- Source type in ingestion logs.
- Document ID in ingestion logs.
- Chunk count in ingestion logs.
- Embedding batch count and provider latency.
- Provider failure status and response body handling.
- Celery task duration.
- Celery retry count.
- Queue depth and oldest queued job age.
- DB query timing for retrieval.
- LLM latency.
- LLM token usage if provider returns it.
- Upload size.
- PDF/text extraction duration.
- GitHub file count and bytes fetched.
- YouTube transcript load duration.
- Stale-running job detection.

Operations commands:

```bash
pnpm run queue:inspect
pnpm run queue:ui
pnpm run queue:enqueue-pending
pnpm run worker:dev
pnpm run redis:dev
```

Reviewer must verify:

- Flower is protected in non-local environments.
- Redis is not publicly exposed.
- Postgres is not publicly exposed.
- Logs do not leak secrets, JWTs, provider keys, or full uploaded content.
- Provider errors are actionable for operators but safe for users.

## 17. Security Threat Model

### 17.1 Auth And Session Risks

Files:

- `apps/web/src/store/useSagaStore.js`
- `apps/web/src/lib/api.js`
- `apps/api/app/core/security.py`
- `apps/api/app/features/auth/service.py`
- `apps/api/app/features/auth/dependencies.py`

Reviewer should inspect:

- Access token remains in memory and is not persisted.
- httpOnly refresh cookie flags, path, SameSite, and rotation behavior.
- Frontend one-time 401 refresh/retry behavior.
- JWT expiry handling.
- JWT secret handling.
- Logout behavior.
- Missing account recovery/email verification if product needs it.

### 17.2 Upload Risks

Files:

- `apps/api/app/api/sources.py`
- `apps/api/app/services/document_service.py`
- `apps/api/app/features/sources/pdf/source.py`
- `apps/api/app/features/sources/local_file/source.py`

Reviewer should inspect:

- File size limits.
- MIME validation.
- Extension validation.
- Filename/path traversal safety.
- Local disk permissions.
- Upload cleanup.
- PDF parser safety.
- Malformed PDF behavior.
- Scanned PDF behavior.
- Resource exhaustion risk from large uploads.

### 17.3 URL Ingestion And SSRF Risks

Files:

- `apps/api/app/services/document_service.py`
- `apps/api/app/features/sources/github/source.py`
- `apps/api/app/features/sources/youtube/transcript_loader.py`

Reviewer should inspect:

- Accepted URL hosts.
- Redirect handling.
- GitHub URL validation.
- YouTube URL validation.
- Whether arbitrary `httpx` fetch can reach internal networks.
- Timeout behavior.
- Rate-limit behavior.

### 17.4 CORS And Service Exposure

Files:

- `apps/api/app/main.py`
- `apps/api/app/config/settings.py`
- `apps/api/scripts/run_flower.py`

Reviewer should inspect:

- `CORS_ORIGINS` in production.
- Flower authentication.
- Redis network exposure.
- Postgres network exposure.
- API trusted host/proxy behavior if deployed behind a proxy.

### 17.5 Authorization And Data Isolation

Files:

- `apps/api/app/features/auth/dependencies.py`
- `apps/api/app/repositories/*.py`
- `apps/api/app/api/*.py`

Reviewer should inspect:

- All protected routes require `get_current_user`.
- Repository queries scope by `user_id`.
- Chat sessions cannot be read across users.
- Documents cannot be deleted across users.
- Retrieval only searches current user's documents.
- Job operations are scoped to current user.

### 17.6 Error Leakage

Files:

- `apps/api/app/core/exceptions.py`
- `apps/api/app/core/exception_handlers.py`
- `apps/api/app/services/document_service.py`
- `apps/api/app/features/embeddings/aicredits_provider.py`
- `apps/api/app/features/llm/aicredits_provider.py`

Reviewer should inspect:

- Whether provider errors leak secrets.
- Whether file paths leak to frontend.
- Whether stack traces are exposed.
- Whether failed job errors should be sanitized for users.

## 18. RAG Quality Review Targets

Files:

- `apps/api/app/features/chunking/chunker.py`
- `apps/api/app/features/retrieval/service.py`
- `apps/api/app/repositories/chunk_repository.py`
- `apps/api/app/features/chat/graph.py`
- `apps/api/app/features/chat/service.py`
- `apps/api/app/features/sources/*/source.py`

Reviewer should inspect:

- Chunk size and overlap.
- Whether chunking preserves source-specific boundaries.
- Whether PDF page numbers are attached per chunk.
- Whether GitHub file paths are attached per chunk.
- Whether YouTube timestamps are attached per chunk.
- Whether text file line ranges are possible.
- Whether citations are actually answer-used chunks.
- Whether citations should be generated by the LLM or validated post-answer.
- Whether hybrid search is needed.
- Whether reranking is needed.
- Whether duplicate chunks are retrieved.
- Whether prompt forces "I don't know" when context is insufficient.
- Hallucination risk.
- Whether retrieval should filter by document/source/time.
- Whether metadata should include source URL, page, file path, timestamp, or
  byte/line offsets.

Current known weak points:

- Assistant citations are filtered to explicit answer markers such as `[1]`.
- GitHub and PDF chunk-level locators are best-effort and need corpus QA.
- YouTube timestamp support needs verification.
- Retrieval is vector-only.

## 19. Scalability Checkpoints

Reviewer should evaluate behavior at these checkpoints.

### 10k Chunks

Check:

- Retrieval latency.
- DB CPU.
- Query plan for cosine ordering.
- API response time for chat.

Expected concern:

- Indexed vector search should be measured.

### 100k Chunks

Check:

- Retrieval latency under concurrent chat.
- Chunk table growth.
- DB memory/CPU.
- Need for hybrid search, reranking, or external vector DB.

Expected concern:

- ivfflat recall/latency should be tuned and measured.

### 1M Chunks

Check:

- Whether Postgres pgvector is still viable.
- Whether external vector DB, partitioning, or reranking is required.
- Backup/restore and migration time.

Expected concern:

- Current search strategy may need hybrid/rerank support.

### 10MB Upload

Check:

- API memory.
- Upload duration.
- PDF/text extraction time.
- Worker processing time.
- Provider embedding payload size.

### 100MB Upload

Check:

- API upload rejection at 25 MB.
- Object storage cleanup.
- Worker memory.
- Provider limits.
- Need for streaming upload and extraction.

Expected concern:

- Uploads over 25 MB are rejected; larger-file support would need streaming
  upload and extraction.

### 100 Concurrent Ingestion Jobs

Check:

- Redis queue depth.
- Worker concurrency.
- Provider rate limits.
- DB connection pool.
- Duplicate or stuck jobs.
- Celery prefetch behavior.

### 100 Active Users Polling Jobs/Chat/Library

Check:

- `GET /jobs` polling every 2.5 seconds.
- `refreshWorkspace()` fan-out.
- Pagination behavior and page size.
- DB load.
- Frontend state growth.

## 20. Testing Status And Required Tests

Current test files:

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

Reviewer should require tests for:

- Auth signup/login failure and success.
- Token expiry behavior.
- User scoping for documents/jobs/chats/retrieval.
- URL ingestion job creation.
- File ingestion job creation.
- Unsupported file rejection.
- PDF parser success/failure.
- Local text parser success/failure.
- GitHub URL parser and path filtering.
- YouTube loader failure behavior.
- Job retry/cancel/clear behavior.
- Worker crash/stale-running recovery.
- Embedding dimension mismatch.
- Embedding provider failure.
- LLM provider failure.
- Retrieval with no documents.
- Retrieval user isolation.
- Chat message persistence.
- Citation shape and metadata.
- Document deletion cascade and source cleanup.
- Upload file cleanup.
- Frontend auth redirect.
- Frontend source submission.
- Frontend jobs polling/actions.
- Frontend chat citation drawer.

## 21. Dead Code And Cleanup Candidates

Reviewer should verify before removing anything.

Candidates:

- `POST /api/sources/youtube` legacy synchronous route in
  `apps/api/app/api/sources.py`.
- `DocumentService.ingest_youtube(...)` legacy sync ingestion path in
  `apps/api/app/services/document_service.py`.
- Storage provider files if MEGA storage is not used by ingestion:
  - `apps/api/app/features/storage/base.py`
  - `apps/api/app/features/storage/factory.py`
  - `apps/api/app/features/storage/mega_provider.py`
- `mega_path` field if no storage path is currently written.
- `cancelled` job status if cancellation deletes queued jobs instead of marking
  them cancelled.
- LLM streaming method if no streaming route is planned soon.

## 22. Fast Reading Order

Recommended review order:

1. `README.md`
2. `arch.md`
3. `package.json`
4. `turbo.json`
5. `apps/api/app/config/settings.py`
6. `apps/api/app/main.py`
7. `apps/api/app/api/router.py`
8. `apps/api/app/api/auth.py`
9. `apps/api/app/api/sources.py`
10. `apps/api/app/api/jobs.py`
11. `apps/api/app/services/document_service.py`
12. `apps/api/app/services/job_dispatcher.py`
13. `apps/api/app/workers/celery_app.py`
14. `apps/api/app/workers/ingestion_worker.py`
15. `apps/api/app/features/sources/*/source.py`
16. `apps/api/app/features/chunking/chunker.py`
17. `apps/api/app/features/embeddings/aicredits_provider.py`
18. `apps/api/app/features/retrieval/service.py`
19. `apps/api/app/repositories/chunk_repository.py`
20. `apps/api/app/features/chat/service.py`
21. `apps/api/app/features/chat/graph.py`
22. `apps/api/app/models/*.py`
23. `apps/api/alembic/versions/*.py`
24. `apps/web/src/lib/api.js`
25. `apps/web/src/store/useSagaStore.js`
26. `apps/web/src/components/Workspace.jsx`
27. `apps/web/src/components/Sidebar.jsx`
28. `apps/web/app/app/sources/page.jsx`
29. `apps/web/app/app/jobs/page.jsx`
30. `apps/web/app/app/library/page.jsx`
31. `apps/web/app/app/chat/page.jsx`
32. `apps/web/app/globals.css`

## 23. Complete File Map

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

- `apps/api/package.json`: API package scripts.
- `apps/api/app/__init__.py`: package marker.
- `apps/api/app/main.py`: FastAPI app factory.
- `apps/api/app/config/settings.py`: settings/env.
- `apps/api/app/db/base.py`: SQLAlchemy base.
- `apps/api/app/db/session.py`: async engine/session.
- `apps/api/app/db/deps.py`: DB dependency.
- `apps/api/app/core/exceptions.py`: app exception types.
- `apps/api/app/core/exception_handlers.py`: JSON error handling.
- `apps/api/app/core/logging.py`: request logging.
- `apps/api/app/core/security.py`: password/JWT helpers.
- `apps/api/app/schemas/common.py`: shared response schemas.

API routes:

- `apps/api/app/api/__init__.py`: package marker.
- `apps/api/app/api/router.py`: router composition.
- `apps/api/app/api/health.py`: health endpoint.
- `apps/api/app/api/auth.py`: signup/login.
- `apps/api/app/api/sources.py`: source catalog and ingestion creation.
- `apps/api/app/api/jobs.py`: job list/actions.
- `apps/api/app/api/documents.py`: library list/delete.
- `apps/api/app/api/retrieval.py`: direct retrieval.
- `apps/api/app/api/chat.py`: chat sessions/messages/ask.
- `apps/api/app/api/providers.py`: provider config endpoint.

API feature files:

- `apps/api/app/features/auth/dependencies.py`
- `apps/api/app/features/auth/schemas.py`
- `apps/api/app/features/auth/service.py`
- `apps/api/app/features/ingestion/schemas.py`
- `apps/api/app/features/sources/base/source.py`
- `apps/api/app/features/sources/base/types.py`
- `apps/api/app/features/sources/catalog.py`
- `apps/api/app/features/sources/youtube/source.py`
- `apps/api/app/features/sources/youtube/transcript_loader.py`
- `apps/api/app/features/sources/github/source.py`
- `apps/api/app/features/sources/pdf/source.py`
- `apps/api/app/features/sources/local_file/source.py`
- `apps/api/app/features/chunking/chunker.py`
- `apps/api/app/features/embeddings/base.py`
- `apps/api/app/features/embeddings/factory.py`
- `apps/api/app/features/embeddings/aicredits_provider.py`
- `apps/api/app/features/retrieval/schemas.py`
- `apps/api/app/features/retrieval/ranking.py`
- `apps/api/app/features/retrieval/service.py`
- `apps/api/app/features/chat/schemas.py`
- `apps/api/app/features/chat/graph.py`
- `apps/api/app/features/chat/service.py`
- `apps/api/app/features/llm/base.py`
- `apps/api/app/features/llm/factory.py`
- `apps/api/app/features/llm/aicredits_provider.py`
- `apps/api/app/features/storage/base.py`
- `apps/api/app/features/storage/factory.py`
- `apps/api/app/features/storage/mega_provider.py`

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

- `apps/api/app/services/document_service.py`
- `apps/api/app/services/job_dispatcher.py`
- `apps/api/app/queue/__init__.py`
- `apps/api/app/queue/ingestion.py`
- `apps/api/app/workers/celery_app.py`
- `apps/api/app/workers/ingestion_worker.py`

API scripts:

- `apps/api/scripts/setup_env.py`
- `apps/api/scripts/db_init.py`
- `apps/api/scripts/redis_dev.py`
- `apps/api/scripts/wait_for_redis.py`
- `apps/api/scripts/enqueue_queued_jobs.py`
- `apps/api/scripts/queue_inspect.py`
- `apps/api/scripts/run_celery_worker.py`
- `apps/api/scripts/run_flower.py`

Migrations:

- `apps/api/alembic.ini`
- `apps/api/alembic/env.py`
- `apps/api/alembic/script.py.mako`
- `apps/api/alembic/versions/0001_initial_schema.py`
- `apps/api/alembic/versions/0002_jobs_and_document_metadata.py`
- `apps/api/alembic/versions/0003_embedding_dimension_4096.py`

Web:

- `apps/web/package.json`
- `apps/web/next.config.js`
- `apps/web/jsconfig.json`
- `apps/web/app/layout.js`
- `apps/web/app/page.js`
- `apps/web/app/globals.css`
- `apps/web/app/auth/page.jsx`
- `apps/web/app/app/layout.jsx`
- `apps/web/app/app/library/page.jsx`
- `apps/web/app/app/sources/page.jsx`
- `apps/web/app/app/jobs/page.jsx`
- `apps/web/app/app/chat/page.jsx`
- `apps/web/src/store/useSagaStore.js`
- `apps/web/src/lib/api.js`
- `apps/web/src/lib/sources.js`
- `apps/web/src/lib/format.js`
- `apps/web/src/components/Workspace.jsx`
- `apps/web/src/components/Sidebar.jsx`
- `apps/web/src/components/Topbar.jsx`
- `apps/web/src/components/TypeTag.jsx`

Worker and Redis:

- `apps/worker/package.json`
- `apps/redis/package.json`

Tests:

- `apps/api/tests/unit/test_chat_graph.py`
- `apps/api/tests/unit/test_chunker.py`
- `apps/api/tests/unit/test_provider_factories.py`
- `apps/api/tests/unit/test_security.py`
- `apps/api/tests/unit/test_sources.py`
- `apps/api/tests/unit/test_youtube_source.py`

## 24. Final Reviewer Output Format

The reviewer must return findings in this format.

```text
## Findings

### 1. <short issue title>

Severity: blocker | high | medium | low
Area: backend | frontend | worker | database | security | deployment | RAG | testing
File(s): <paths>
Function(s): <functions/classes/routes/models>
Evidence from code: <specific code behavior or snippet summary>
What can break: <production impact>
How to reproduce or verify: <commands, manual steps, or tests>
Recommended fix: <specific implementation direction>
Tests to add: <test file or scenario>
Implementation priority: P0 | P1 | P2 | P3

## Guide Mismatches

- <Any place CODE_GUIDE.md differed from actual code. Include correct file/function evidence.>

## Suggested Implementation Order

1. <first fix>
2. <second fix>
3. <third fix>

## Test Plan

- <tests and manual scenarios to run after fixes>

## Residual Risks

- <risks that remain even after suggested fixes>
```

Reviewer rules:

- Findings must lead the response.
- Do not bury blocker/high issues under summaries.
- Do not say "looks good" without listing what was verified.
- Do not recommend a full rewrite unless a specific risk makes it necessary.
- Prefer small, high-impact changes with clear tests.

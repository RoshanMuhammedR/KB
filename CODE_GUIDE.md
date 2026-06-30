# KB User-Flow Code Guide

This guide expands `arch.md` from the user-flow point of view. It is not a file
encyclopedia. Each section starts from what the user/operator does, then follows
the exact frontend files, API routes, services, worker code, tables, and
important functions involved.

Use this when you want to understand behavior or find bottlenecks.

## 0. How To Read The System

The repo is a Turbo monorepo:

```text
apps/web      Next.js UI
apps/api      FastAPI API + DB models + services + Celery task definitions
apps/worker   Celery worker process wrapper
apps/redis    local Redis dev helper
```

Runtime architecture:

```text
User -> Next.js web -> FastAPI API -> Postgres
                              |
                              v
                            Redis -> Celery worker -> Postgres
```

Core rule:

```text
Postgres stores truth.
Redis dispatches work.
Flower observes Celery.
```

Important root commands:

```bash
pnpm run dev
pnpm run db:migrate
pnpm run queue:inspect
pnpm run queue:ui
pnpm run worker:dev
pnpm run build --force
pnpm run test --force
```

## 1. App Boot Flow

### User/Operator Action

```bash
pnpm run dev
```

### What Starts

Root file:

- `package.json`
  - `dev`: `turbo dev`

Turbo sees packages from:

- `pnpm-workspace.yaml`
  - `apps/*`

Package dev scripts:

- `apps/web/package.json`
  - `dev`: cleans `.next`, starts Next on `127.0.0.1:3000`
- `apps/api/package.json`
  - `dev`: runs setup, starts Uvicorn on `127.0.0.1:8000`
- `apps/worker/package.json`
  - `dev`: waits for Redis, enqueues pending DB jobs, starts Celery worker
- `apps/redis/package.json`
  - `dev`: starts/reuses local Redis

### Important Code

API creation:

- `apps/api/app/main.py`
  - `create_app()`
  - adds CORS
  - adds request logging
  - registers exception handlers
  - includes `api_router`

Settings:

- `apps/api/app/config/settings.py`
  - `Settings`
  - `get_settings()`
  - reads root `.env`
  - defines `api_prefix`, `database_url`, `redis_url`, model config, CORS

Redis dev helper:

- `apps/api/scripts/redis_dev.py`
  - starts local `redis-server` if needed
  - if Redis already exists, keeps the dev process alive

Celery worker wrapper:

- `apps/api/scripts/wait_for_redis.py`
  - waits for Redis
- `apps/api/scripts/enqueue_queued_jobs.py`
  - re-enqueues DB jobs with `status=queued`
- `apps/api/scripts/run_celery_worker.py`
  - starts Celery worker

### Bottlenecks / Risks

- All Python packages share one `.venv`.
  - Mitigation already exists: `apps/api/scripts/setup_env.py` uses a file lock.
- `pnpm run dev` starts multiple persistent processes. A failure in one process
  can stop the whole Turbo dev run.
- Redis is required for ingestion jobs. If Redis is down, API job creation can
  mark jobs failed during dispatch.

## 2. Signup/Login Flow

### User Action

User opens:

```text
/auth
```

Then signs up or logs in.

### Frontend Path

Page:

- `apps/web/app/auth/page.jsx`
  - `AuthPage()`
  - `submit(event)`

State:

- `apps/web/src/store/useSagaStore.js`
  - `signup({ name, email, password })`
  - `login({ email, password })`
  - stores `token` and `user`
  - calls `refreshWorkspace()`

API client:

- `apps/web/src/lib/api.js`
  - `api.signup(body)`
  - `api.login(body)`
  - `request(path, options)`

Persisted state:

- `useSagaStore` uses Zustand `persist`
- persisted key: `saga.auth`
- persisted fields: `token`, `user`

### Backend Path

Routes:

- `apps/api/app/api/auth.py`
  - `signup(payload, db)`
  - `login(payload, db)`

Service:

- `apps/api/app/features/auth/service.py`
  - `AuthService.signup(email, password, name)`
  - `AuthService.login(email, password)`
  - `AuthService._token_pair(user_id, email, name)`

Repository:

- `apps/api/app/repositories/user_repository.py`
  - `get_by_email(email)`
  - `create(email, hashed_password, name)`

Security:

- `apps/api/app/core/security.py`
  - `hash_password(password)`
  - `verify_password(password, hashed)`
  - `create_access_token(...)`
  - `create_refresh_token(...)`

Schemas:

- `apps/api/app/features/auth/schemas.py`
  - `SignupRequest`
  - `LoginRequest`
  - `TokenPair`
  - `UserResponse`

Tables:

- `users`

### Important Code Shape

```text
AuthPage.submit
-> useSagaStore.signup/login
-> api.signup/login
-> POST /api/auth/signup or /api/auth/login
-> AuthService
-> UserRepository
-> security helpers
-> token pair
-> Zustand persists token/user
```

### Bottlenecks / Risks

- Token is stored client-side in persisted Zustand state. Simple and fine for
  now, but for stricter security consider httpOnly cookies.
- `JWT_SECRET_KEY=change-me` must be changed outside local dev.
- No email verification/reset password flow yet.

## 3. Protected App Load Flow

### User Action

User opens any `/app/*` route, for example:

```text
/app/library
/app/sources
/app/jobs
/app/chat
```

### Frontend Path

Layout:

- `apps/web/app/app/layout.jsx`
  - `AppLayout({ children })`

Auth gate:

- `apps/web/src/components/Workspace.jsx`
  - checks `token`
  - redirects to `/auth` if missing
  - calls `refreshWorkspace()` if token exists

State:

- `apps/web/src/store/useSagaStore.js`
  - `refreshWorkspace()`

API client calls:

- `api.documents(token)`
- `api.jobs(token)`
- `api.sourceTypes(token)`
- `api.chatSessions(token)`

Shell:

- `apps/web/src/components/Sidebar.jsx`
  - app navigation
  - active jobs count
  - chat session list
  - logout

### Backend Routes Used

- `GET /api/documents`
- `GET /api/jobs`
- `GET /api/sources/types`
- `GET /api/chat/sessions`

### Important Code Shape

```text
Workspace
-> if no token: router.replace("/auth")
-> if token: refreshWorkspace()
-> Promise.all(documents, jobs, sourceTypes, sessions)
-> render Sidebar + page
```

### Bottlenecks / Risks

- `refreshWorkspace()` loads four resources together on app entry.
- If one API call fails, the whole refresh currently fails.
- For larger data, consider paginated documents/jobs/sessions.

## 4. Source Catalog Flow

### User Action

User opens:

```text
/app/sources
```

### Frontend Path

Page:

- `apps/web/app/app/sources/page.jsx`
  - `SourcesPage()`

Store:

- `useSagaStore.refreshWorkspace()`
  - loads `sourceTypes`

API:

- `apps/web/src/lib/api.js`
  - `api.sourceTypes(token)`

Source display helpers:

- `apps/web/src/lib/sources.js`
  - `SOURCE_STYLE`
  - `styleForSource(id)`
  - `detectUrlSource(url)`

### Backend Path

Route:

- `apps/api/app/api/sources.py`
  - `source_types(...)`

Catalog:

- `apps/api/app/features/sources/catalog.py`
  - `SourceTypeInfo`
  - `SOURCE_CATALOG`

Active sources:

```text
youtube
github
pdf
local_file
```

Coming soon:

```text
website
notion
google_docs
audio
```

### Important Code Shape

```text
SourcesPage
-> sourceTypes from Zustand
-> GET /api/sources/types
-> SOURCE_CATALOG
-> frontend renders active/disabled cards
```

### Bottlenecks / Risks

- Source availability is hard-coded in backend catalog.
- Frontend must respect `active=false`; backend still validates supported source
  types independently.

## 5. URL Ingestion Flow: YouTube/GitHub

### User Action

On `/app/sources`, user submits a URL.

Supported now:

```text
YouTube video URL
Public GitHub repository URL
```

### Frontend Path

Page:

- `apps/web/app/app/sources/page.jsx`
  - `submitUrl(event)`
  - calls `detectUrlSource(url)`
  - calls `enqueueUrl(url, detected)`

Store:

- `apps/web/src/store/useSagaStore.js`
  - `enqueueUrl(url, sourceType)`

API client:

- `apps/web/src/lib/api.js`
  - `api.ingestUrl(token, { url, source_type })`

Request:

```http
POST /api/sources/url
Authorization: Bearer <token>
Content-Type: application/json

{
  "url": "...",
  "source_type": "youtube" | "github"
}
```

### Backend API Path

Route:

- `apps/api/app/api/sources.py`
  - `ingest_url(payload, user, db)`

Service:

- `apps/api/app/services/document_service.py`
  - `DocumentService.create_url_job(user, url, source_type)`
  - `_detect_url_source_type(url)`

Dispatch:

- `apps/api/app/services/job_dispatcher.py`
  - `dispatch_ingestion_job(db, user.id, job.id)`

Queue:

- `apps/api/app/queue/ingestion.py`
  - `enqueue_ingestion_job(job_id)`
  - calls `process_ingestion_job.delay(job_id)`

Tables:

- creates row in `ingestion_jobs`

### Worker Path

Celery app:

- `apps/api/app/workers/celery_app.py`
  - `celery_app`

Task:

- `apps/api/app/workers/ingestion_worker.py`
  - `process_ingestion_job(job_id)`
  - `_process_ingestion_job(job_id)`

Processing service:

- `apps/api/app/services/document_service.py`
  - `process_job(job_id)`
  - `_source_for_job(job)`

Source adapters:

- YouTube:
  - `apps/api/app/features/sources/youtube/source.py`
    - `YouTubeSource.load(identifier)`
    - `extract_text(raw)`
    - `metadata(raw)`
  - `apps/api/app/features/sources/youtube/transcript_loader.py`
    - `YouTubeTranscriptLoader.load(url)`
- GitHub:
  - `apps/api/app/features/sources/github/source.py`
    - `parse_github_repo_url(url)`
    - `should_ingest_path(path)`
    - `GitHubSource.load(identifier)`
    - `extract_text(raw)`
    - `metadata(raw)`

Chunking:

- `apps/api/app/features/chunking/chunker.py`
  - `TokenChunker.split(text)`

Embedding:

- `apps/api/app/features/embeddings/factory.py`
  - `get_embedding_provider()`
- `apps/api/app/features/embeddings/aicredits_provider.py`
  - `AICreditsEmbeddingProvider.embed(texts)`
  - `_validate_dimensions(embeddings)`

Persistence:

- `apps/api/app/repositories/document_repository.py`
  - `create_source(...)`
  - `set_source_status(...)`
  - `create_document(...)`
  - `update_chunk_count(...)`
- `apps/api/app/repositories/chunk_repository.py`
  - `bulk_create(document_id, chunks)`
- `apps/api/app/repositories/job_repository.py`
  - `mark_running(...)`
  - `update_progress(...)`
  - `mark_completed(...)`
  - `mark_failed(...)`

Tables:

- `ingestion_jobs`
- `sources`
- `documents`
- `chunks`

### Full URL Flow

```text
SourcesPage.submitUrl
-> useSagaStore.enqueueUrl
-> api.ingestUrl
-> POST /api/sources/url
-> DocumentService.create_url_job
-> ingestion_jobs row status=queued
-> dispatch_ingestion_job
-> enqueue_ingestion_job
-> Celery task ingestion.process_job
-> DocumentService.process_job
-> YouTubeSource or GitHubSource
-> TokenChunker.split
-> AICreditsEmbeddingProvider.embed
-> ChunkRepository.bulk_create
-> job status=completed/failed
```

### Bottlenecks / Risks

YouTube:

- transcript may be unavailable
- YouTube may rate-limit
- current code depends on the transcript loader boundary

GitHub:

- public repos only
- no GitHub token, so API rate limits can hit
- file downloads are sequential
- repo text is concatenated before chunking

Shared ingestion:

- embeddings are sent in one request
- all chunks are inserted in one bulk operation
- no automatic retry/backoff yet
- local uploaded/source files are not in durable object storage

## 6. File Ingestion Flow: PDF/Text/Markdown

### User Action

On `/app/sources`, user uploads:

```text
.pdf
.txt
.md
.markdown
```

### Frontend Path

Page:

- `apps/web/app/app/sources/page.jsx`
  - `submitFile(file)`

Store:

- `apps/web/src/store/useSagaStore.js`
  - `enqueueFile(file)`

API client:

- `apps/web/src/lib/api.js`
  - `api.ingestFile(token, file)`
  - creates `FormData`

Request:

```http
POST /api/sources/file
Authorization: Bearer <token>
Content-Type: multipart/form-data

file=<upload>
```

### Backend API Path

Route:

- `apps/api/app/api/sources.py`
  - `ingest_file(file, source_type, user, db)`

Service:

- `apps/api/app/services/document_service.py`
  - `create_file_job(user, filename, content)`
  - `_detect_file_source_type(filename)`

Upload storage:

- writes file bytes to:

```text
apps/api/uploads/<uuid>.<ext>
```

Job metadata:

```json
{
  "stored_path": "...",
  "filename": "original-name.pdf"
}
```

Dispatch:

- `apps/api/app/services/job_dispatcher.py`
  - `dispatch_ingestion_job(...)`

### Worker Source Adapters

PDF:

- `apps/api/app/features/sources/pdf/source.py`
  - `PdfSource.load(identifier)`
  - uses `pypdf.PdfReader`
  - extracts page text

Text/Markdown:

- `apps/api/app/features/sources/local_file/source.py`
  - `LocalFileSource.load(identifier)`
  - reads UTF-8 text

Then same chunk/embed/persist path as URL ingestion.

### Full File Flow

```text
SourcesPage.submitFile
-> useSagaStore.enqueueFile
-> api.ingestFile
-> POST /api/sources/file
-> DocumentService.create_file_job
-> file saved to apps/api/uploads
-> ingestion_jobs row status=queued
-> Celery task
-> PdfSource or LocalFileSource
-> TokenChunker
-> EmbeddingProvider
-> chunks persisted
-> job completed/failed
```

### Bottlenecks / Risks

- API reads entire uploaded file into memory: `content = await file.read()`.
- Files are stored on local disk; this is not safe for multi-instance hosting.
- Large PDFs can be slow to parse.
- PDF page/chunk citation metadata is basic.
- No file size/page count limits yet.

## 7. Jobs Page Flow

### User Action

User opens:

```text
/app/jobs
```

User can:

- view jobs
- filter by status
- retry failed/cancelled jobs
- cancel queued jobs
- clear completed jobs

### Frontend Path

Page:

- `apps/web/app/app/jobs/page.jsx`
  - `JobsPage()`
  - `action(fn, ok)`
  - polls every 2.5 seconds:

```js
setInterval(() => refreshJobs().catch(() => {}), 2500)
```

Store:

- `apps/web/src/store/useSagaStore.js`
  - `refreshJobs()`
  - `retryJob(id)`
  - `cancelJob(id)`
  - `clearCompleted()`

API client:

- `apps/web/src/lib/api.js`
  - `api.jobs(token)`
  - `api.retryJob(token, id)`
  - `api.cancelJob(token, id)`
  - `api.clearCompleted(token)`

### Backend Path

Routes:

- `apps/api/app/api/jobs.py`
  - `list_jobs(...)`
  - `get_job(...)`
  - `retry_job(...)`
  - `cancel_job(...)`
  - `clear_completed(...)`

Repository:

- `apps/api/app/repositories/job_repository.py`
  - `list_for_user(user_id)`
  - `get_for_user(job_id, user_id)`
  - `reset(job)`
  - `delete_queued(job)`
  - `clear_completed(user_id)`

Retry dispatch:

- `apps/api/app/services/job_dispatcher.py`
  - `dispatch_ingestion_job(...)`

Serializer:

- `apps/api/app/services/document_service.py`
  - `serialize_job(job)`

Table:

- `ingestion_jobs`

### Full Jobs Flow

```text
JobsPage
-> refreshJobs every 2.5s
-> GET /api/jobs
-> JobRepository.list_for_user
-> serialize_job
-> UI renders current status/progress
```

Retry:

```text
JobsPage retry
-> POST /api/jobs/{id}/retry
-> JobRepository.reset
-> dispatch_ingestion_job
-> Celery task
```

Cancel:

```text
JobsPage cancel
-> DELETE /api/jobs/{id}
-> only allowed if status=queued
-> JobRepository.delete_queued
```

### Bottlenecks / Risks

- Polling every 2.5 seconds is fine locally but can add API load with many users.
- Running jobs cannot currently be cancelled once worker starts them.
- If worker dies mid-job, job can remain `running`.
- `clear_completed` deletes job rows; it does not delete documents.

## 8. Library Flow

### User Action

User opens:

```text
/app/library
```

User can:

- see ingested documents
- search locally
- delete a document

### Frontend Path

Page:

- `apps/web/app/app/library/page.jsx`
  - `LibraryPage()`
  - `remove(id)`

Store:

- `apps/web/src/store/useSagaStore.js`
  - `refreshDocuments()`
  - `deleteDocument(id)`

API client:

- `apps/web/src/lib/api.js`
  - `api.documents(token)`
  - `api.deleteDocument(token, id)`

Display:

- `apps/web/src/components/TypeTag.jsx`
- `apps/web/src/lib/format.js`

### Backend Path

Routes:

- `apps/api/app/api/documents.py`
  - list documents
  - delete document

Service:

- `apps/api/app/services/document_service.py`
  - `list_documents(user_id)`
  - `delete_document(user_id, document_id)`
  - `serialize_document(document)`

Repository:

- `apps/api/app/repositories/document_repository.py`
  - `list_for_user(user_id)`
  - `delete_for_user(document_id, user_id)`

Tables:

- `documents`
- `sources`
- `chunks`

### Full Library Flow

```text
LibraryPage
-> refreshDocuments
-> GET /api/documents
-> DocumentRepository.list_for_user
-> serialize_document
-> UI renders title/source/status/chunks
```

Delete:

```text
LibraryPage.remove
-> DELETE /api/documents/{document_id}
-> DocumentService.delete_document
-> DocumentRepository.delete_for_user
-> DB cascade deletes chunks
```

### Bottlenecks / Risks

- Document list is not paginated.
- Search is client-side only.
- Deleting a document does not remove uploaded source files from local disk.

## 9. Chat Session List Flow

### User Action

User opens:

```text
/app/chat
```

User sees conversations and can select/delete them.

### Frontend Path

Page:

- `apps/web/app/app/chat/page.jsx`
  - `ChatPage()`

Sidebar:

- `apps/web/src/components/Sidebar.jsx`
  - renders chat sessions in main app sidebar

Store:

- `apps/web/src/store/useSagaStore.js`
  - `loadSessions()`
  - `selectSession(id)`
  - `newChat()`
  - `deleteChat(id)`

API client:

- `apps/web/src/lib/api.js`
  - `api.chatSessions(token)`
  - `api.chatMessages(token, id)`
  - `api.deleteChat(token, id)`

### Backend Path

Routes:

- `apps/api/app/api/chat.py`
  - `list_sessions(...)`
  - `list_messages(...)`
  - `delete_session(...)`

Service:

- `apps/api/app/features/chat/service.py`
  - `list_sessions(user)`
  - `list_messages(user, chat_session_id)`
  - `delete_session(user, chat_session_id)`

Repository:

- `apps/api/app/repositories/chat_repository.py`
  - `list_sessions(user_id)`
  - `get_session_for_user(session_id, user_id)`
  - `list_messages(session_id)`
  - `delete_session(session)`

Tables:

- `chat_sessions`
- `messages`

### Bottlenecks / Risks

- Session list is not paginated.
- Sidebar and chat page both depend on session state in one broad Zustand store.

## 10. Ask Chat Question Flow

### User Action

User types a message in:

```text
/app/chat
```

### Frontend Path

Page:

- `apps/web/app/app/chat/page.jsx`
  - `send(text)`
  - `Message({ message, onSelectCitation })`
  - `CitationDrawer({ citation, onClose })`
  - `citationLabel(citation, max)`

Store:

- `apps/web/src/store/useSagaStore.js`
  - `ask(message)`
  - adds optimistic user message
  - calls API
  - appends assistant response
  - reloads sessions

API client:

- `apps/web/src/lib/api.js`
  - `api.ask(token, body)`

Request:

```http
POST /api/chat

{
  "message": "question",
  "chat_session_id": "optional existing session",
  "limit": 5
}
```

### Backend Path

Route:

- `apps/api/app/api/chat.py`
  - `chat(payload, user, db)`

Service:

- `apps/api/app/features/chat/service.py`
  - `ChatService.ask(user, message, chat_session_id, limit)`
  - `_citation_locator(metadata)`

Retrieval:

- `apps/api/app/features/retrieval/service.py`
  - `RetrievalService.retrieve(user, query, limit)`

Embedding:

- `apps/api/app/features/embeddings/aicredits_provider.py`
  - `AICreditsEmbeddingProvider.embed([query])`

Vector search:

- `apps/api/app/repositories/chunk_repository.py`
  - `similarity_search(user_id, query_embedding, limit)`

Prompt:

- `apps/api/app/features/chat/graph.py`
  - `build_rag_messages(question, chunks)`
  - `run_rag_graph(question, chunks, llm_provider)`

LLM:

- `apps/api/app/features/llm/factory.py`
  - `get_llm_provider()`
- `apps/api/app/features/llm/aicredits_provider.py`
  - `AICreditsLLMProvider.complete(messages, **kwargs)`

Persistence:

- `apps/api/app/repositories/chat_repository.py`
  - `get_or_create_session(user_id, title)`
  - `add_message(session_id, role, content, citations)`

Tables:

- `chat_sessions`
- `messages`
- `chunks`
- `documents`

### Full Chat Flow

```text
ChatPage.send
-> useSagaStore.ask
-> optimistic user message
-> POST /api/chat
-> ChatService.ask
-> ChatRepository.get_or_create_session
-> ChatRepository.add_message(user)
-> RetrievalService.retrieve
-> EmbeddingProvider.embed(query)
-> ChunkRepository.similarity_search
-> build_rag_messages
-> LLMProvider.complete
-> ChatRepository.add_message(assistant with citations)
-> response to frontend
-> assistant message appended
-> citations rendered as badges
```

### Citation Display Flow

Backend citation schema:

- `apps/api/app/features/chat/schemas.py`
  - `ChatCitation`

Backend citation creation:

- `apps/api/app/features/chat/service.py`
  - creates citations with:
    - chunk ID
    - document ID
    - document title
    - source type
    - snippet
    - score
    - locator
    - metadata

Frontend display:

- `apps/web/app/app/chat/page.jsx`
  - `Message`
  - citation badge button
  - `CitationDrawer`

### Bottlenecks / Risks

- Chat is not streaming.
- Retrieval and LLM happen during one API request.
- Exact pgvector search can slow down as chunk count grows.
- Query embedding happens on every question; no cache.
- LLM provider failures directly fail the chat request.

## 11. Direct Retrieval Flow

### Developer Action

Call retrieval API directly for debugging:

```http
POST /api/retrieval

{
  "query": "...",
  "limit": 5
}
```

### Backend Path

Route:

- `apps/api/app/api/retrieval.py`
  - `retrieve(payload, user, db)`

Service:

- `apps/api/app/features/retrieval/service.py`
  - `RetrievalService.retrieve(user, query, limit)`

Schemas:

- `apps/api/app/features/retrieval/schemas.py`
  - `RetrievalRequest`
  - `RetrievedChunk`
  - `RetrievalResponse`

Ranking:

- `apps/api/app/features/retrieval/ranking.py`
  - `distance_to_score(distance)`

Repository:

- `apps/api/app/repositories/chunk_repository.py`
  - `similarity_search(...)`

### Bottlenecks / Risks

- This is the cleanest place to benchmark vector search speed.
- If retrieval is slow here, chat will also be slow.

## 12. Queue And Flower Flow

### Operator Action

Inspect queue:

```bash
pnpm run queue:inspect
```

Open Flower:

```bash
pnpm run queue:ui
```

Open:

```text
http://127.0.0.1:5555
```

### Files

Queue inspect:

- `apps/api/package.json`
  - `queue:inspect`
- `apps/api/scripts/queue_inspect.py`

Flower:

- `package.json`
  - `queue:ui`
- `apps/worker/package.json`
  - `queue:ui`
- `apps/api/scripts/run_flower.py`

Celery:

- `apps/api/app/workers/celery_app.py`
- `apps/api/app/workers/ingestion_worker.py`

Redis:

- `apps/api/scripts/redis_dev.py`
- `apps/redis/package.json`

### Important Redis Keys

Celery uses Kombu/Redis keys. You may see:

```text
ingestion
_kombu.binding.ingestion
celery-task-meta-...
```

Meaning:

- `ingestion`: queued messages list
- `_kombu.binding.ingestion`: Celery queue binding metadata
- `celery-task-meta-*`: task result metadata

### Important Setting

Local Flower uses:

```env
FLOWER_UNAUTHENTICATED_API=true
```

Do not expose that publicly in production.

### Bottlenecks / Risks

- Flower is an operator tool, not the source of truth.
- Redis result metadata can accumulate.
- For production, put Flower behind auth/internal network.

## 13. Provider Configuration Flow

### User/Operator Action

Set provider/model environment variables in `.env`.

### Files

Settings:

- `apps/api/app/config/settings.py`
  - `llm_provider`
  - `embedding_provider`
  - `aicredits_base_url`
  - `aicredits_api_key`
  - `llm_model`
  - `embedding_model`
  - `embedding_dimensions`

Provider factories:

- `apps/api/app/features/embeddings/factory.py`
  - `get_embedding_provider()`
- `apps/api/app/features/llm/factory.py`
  - `get_llm_provider()`

Providers:

- `apps/api/app/features/embeddings/aicredits_provider.py`
  - `AICreditsEmbeddingProvider`
- `apps/api/app/features/llm/aicredits_provider.py`
  - `AICreditsLLMProvider`

Provider API route:

- `apps/api/app/api/providers.py`

### Important Current Setup

Current local/default embedding:

```text
EMBEDDING_MODEL=baai/bge-en-icl
EMBEDDING_DIMENSIONS=4096
```

Migration:

- `apps/api/alembic/versions/0003_embedding_dimension_4096.py`

### Bottlenecks / Risks

- pgvector `ivfflat` does not support vectors above 2000 dimensions.
- Current 4096 setup uses exact cosine ordering.
- If embedding model changes dimensions, schema must change too.
- `AICreditsEmbeddingProvider._validate_dimensions()` catches mismatch early.

## 14. Database Migration Flow

### Operator Action

Run:

```bash
pnpm run db:migrate
```

Create migration:

```bash
pnpm run db:migration -- -m "message"
```

### Files

Scripts:

- `apps/api/package.json`
  - `db:init`
  - `db:migrate`
  - `db:migration`
  - `db:current`
  - `db:sql`
- `apps/api/scripts/db_init.py`

Alembic:

- `apps/api/alembic.ini`
- `apps/api/alembic/env.py`
- `apps/api/alembic/script.py.mako`
- `apps/api/alembic/versions/0001_initial_schema.py`
- `apps/api/alembic/versions/0002_jobs_and_document_metadata.py`
- `apps/api/alembic/versions/0003_embedding_dimension_4096.py`

Models:

- `apps/api/app/models/*.py`

### Important Flow

```text
pnpm run db:migrate
-> apps/api/package.json script
-> setup_env.py
-> alembic upgrade head
-> alembic/env.py loads metadata/settings
-> migration files run
```

### Bottlenecks / Risks

- Vector dimension changes are not automatic; they need migrations.
- Existing embeddings may block dimension migration if incompatible.
- Local DB URL placeholder is normalized in `settings.py`.

## 15. Adding A New Source Flow

### Developer Action

Add a new ingestion source, for example website or DOCX.

### Files To Touch

1. New adapter:

```text
apps/api/app/features/sources/<name>/source.py
```

Implement:

```python
load(identifier)
extract_text(raw)
metadata(raw)
```

2. Source catalog:

```text
apps/api/app/features/sources/catalog.py
```

Turn the source active or add metadata.

3. Source enum if new type does not exist:

```text
apps/api/app/models/source.py
```

Then add Alembic migration.

4. Detection/dispatch:

```text
apps/api/app/services/document_service.py
```

Update:

- `_detect_url_source_type`
- `_detect_file_source_type`
- `_source_for_job`

5. Frontend:

```text
apps/web/app/app/sources/page.jsx
apps/web/src/lib/sources.js
```

6. Tests:

```text
apps/api/tests/unit/test_sources.py
```

### Bottlenecks / Risks

- Keep API route behavior job-based.
- Do not parse/ingest in the API request.
- Keep heavy work in Celery worker.

## 16. Error Handling Flow

### App Errors

Files:

- `apps/api/app/core/exceptions.py`
- `apps/api/app/core/exception_handlers.py`

Use app exceptions:

- `ValidationError`
- `AuthError`
- `NotFoundError`
- `ProviderError`

### Ingestion Errors

File:

- `apps/api/app/services/document_service.py`
  - `process_job`

Failure path:

```text
exception
-> rollback
-> reload job
-> mark source failed if source exists
-> mark job failed with error
```

### Frontend Errors

Files:

- `apps/web/src/lib/api.js`
  - throws API error message
- pages use `toast.error(error.message)`

### Bottlenecks / Risks

- Worker failures are stored on `ingestion_jobs.error`.
- Some errors can be long; repository truncates error to 2000 chars.
- No global error boundary in frontend yet.

## 17. Bottleneck Map By Flow

### Ingestion

Pressure points:

- API reads upload into memory.
- local disk upload storage.
- source text is held in memory.
- embeddings sent in one request.
- no retries/backoff.
- running job can get stuck if worker dies.

Best next fixes:

1. Batch embeddings.
2. Add Celery retries/backoff.
3. Add stale-running-job recovery.
4. Move uploads to object storage.

### Retrieval/Chat

Pressure points:

- 4096 exact vector search.
- query embedding per request.
- LLM request blocks HTTP response.
- no streaming.

Best next fixes:

1. Decide search strategy: smaller indexed embeddings vs external vector DB.
2. Add streaming chat.
3. Cache query embeddings where useful.

### Frontend

Pressure points:

- one broad Zustand store.
- polling jobs every 2.5s.
- unpaginated documents/jobs/sessions.

Best next fixes:

1. Split stores or use narrower selectors.
2. Add pagination.
3. Replace polling with SSE/WebSocket later.

### Queue/Ops

Pressure points:

- Redis result metadata can grow.
- Flower is unauthenticated locally.
- worker health is not shown inside product UI.

Best next fixes:

1. Configure result expiration.
2. Add internal admin jobs/worker health page.
3. Add metrics for queue depth, duration, failures.

## 18. Debugging By Symptom

### `pnpm run dev` fails

Check:

```text
apps/*/package.json
apps/api/scripts/setup_env.py
apps/api/scripts/redis_dev.py
apps/api/scripts/wait_for_redis.py
```

### API starts but frontend cannot call it

Check:

```text
apps/web/src/lib/api.js
apps/api/app/config/settings.py
.env CORS_ORIGINS
```

### Login fails

Check:

```text
apps/api/app/api/auth.py
apps/api/app/features/auth/service.py
apps/api/app/core/security.py
apps/api/app/repositories/user_repository.py
```

### Job stays queued

Check:

```bash
pnpm run queue:inspect
pnpm run worker:dev
pnpm run queue:ui
```

Code:

```text
apps/api/app/services/job_dispatcher.py
apps/api/app/queue/ingestion.py
apps/api/app/workers/ingestion_worker.py
apps/api/scripts/enqueue_queued_jobs.py
```

### Job fails

Check DB:

```sql
select id, source_type, status, step, progress, error
from ingestion_jobs
order by created_at desc;
```

Code:

```text
apps/api/app/services/document_service.py
apps/api/app/features/sources/<source>/source.py
apps/api/app/features/embeddings/aicredits_provider.py
```

### Chat is slow

Check:

```text
apps/api/app/features/retrieval/service.py
apps/api/app/repositories/chunk_repository.py
apps/api/app/features/llm/aicredits_provider.py
```

Likely causes:

- vector search
- embedding API
- LLM API

### Citation UI looks wrong

Check:

```text
apps/api/app/features/chat/service.py
apps/api/app/features/chat/schemas.py
apps/web/app/app/chat/page.jsx
```

## 19. Files By Flow

Auth:

```text
apps/web/app/auth/page.jsx
apps/web/src/store/useSagaStore.js
apps/web/src/lib/api.js
apps/api/app/api/auth.py
apps/api/app/features/auth/service.py
apps/api/app/features/auth/dependencies.py
apps/api/app/core/security.py
apps/api/app/repositories/user_repository.py
apps/api/app/models/user.py
```

Workspace load:

```text
apps/web/app/app/layout.jsx
apps/web/src/components/Workspace.jsx
apps/web/src/components/Sidebar.jsx
apps/web/src/store/useSagaStore.js
apps/api/app/api/documents.py
apps/api/app/api/jobs.py
apps/api/app/api/sources.py
apps/api/app/api/chat.py
```

Ingestion:

```text
apps/web/app/app/sources/page.jsx
apps/web/src/store/useSagaStore.js
apps/web/src/lib/api.js
apps/api/app/api/sources.py
apps/api/app/services/document_service.py
apps/api/app/services/job_dispatcher.py
apps/api/app/queue/ingestion.py
apps/api/app/workers/celery_app.py
apps/api/app/workers/ingestion_worker.py
apps/api/app/features/sources/*/source.py
apps/api/app/features/chunking/chunker.py
apps/api/app/features/embeddings/aicredits_provider.py
apps/api/app/repositories/job_repository.py
apps/api/app/repositories/document_repository.py
apps/api/app/repositories/chunk_repository.py
```

Jobs:

```text
apps/web/app/app/jobs/page.jsx
apps/web/src/store/useSagaStore.js
apps/web/src/lib/api.js
apps/api/app/api/jobs.py
apps/api/app/repositories/job_repository.py
apps/api/app/services/job_dispatcher.py
```

Library:

```text
apps/web/app/app/library/page.jsx
apps/web/src/store/useSagaStore.js
apps/web/src/lib/api.js
apps/api/app/api/documents.py
apps/api/app/services/document_service.py
apps/api/app/repositories/document_repository.py
```

Chat:

```text
apps/web/app/app/chat/page.jsx
apps/web/src/store/useSagaStore.js
apps/web/src/lib/api.js
apps/api/app/api/chat.py
apps/api/app/features/chat/service.py
apps/api/app/features/chat/graph.py
apps/api/app/features/retrieval/service.py
apps/api/app/repositories/chunk_repository.py
apps/api/app/features/llm/aicredits_provider.py
apps/api/app/repositories/chat_repository.py
```

Queue/Ops:

```text
apps/worker/package.json
apps/redis/package.json
apps/api/scripts/redis_dev.py
apps/api/scripts/wait_for_redis.py
apps/api/scripts/enqueue_queued_jobs.py
apps/api/scripts/queue_inspect.py
apps/api/scripts/run_celery_worker.py
apps/api/scripts/run_flower.py
```

Migrations:

```text
apps/api/alembic/env.py
apps/api/alembic/versions/0001_initial_schema.py
apps/api/alembic/versions/0002_jobs_and_document_metadata.py
apps/api/alembic/versions/0003_embedding_dimension_4096.py
apps/api/app/models/*.py
```

## 20. Best Reading Order

If you are new to the code, read in this order:

1. `arch.md`
2. this guide
3. `apps/web/src/store/useSagaStore.js`
4. `apps/web/src/lib/api.js`
5. `apps/api/app/api/sources.py`
6. `apps/api/app/services/document_service.py`
7. `apps/api/app/workers/ingestion_worker.py`
8. `apps/api/app/features/chat/service.py`
9. `apps/api/app/features/retrieval/service.py`
10. `apps/api/app/repositories/chunk_repository.py`

That path covers the real product flows and the likely bottlenecks first.

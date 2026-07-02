# Architecture

## Monorepo Layout

The product is wrapped as a Turbo + pnpm workspace. Root commands such as
`pnpm run dev`, `pnpm run db:init`, and `pnpm run start` fan out to workspace
packages, so local development and hosting can use the same command surface.

```text
apps/
  api/      FastAPI backend
  web/      Next.js Saga frontend
  worker/   Celery ingestion worker
  redis/    local Redis dev helper
```

The backend is feature-oriented under `apps/api/app/features` so sources can be
added as source adapters without rewriting ingestion, retrieval, or API routing.
The frontend is an app-router Next.js app using Zustand for auth, workspace,
jobs, and chat state.

## Runtime Services

```text
web       Next.js UI
api       FastAPI HTTP API
worker    Celery worker process
redis     queue broker
postgres  durable app data + pgvector chunks
filebase  S3-compatible upload staging
```

In local development, `pnpm run dev` starts all workspace dev processes. In
production, run `web`, `api`, `worker`, `redis`, `postgres`, and Filebase S3
storage as separate services. Postgres is always the source of truth for job
state; Redis is only used to dispatch work to workers.

## Request Lifecycle

```mermaid
flowchart LR
  Client --> FastAPI
  FastAPI --> Auth["JWT dependency"]
  Auth --> Route["API route"]
  Route --> Service
  Service --> Repo["SQLAlchemy repository"]
  Repo --> Postgres["Postgres + pgvector"]
```

Every protected route resolves a real user from the access token. Repository
queries scope rows by `user_id` so documents, chunks, and chats remain isolated.

Public API routes live under `/api` with no version segment. The current main
route groups are:

- `/auth` for signup, login, refresh, and current user.
- `/sources` for source catalog and ingestion job creation.
- `/jobs` for job list, retry, cancel, and clear-completed actions.
- `/documents` for library list and document deletion.
- `/chat` for ask/continue, sessions, messages, and deletion.
- `/retrieval` and `/providers` for direct backend utilities.

## Ingestion Pipeline

```mermaid
flowchart TD
  User["POST /sources/url or /sources/file"] --> API["FastAPI"]
  API --> Job["ingestion_jobs row"]
  API --> Filebase["Filebase S3 upload object"]
  API --> Redis["Redis queue"]
  Redis --> Worker["Celery worker"]
  Worker --> Filebase
  Worker --> Source["Source adapter"]
  Source --> Chunker["TokenChunker"]
  Chunker --> Embed["EmbeddingProvider"]
  Embed --> Store["documents + chunks tables"]
  Worker --> Job
```

Postgres is the durable job state and Redis is only the dispatch layer. File
uploads are staged in Filebase through S3-compatible object storage before the
job is queued, so the API and worker can run as separate services without a
shared filesystem. LangChain is only used at the YouTube transcript boundary.
Raw LangChain documents are converted into `RawDocument` immediately.

The active source adapters are:

- `youtube`: YouTube transcript ingestion.
- `github`: public GitHub repository README/docs/text ingestion.
- `pdf`: server-side PDF text extraction.
- `local_file`: `.txt`, `.md`, and `.markdown` uploads.

Website, Notion, Google Docs, audio, DOCX, and other source types are exposed as
coming-soon UI options only. They are not active ingestion adapters yet.

Job lifecycle:

```text
queued -> running -> completed
queued -> running -> failed
failed/cancelled -> queued, when retried
```

Queued jobs can be cancelled before a worker starts them. Failed or cancelled
jobs can be retried; retry cleans partial source/document/chunk rows, resets the
Postgres job row, and enqueues a new Redis message. Running jobs older than
`INGESTION_STALE_AFTER_MINUTES` are marked failed so they can be retried.

## Retrieval Pipeline

```mermaid
flowchart TD
  Query --> Embed["EmbeddingProvider.embed"]
  Embed --> Pgvector["pgvector cosine search"]
  Pgvector --> Rank["distance_to_score"]
  Rank --> Response["Retrieved chunks"]
```

The embedding model and vector dimensions are environment-driven. Current local
defaults use `openai/text-embedding-3-small` with `1536` dimensions, allowing a
pgvector `ivfflat` cosine index on `chunks.embedding`. If the embedding provider
or model changes, update `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`, reset or
re-ingest development data, and keep the vector migration in sync.

## Chat Pipeline

```mermaid
flowchart TD
  Message --> Retrieve["RetrievalService"]
  Retrieve --> Prompt["RAG prompt builder"]
  Prompt --> LLM["LLMProvider"]
  LLM --> Persist["messages table"]
  Persist --> Answer["answer + citations"]
```

The graph boundary is intentionally small so a richer LangGraph workflow can
replace `features/chat/graph.py` without route churn.

Chat citations are stored with assistant messages and include display-ready
metadata: document title, source type, snippet, score, and locator metadata.
The LLM is prompted to cite retrieved chunks with inline markers such as `[1]`;
the API returns only retrieved chunks referenced by valid markers. The frontend
renders those citations as compact badges and opens citation details in a side
drawer.

## Queue Operations

The queue commands are exposed through pnpm from the repo root:

```bash
pnpm run redis:dev
pnpm run worker:dev
pnpm run queue:inspect
pnpm run queue:enqueue-pending
pnpm run queue:ui
```

`queue:inspect` reads Celery Redis keys and prints queue counts.
`queue:enqueue-pending` scans Postgres for `queued` ingestion jobs and dispatches
them into Redis again. The worker runs this same pending-job enqueue step on
startup.
`queue:ui` starts Flower, the standard Celery dashboard, at
`http://127.0.0.1:5555`.
Local development enables Flower's unauthenticated API for convenience. Do not
expose that setting publicly; use Flower auth or an authenticated internal
network/proxy in production.

## Configuration

Important backend environment variables:

- `DATABASE_URL`: async Postgres URL.
- `REDIS_URL`: Redis broker/result URL for Celery.
- `INGESTION_QUEUE_NAME`: queue name, default `ingestion`.
- `FLOWER_PORT`, `FLOWER_UNAUTHENTICATED_API`: local Flower dashboard config.
- `JWT_SECRET_KEY`: JWT signing key.
- `REFRESH_COOKIE_NAME`: httpOnly refresh cookie name.
- `AICREDITS_API_KEY`, `AICREDITS_BASE_URL`: provider access.
- `LLM_MODEL`: chat model.
- `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`: embedding model and vector size.
- `STORAGE_PROVIDER=s3`, `S3_ENDPOINT_URL=https://s3.filebase.io`, `S3_BUCKET`,
  `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`: Filebase upload staging.
- `MAX_UPLOAD_BYTES`: API upload cap, default 25 MB.
- `INGESTION_STALE_AFTER_MINUTES`: stale running job threshold.
- `CORS_ORIGINS`: allowed frontend origins.

## Adding A Source

1. Create `apps/api/app/features/sources/<name>/source.py`.
2. Implement `BaseSource.load`, `extract_text`, and `metadata`.
3. Add the source to `features/sources/catalog.py`.
4. Wire detection/dispatch in `DocumentService`.
5. Keep ingestion work in the worker path; API routes should create a DB job
   and enqueue it.

## Adding A Provider

1. Implement `EmbeddingProvider` or `LLMProvider`.
2. Register it in the matching `factory.py`.
3. Select it with `EMBEDDING_PROVIDER` or `LLM_PROVIDER`.
4. If embedding dimensions change, create a new migration and re-ingest data.

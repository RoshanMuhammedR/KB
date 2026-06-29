# Setup

## Requirements

- Python 3.12+
- PostgreSQL with the `pgvector` extension
- Redis for ingestion queue dispatch
- MEGA account and `megacmd`, if enabling raw source storage

## Install

```bash
pnpm install
cp .env.example .env
pnpm run setup
```

Edit `.env` with your local database URL, JWT secret, AICredits key, model
names, and optional MEGA credentials.

## Database

Create the database and enable migrations:

```bash
pnpm run db:init
```

`db:init` creates the configured local database if it is missing, then runs
Alembic. The first migration runs `CREATE EXTENSION IF NOT EXISTS vector`.

## Run

```bash
pnpm run dev
```

The API runs at `http://127.0.0.1:8000/api`.
The web app runs at `http://127.0.0.1:3000`.
The local worker consumes ingestion jobs from Redis at `REDIS_URL`.

## pnpm Commands

```bash
pnpm run dev
pnpm run test
pnpm run build
pnpm run start
pnpm run redis:dev
pnpm run worker:dev
pnpm run queue:inspect
pnpm run queue:enqueue-pending
pnpm run db:init
pnpm run db:migrate
pnpm run db:migration -- -m "add table"
pnpm run db:current
pnpm run db:sql
pnpm run db:vector:install
```

These commands wrap Python, pip, Uvicorn, Celery, Flower, Redis dev startup, pytest,
and Alembic so day-to-day work stays on pnpm from the repo root.

## Example Requests

```bash
curl -X POST http://127.0.0.1:8000/api/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"password123"}'
```

```bash
curl -X POST http://127.0.0.1:8000/api/sources/youtube \
  -H "Authorization: Bearer <access-token>" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://www.youtube.com/watch?v=VIDEO_ID"}'
```

New ingestion should usually use the background job endpoints:

```bash
curl -X POST http://127.0.0.1:8000/api/sources/url \
  -H "Authorization: Bearer <access-token>" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://github.com/owner/repo","source_type":"github"}'
```

The API stores a row in `ingestion_jobs`, enqueues the job into Redis, and the
Celery worker updates the row as it runs.

```bash
curl -X POST http://127.0.0.1:8000/api/sources/file \
  -H "Authorization: Bearer <access-token>" \
  -F "file=@notes.md"
```

```bash
curl -X POST http://127.0.0.1:8000/api/retrieval \
  -H "Authorization: Bearer <access-token>" \
  -H "Content-Type: application/json" \
  -d '{"query":"What is this video about?","limit":5}'
```

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
  -H "Authorization: Bearer <access-token>" \
  -H "Content-Type: application/json" \
  -d '{"message":"Summarize the key ideas"}'
```

## Environment Variables

- `DATABASE_URL`: async SQLAlchemy database URL.
- `REDIS_URL`: Redis broker/result URL for Celery ingestion jobs.
- `INGESTION_QUEUE_NAME`: Celery queue name, defaults to `ingestion`.
- `FLOWER_PORT`: local Flower dashboard port, defaults to `5555`.
- `FLOWER_UNAUTHENTICATED_API`: set to `true` for local Flower without auth.
- `JWT_SECRET_KEY`: signing key for access and refresh JWTs.
- `AICREDITS_API_KEY`: backend-only API key.
- `AICREDITS_BASE_URL`: defaults to `https://api.aicredits.in/v1`.
- `LLM_MODEL`: chat model name.
- `EMBEDDING_MODEL`: embedding model name.
- `EMBEDDING_DIMENSIONS`: pgvector dimension used by migrations and models.
- `MEGA_EMAIL`, `MEGA_PASSWORD`, `MEGA_ROOT_FOLDER`: MEGA storage settings.

## MEGA Warning

MEGA uses zero-knowledge encryption. If you lose the credentials or encryption
material required by the account, stored files can be permanently unrecoverable.
Back them up outside this repository.

The backend uses a `megacmd`-based provider because MEGA is not S3-compatible
and unofficial Python SDK maintenance has been inconsistent. Use retry/backoff
carefully because MEGA can throttle automated traffic.

## Troubleshooting

- `type "vector" does not exist`: install pgvector for your PostgreSQL version,
  then rerun `pnpm run db:init`. On Homebrew Postgres, use
  `pnpm run db:vector:install`.
- async driver errors: confirm `DATABASE_URL` starts with
  `postgresql+asyncpg://` for the app.
- Alembic connection errors: migrations convert the URL to `postgresql+psycopg://`.
- JWT failures: make sure the same `JWT_SECRET_KEY` is used when issuing and
  verifying tokens.
- AICredits failures: check the model is available on your account and that the
  key is only configured on the backend.
- Jobs stay queued: confirm Redis and the worker are running with
  `pnpm run queue:inspect`.

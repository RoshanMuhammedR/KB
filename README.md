# RAG Knowledge Base

Turbo + pnpm monorepo for a RAG knowledge base with a FastAPI backend and a
Next.js frontend.

## Apps

- `apps/api` - FastAPI backend.
- `apps/web` - Next.js Saga frontend.
- `apps/worker` - Celery ingestion worker.
- `apps/redis` - local Redis dev helper.

## Quick Start

```bash
cp .env.example .env
pnpm install
pnpm run db:init
pnpm run dev
```

The API runs at `http://127.0.0.1:8000/api`.
The web app runs at `http://127.0.0.1:3000`.

## Commands

All project commands are exposed through pnpm from the repo root:

```bash
pnpm run dev              # local Redis + API + worker + web dev servers
pnpm run test             # backend unit tests
pnpm run build            # backend/worker compile check + frontend build
pnpm run start            # production-style Redis + API + worker + web processes
pnpm run queue:inspect    # print Celery Redis queue keys/counts
pnpm run queue:ui         # run Flower at http://127.0.0.1:5555
pnpm run queue:enqueue-pending # re-enqueue queued DB jobs
pnpm run db:init          # create local DB if needed, then migrate
pnpm run db:migrate       # run Alembic migrations
pnpm run db:migration -- -m "message"  # create an Alembic migration
pnpm run db:current       # show current DB revision
pnpm run db:sql           # print migration SQL without connecting
pnpm run db:vector:install # install pgvector for Homebrew Postgres
```

## Hosting

Use the repo root as the deploy root.

```bash
pnpm install
pnpm run build
pnpm run start
```

Set `PORT`, `DATABASE_URL`, `REDIS_URL`, `JWT_SECRET_KEY`,
`AICREDITS_API_KEY`, Filebase S3 credentials, and the other variables from
`.env.example` in the hosting provider.

For deploy migrations, run `pnpm run db:migrate` as the release/pre-start
command if your host supports one.

Run API, web, worker, Redis, and Postgres as separate services in production.
Postgres remains the source of truth for job state; Redis is used for queue
dispatch.
Uploads are staged in Filebase through the S3-compatible endpoint
`https://s3.filebase.io`, so the API and worker do not need a shared local
filesystem.
For production Flower access, put authentication in front of it or configure
Flower auth instead of leaving `FLOWER_UNAUTHENTICATED_API=true`.

## Active Sources

- YouTube URLs
- Public GitHub repository URLs
- PDF uploads
- `.txt`, `.md`, and `.markdown` uploads

Website, Notion, Google Docs, audio, and other file formats are visible in the
frontend as coming-soon source types.

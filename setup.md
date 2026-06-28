# Setup

## Requirements

- Python 3.12+
- PostgreSQL with the `pgvector` extension
- MEGA account and `megacmd`, if enabling raw source storage

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with your local database URL, JWT secret, AICredits key, model
names, and optional MEGA credentials.

## Database

Create the database and enable migrations:

```bash
createdb kb_db
cd apps/api
alembic upgrade head
```

The first migration runs `CREATE EXTENSION IF NOT EXISTS vector`.

## Run

```bash
cd apps/api
uvicorn app.main:app --reload
```

The API runs at `http://127.0.0.1:8000/api/v1`.

## Example Requests

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"password123"}'
```

```bash
curl -X POST http://127.0.0.1:8000/api/v1/sources/youtube \
  -H "Authorization: Bearer <access-token>" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://www.youtube.com/watch?v=VIDEO_ID"}'
```

```bash
curl -X POST http://127.0.0.1:8000/api/v1/retrieval \
  -H "Authorization: Bearer <access-token>" \
  -H "Content-Type: application/json" \
  -d '{"query":"What is this video about?","limit":5}'
```

```bash
curl -X POST http://127.0.0.1:8000/api/v1/chat \
  -H "Authorization: Bearer <access-token>" \
  -H "Content-Type: application/json" \
  -d '{"message":"Summarize the key ideas"}'
```

## Environment Variables

- `DATABASE_URL`: async SQLAlchemy database URL.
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
  then rerun `alembic upgrade head`.
- async driver errors: confirm `DATABASE_URL` starts with
  `postgresql+asyncpg://` for the app.
- Alembic connection errors: migrations convert the URL to `postgresql+psycopg://`.
- JWT failures: make sure the same `JWT_SECRET_KEY` is used when issuing and
  verifying tokens.
- AICredits failures: check the model is available on your account and that the
  key is only configured on the backend.


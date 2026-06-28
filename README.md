# RAG Knowledge Base

Monorepo for a backend-first RAG knowledge base.

## Apps

- `apps/api` - FastAPI backend.
- `apps/web` - reserved for a future Next.js frontend.

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
cd apps/api
alembic upgrade head
uvicorn app.main:app --reload
```


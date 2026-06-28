# Architecture

## Monorepo Layout

```text
apps/
  api/      FastAPI backend
  web/      reserved for a future Next.js app
docs/       future cross-app docs
```

The backend is feature-oriented under `apps/api/app/features` so future sources
like PDF, Notion, GitHub, and Google Docs can be added as source adapters
without rewriting ingestion, retrieval, or API routing.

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

## Ingestion Pipeline

```mermaid
flowchart TD
  User["POST /sources/youtube"] --> Source["YouTubeSource"]
  Source --> Transcript["LangChain YouTube loader boundary"]
  Transcript --> Chunker["TokenChunker"]
  Chunker --> Embed["EmbeddingProvider"]
  Embed --> Store["documents + chunks tables"]
```

LangChain is only used at the YouTube transcript boundary. Raw LangChain
documents are converted into `RawDocument` immediately.

## Retrieval Pipeline

```mermaid
flowchart TD
  Query --> Embed["EmbeddingProvider.embed"]
  Embed --> Pgvector["pgvector cosine search"]
  Pgvector --> Rank["distance_to_score"]
  Rank --> Response["Retrieved chunks"]
```

The embedding model and vector dimensions are environment-driven. The initial
migration uses `1536`, matching `text-embedding-3-small`.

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

## Adding A Source

1. Create `apps/api/app/features/sources/<name>/source.py`.
2. Implement `BaseSource.load`, `extract_text`, and `metadata`.
3. Add an API route or service method that calls the same ingestion pipeline.

## Adding A Provider

1. Implement `EmbeddingProvider` or `LLMProvider`.
2. Register it in the matching `factory.py`.
3. Select it with `EMBEDDING_PROVIDER` or `LLM_PROVIDER`.
4. If embedding dimensions change, create a new migration and re-ingest data.


from sqlalchemy.ext.asyncio import AsyncSession

from app.features.embeddings.base import EmbeddingProvider
from app.features.embeddings.factory import get_embedding_provider
from app.features.retrieval.ranking import distance_to_score
from app.features.retrieval.schemas import RetrievedChunk, RetrievalResponse
from app.models.user import User
from app.repositories.chunk_repository import ChunkRepository


class RetrievalService:
    def __init__(
        self,
        db: AsyncSession,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        self.embedding_provider = embedding_provider or get_embedding_provider()
        self.chunks = ChunkRepository(db)

    async def retrieve(self, user: User, query: str, limit: int = 5) -> RetrievalResponse:
        embeddings = await self.embedding_provider.embed([query])
        rows = await self.chunks.similarity_search(user.id, embeddings[0], limit=limit)
        return RetrievalResponse(
            query=query,
            results=[
                RetrievedChunk(
                    chunk_id=str(chunk.id),
                    document_id=str(chunk.document_id),
                    content=chunk.content,
                    score=distance_to_score(distance),
                    metadata=chunk.chunk_metadata,
                )
                for chunk, distance in rows
            ],
        )


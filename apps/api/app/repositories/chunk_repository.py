import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk
from app.models.document import Document


class ChunkRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def bulk_create(
        self,
        document_id: uuid.UUID,
        chunks: list[tuple[str, int, int, list[float], dict[str, Any]]],
    ) -> list[Chunk]:
        rows = [
            Chunk(
                document_id=document_id,
                content=content,
                chunk_index=chunk_index,
                token_count=token_count,
                embedding=embedding,
                chunk_metadata=metadata,
            )
            for content, chunk_index, token_count, embedding, metadata in chunks
        ]
        self.db.add_all(rows)
        await self.db.flush()
        return rows

    async def delete_for_document(self, document_id: uuid.UUID) -> None:
        rows = await self.db.execute(select(Chunk).where(Chunk.document_id == document_id))
        for chunk in rows.scalars().all():
            await self.db.delete(chunk)
        await self.db.flush()

    async def similarity_search(
        self,
        user_id: uuid.UUID,
        query_embedding: list[float],
        limit: int = 5,
    ) -> list[tuple[Chunk, float]]:
        distance = Chunk.embedding.cosine_distance(query_embedding).label("distance")
        result = await self.db.execute(
            select(Chunk, distance)
            .join(Document, Document.id == Chunk.document_id)
            .where(Document.user_id == user_id)
            .order_by(distance)
            .limit(limit)
        )
        return [(row[0], float(row[1])) for row in result.all()]

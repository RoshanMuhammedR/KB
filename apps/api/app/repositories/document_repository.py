import uuid

from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.chunk import Chunk
from app.models.document import Document
from app.models.source import Source, SourceStatus, SourceType


class DocumentRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_source(self, user_id: uuid.UUID, source_type: SourceType, identifier: str) -> Source:
        source = Source(user_id=user_id, type=source_type, identifier=identifier)
        self.db.add(source)
        await self.db.flush()
        return source

    async def set_source_status(self, source: Source, status: SourceStatus) -> None:
        source.status = status
        await self.db.flush()

    async def create_document(
        self,
        source_id: uuid.UUID,
        user_id: uuid.UUID,
        title: str,
        raw_text_length: int,
        mega_path: str | None = None,
        chunk_count: int = 0,
        metadata: dict[str, Any] | None = None,
    ) -> Document:
        document = Document(
            source_id=source_id,
            user_id=user_id,
            title=title,
            raw_text_length=raw_text_length,
            mega_path=mega_path,
            chunk_count=chunk_count,
            document_metadata=metadata or {},
        )
        self.db.add(document)
        await self.db.flush()
        return document

    async def list_for_user(
        self, user_id: uuid.UUID, limit: int = 50, offset: int = 0
    ) -> tuple[list[Document], int]:
        total_result = await self.db.execute(
            select(func.count(Document.id)).where(Document.user_id == user_id)
        )
        result = await self.db.execute(
            select(Document)
            .options(selectinload(Document.source))
            .where(Document.user_id == user_id)
            .order_by(Document.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all()), int(total_result.scalar_one())

    async def update_chunk_count(self, document: Document) -> None:
        result = await self.db.execute(
            select(func.count(Chunk.id)).where(Chunk.document_id == document.id)
        )
        document.chunk_count = int(result.scalar_one())
        await self.db.flush()

    async def get_for_user(self, document_id: uuid.UUID, user_id: uuid.UUID) -> Document | None:
        result = await self.db.execute(
            select(Document)
            .options(selectinload(Document.source))
            .where(Document.id == document_id, Document.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def delete_for_user(self, document_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        result = await self.db.execute(
            delete(Document).where(Document.id == document_id, Document.user_id == user_id)
        )
        return bool(result.rowcount)

    async def delete_source_for_user(self, source_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        result = await self.db.execute(
            delete(Source).where(Source.id == source_id, Source.user_id == user_id)
        )
        return bool(result.rowcount)

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.features.chunking.chunker import TokenChunker
from app.features.embeddings.base import EmbeddingProvider
from app.features.embeddings.factory import get_embedding_provider
from app.features.ingestion.schemas import IngestResponse
from app.features.sources.youtube.source import YouTubeSource
from app.models.source import SourceStatus, SourceType
from app.models.user import User
from app.repositories.chunk_repository import ChunkRepository
from app.repositories.document_repository import DocumentRepository


class DocumentService:
    def __init__(
        self,
        db: AsyncSession,
        embedding_provider: EmbeddingProvider | None = None,
        chunker: TokenChunker | None = None,
    ) -> None:
        self.db = db
        self.documents = DocumentRepository(db)
        self.chunks = ChunkRepository(db)
        self.embedding_provider = embedding_provider or get_embedding_provider()
        self.chunker = chunker or TokenChunker()

    async def ingest_youtube(self, user: User, url: str) -> IngestResponse:
        source = await self.documents.create_source(user.id, SourceType.youtube, url)
        await self.documents.set_source_status(source, SourceStatus.processing)

        youtube = YouTubeSource()
        raw = await youtube.load(url)
        text = youtube.extract_text(raw)
        metadata = youtube.metadata(raw)

        document = await self.documents.create_document(
            source_id=source.id,
            user_id=user.id,
            title=metadata.title,
            raw_text_length=len(text),
            mega_path=None,
        )

        text_chunks = self.chunker.split(text)
        embeddings = await self.embedding_provider.embed([chunk.content for chunk in text_chunks])
        rows = [
            (
                chunk.content,
                chunk.chunk_index,
                chunk.token_count,
                embeddings[index],
                {**chunk.metadata, **metadata.metadata},
            )
            for index, chunk in enumerate(text_chunks)
        ]
        await self.chunks.bulk_create(document.id, rows)
        await self.documents.set_source_status(source, SourceStatus.done)
        await self.db.commit()

        return IngestResponse(
            source_id=str(source.id),
            document_id=str(document.id),
            chunks_created=len(rows),
            status=SourceStatus.done.value,
        )

    async def list_documents(self, user_id: uuid.UUID) -> list[dict[str, object]]:
        documents = await self.documents.list_for_user(user_id)
        return [
            {
                "id": str(document.id),
                "source_id": str(document.source_id),
                "title": document.title,
                "mega_path": document.mega_path,
                "raw_text_length": document.raw_text_length,
                "created_at": document.created_at,
            }
            for document in documents
        ]


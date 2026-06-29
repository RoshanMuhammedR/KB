import uuid
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import ROOT_DIR
from app.core.exceptions import NotFoundError, ValidationError
from app.features.chunking.chunker import TokenChunker
from app.features.embeddings.base import EmbeddingProvider
from app.features.embeddings.factory import get_embedding_provider
from app.features.ingestion.schemas import DocumentResponse, IngestResponse, JobResponse
from app.features.sources.github.source import GitHubSource
from app.features.sources.local_file.source import LocalFileSource
from app.features.sources.pdf.source import PdfSource
from app.features.sources.youtube.source import YouTubeSource
from app.models.ingestion_job import IngestionJob, IngestionJobStatus
from app.models.source import Source, SourceStatus, SourceType
from app.models.user import User
from app.repositories.chunk_repository import ChunkRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.job_repository import JobRepository


UPLOAD_DIR = ROOT_DIR / "apps" / "api" / "uploads"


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
        self.jobs = JobRepository(db)
        self.embedding_provider = embedding_provider or get_embedding_provider()
        self.chunker = chunker or TokenChunker()

    async def create_url_job(self, user: User, url: str, source_type: SourceType | None = None) -> JobResponse:
        resolved_type = source_type or self._detect_url_source_type(url)
        if resolved_type not in {SourceType.youtube, SourceType.github}:
            raise ValidationError("Only YouTube and GitHub URL ingestion are active")
        job = await self.jobs.create(user.id, resolved_type, "url", url)
        await self.db.commit()
        await self.db.refresh(job)
        return self.serialize_job(job)

    async def create_file_job(self, user: User, filename: str, content: bytes) -> JobResponse:
        source_type = self._detect_file_source_type(filename)
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        extension = Path(filename).suffix.lower()
        temp_name = f"{uuid.uuid4()}{extension}"
        path = UPLOAD_DIR / temp_name
        path.write_bytes(content)
        job = await self.jobs.create(
            user.id,
            source_type,
            "file",
            filename,
            metadata={"stored_path": str(path), "filename": filename},
        )
        await self.db.commit()
        await self.db.refresh(job)
        return self.serialize_job(job)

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
                        {
                            **chunk.metadata,
                            **metadata.metadata,
                            "source_type": metadata.source_type,
                            "source_title": metadata.title,
                        },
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

    async def list_documents(self, user_id: uuid.UUID) -> list[DocumentResponse]:
        documents = await self.documents.list_for_user(user_id)
        return [self.serialize_document(document) for document in documents]

    async def delete_document(self, user_id: uuid.UUID, document_id: uuid.UUID) -> None:
        deleted = await self.documents.delete_for_user(document_id, user_id)
        if not deleted:
            raise NotFoundError("Document not found")
        await self.db.commit()

    def serialize_job(self, job: IngestionJob) -> JobResponse:
        return JobResponse(
            id=str(job.id),
            source_id=str(job.source_id) if job.source_id else None,
            document_id=str(job.document_id) if job.document_id else None,
            source_type=job.source_type.value,
            source_kind=job.source_kind,
            source_value=job.source_value,
            status=job.status.value,
            step=job.step,
            progress=job.progress,
            error=job.error,
            metadata=job.job_metadata,
            created_at=job.created_at,
            started_at=job.started_at,
            completed_at=job.completed_at,
        )

    def serialize_document(self, document) -> DocumentResponse:
        source = document.source
        return DocumentResponse(
            id=str(document.id),
            source_id=str(document.source_id),
            source_type=source.type.value if source else "unknown",
            source_value=source.identifier if source else "",
            title=document.title,
            status=source.status.value if source else "done",
            mega_path=document.mega_path,
            raw_text_length=document.raw_text_length,
            chunk_count=document.chunk_count,
            metadata=document.document_metadata,
            created_at=document.created_at,
        )

    def _detect_url_source_type(self, url: str) -> SourceType:
        lower = url.lower()
        if "youtube.com" in lower or "youtu.be" in lower:
            return SourceType.youtube
        if "github.com" in lower:
            return SourceType.github
        raise ValidationError("Only YouTube and GitHub URLs are supported")

    def _detect_file_source_type(self, filename: str) -> SourceType:
        suffix = Path(filename).suffix.lower()
        if suffix == ".pdf":
            return SourceType.pdf
        if suffix in {".txt", ".md", ".markdown"}:
            return SourceType.local_file
        raise ValidationError("Only PDF, .txt, and .md files are supported")

    def _source_for_job(self, job: IngestionJob):
        if job.source_type == SourceType.youtube:
            return YouTubeSource(), job.source_value
        if job.source_type == SourceType.github:
            return GitHubSource(), job.source_value
        if job.source_type == SourceType.pdf:
            return PdfSource(), str(job.job_metadata.get("stored_path", ""))
        if job.source_type == SourceType.local_file:
            return LocalFileSource(), str(job.job_metadata.get("stored_path", ""))
        raise ValidationError(f"Unsupported source type: {job.source_type.value}")

    async def process_job(self, job_id: uuid.UUID) -> None:
        job = await self.jobs.get(job_id)
        if job is None or job.status not in {IngestionJobStatus.queued, IngestionJobStatus.failed}:
            return
        try:
            await self.jobs.mark_running(job, "Loading source", 10)
            await self.db.commit()

            source_adapter, identifier = self._source_for_job(job)
            source = await self.documents.create_source(job.user_id, job.source_type, job.source_value)
            job.source_id = source.id
            await self.documents.set_source_status(source, SourceStatus.processing)
            await self.jobs.update_progress(job, "Extracting text", 25)
            await self.db.commit()

            raw = await source_adapter.load(identifier)
            text = source_adapter.extract_text(raw)
            metadata = source_adapter.metadata(raw)
            if not text.strip():
                raise ValidationError("Source did not contain extractable text")

            await self.jobs.update_progress(job, "Chunking", 45)
            document = await self.documents.create_document(
                source_id=source.id,
                user_id=job.user_id,
                title=metadata.title,
                raw_text_length=len(text),
                mega_path=None,
                metadata=metadata.metadata,
            )
            job.document_id = document.id
            text_chunks = self.chunker.split(text)
            if not text_chunks:
                raise ValidationError("Source did not produce any chunks")
            await self.db.commit()

            await self.jobs.update_progress(job, "Embedding chunks", 65)
            await self.db.commit()
            embeddings = await self.embedding_provider.embed([chunk.content for chunk in text_chunks])
            rows = [
                (
                    chunk.content,
                    chunk.chunk_index,
                    chunk.token_count,
                    embeddings[index],
                    {
                        **chunk.metadata,
                        **metadata.metadata,
                        "source_type": metadata.source_type,
                        "source_title": metadata.title,
                    },
                )
                for index, chunk in enumerate(text_chunks)
            ]
            await self.chunks.bulk_create(document.id, rows)
            await self.documents.update_chunk_count(document)
            await self.documents.set_source_status(source, SourceStatus.done)
            await self.jobs.mark_completed(job)
            await self.db.commit()
        except Exception as exc:
            await self.db.rollback()
            job = await self.jobs.get(job_id)
            if job is not None:
                if job.source_id:
                    source = await self.db.get(Source, job.source_id)
                    if source:
                        await self.documents.set_source_status(source, SourceStatus.failed)
                await self.jobs.mark_failed(job, str(exc))
                await self.db.commit()

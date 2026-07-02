import uuid
import logging
import re
import tempfile
import time
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.features.chunking.chunker import TokenChunker
from app.features.embeddings.base import EmbeddingProvider
from app.features.embeddings.factory import get_embedding_provider
from app.features.ingestion.schemas import DocumentResponse, IngestResponse, JobResponse
from app.features.sources.github.source import GitHubSource
from app.features.sources.local_file.source import LocalFileSource
from app.features.sources.pdf.source import PdfSource
from app.features.sources.youtube.source import YouTubeSource
from app.features.storage.factory import get_object_storage
from app.models.ingestion_job import IngestionJob, IngestionJobStatus
from app.models.source import Source, SourceStatus, SourceType
from app.models.user import User
from app.repositories.chunk_repository import ChunkRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.job_repository import JobRepository


LOGGER = logging.getLogger("kb.ingestion")
SUPPORTED_UPLOAD_TYPES = {
    SourceType.pdf: {"application/pdf", "application/octet-stream"},
    SourceType.local_file: {
        "text/plain",
        "text/markdown",
        "text/x-markdown",
        "application/octet-stream",
    },
}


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

    async def create_file_job(
        self,
        user: User,
        filename: str,
        content: bytes,
        content_type: str | None = None,
    ) -> JobResponse:
        safe_filename = self._safe_filename(filename)
        source_type = self._detect_file_source_type(filename)
        self._validate_upload(source_type, safe_filename, content, content_type)
        extension = Path(safe_filename).suffix.lower()
        storage_key = f"uploads/{user.id}/{uuid.uuid4()}{extension}"
        await get_object_storage().upload_bytes(storage_key, content, content_type)
        job = await self.jobs.create(
            user.id,
            source_type,
            "file",
            safe_filename,
            metadata={
                "storage_key": storage_key,
                "storage_provider": settings.storage_provider,
                "filename": safe_filename,
                "content_type": content_type,
                "size_bytes": len(content),
            },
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

    async def list_documents(
        self, user_id: uuid.UUID, limit: int = 50, offset: int = 0
    ) -> tuple[list[DocumentResponse], int]:
        documents, total = await self.documents.list_for_user(user_id, limit=limit, offset=offset)
        return [self.serialize_document(document) for document in documents], total

    async def delete_document(self, user_id: uuid.UUID, document_id: uuid.UUID) -> None:
        document = await self.documents.get_for_user(document_id, user_id)
        if not document:
            raise NotFoundError("Document not found")
        await self._delete_upload_for_metadata(document.document_metadata)
        source_id = document.source_id
        deleted = await self.documents.delete_for_user(document_id, user_id)
        if deleted and source_id:
            await self.documents.delete_source_for_user(source_id, user_id)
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
            return PdfSource(), ""
        if job.source_type == SourceType.local_file:
            return LocalFileSource(), ""
        raise ValidationError(f"Unsupported source type: {job.source_type.value}")

    async def process_job(self, job_id: uuid.UUID) -> None:
        job = await self.jobs.get(job_id)
        if job is None or job.status not in {IngestionJobStatus.queued, IngestionJobStatus.failed}:
            return
        temp_path: Path | None = None
        started = time.perf_counter()
        try:
            LOGGER.info("job_started job_id=%s source_type=%s", job.id, job.source_type.value)
            await self.jobs.mark_running(job, "Loading source", 10)
            await self.db.commit()

            source_adapter, identifier = self._source_for_job(job)
            if job.source_kind == "file":
                temp_path = await self._materialize_upload(job)
                identifier = str(temp_path)
            source = await self.documents.create_source(job.user_id, job.source_type, job.source_value)
            job.source_id = source.id
            await self.documents.set_source_status(source, SourceStatus.processing)
            await self.jobs.update_progress(job, "Extracting text", 25)
            self._record_metric(job, "source_created_ms", started)
            await self.db.commit()

            load_started = time.perf_counter()
            raw = await source_adapter.load(identifier)
            text = source_adapter.extract_text(raw)
            metadata = source_adapter.metadata(raw)
            if not text.strip():
                raise ValidationError("Source did not contain extractable text")
            self._record_metric(job, "load_extract_ms", load_started)

            chunk_started = time.perf_counter()
            await self.jobs.update_progress(job, "Chunking", 45)
            document = await self.documents.create_document(
                source_id=source.id,
                user_id=job.user_id,
                title=metadata.title,
                raw_text_length=len(text),
                mega_path=None,
                metadata=self._document_metadata(job, metadata.metadata),
            )
            job.document_id = document.id
            text_chunks = self.chunker.split(text)
            if not text_chunks:
                raise ValidationError("Source did not produce any chunks")
            self._record_metric(job, "chunk_ms", chunk_started, {"chunk_count": len(text_chunks)})
            await self.db.commit()

            embed_started = time.perf_counter()
            await self.jobs.update_progress(job, "Embedding chunks", 65)
            await self.db.commit()
            embeddings = await self.embedding_provider.embed([chunk.content for chunk in text_chunks])
            self._record_metric(job, "embed_ms", embed_started)
            store_started = time.perf_counter()
            rows = [
                (
                    chunk.content,
                    chunk.chunk_index,
                    chunk.token_count,
                    embeddings[index],
                    {
                        **chunk.metadata,
                        **metadata.metadata,
                        **self._chunk_locator_metadata(chunk.content, metadata.metadata),
                        "source_type": metadata.source_type,
                        "source_title": metadata.title,
                    },
                )
                for index, chunk in enumerate(text_chunks)
            ]
            await self.chunks.bulk_create(document.id, rows)
            await self.documents.update_chunk_count(document)
            await self.documents.set_source_status(source, SourceStatus.done)
            self._record_metric(job, "store_ms", store_started)
            self._record_metric(job, "total_ms", started)
            await self.jobs.mark_completed(job)
            await self.db.commit()
            if job.source_kind == "file":
                await self._delete_upload_for_metadata(job.job_metadata)
                job.job_metadata = {**job.job_metadata, "storage_deleted": True}
                await self.db.commit()
            LOGGER.info(
                "job_completed job_id=%s document_id=%s source_type=%s chunks=%s",
                job.id,
                job.document_id,
                job.source_type.value,
                len(rows),
            )
        except Exception as exc:
            LOGGER.exception("job_failed job_id=%s source_type=%s", job.id, job.source_type.value)
            await self.db.rollback()
            job = await self.jobs.get(job_id)
            if job is not None:
                if job.source_id:
                    source = await self.db.get(Source, job.source_id)
                    if source:
                        await self.documents.set_source_status(source, SourceStatus.failed)
                await self.jobs.mark_failed(job, str(exc))
                self._record_metric(job, "total_ms", started)
                await self.db.commit()
        finally:
            if temp_path:
                temp_path.unlink(missing_ok=True)

    async def cleanup_job_artifacts_for_retry(self, job: IngestionJob) -> None:
        if job.document_id:
            await self.documents.delete_for_user(job.document_id, job.user_id)
            job.document_id = None
        if job.source_id:
            await self.documents.delete_source_for_user(job.source_id, job.user_id)
            job.source_id = None
        job.job_metadata = {
            **job.job_metadata,
            "retry_cleanup_at": time.time(),
        }
        await self.db.flush()

    async def _materialize_upload(self, job: IngestionJob) -> Path:
        storage_key = str(job.job_metadata.get("storage_key") or "")
        if not storage_key:
            raise ValidationError("Uploaded file is missing from object storage metadata")
        content = await get_object_storage().download_bytes(storage_key)
        suffix = Path(str(job.job_metadata.get("filename") or job.source_value)).suffix.lower()
        with tempfile.NamedTemporaryFile("wb", suffix=suffix, delete=False) as file:
            file.write(content)
            return Path(file.name)

    async def _delete_upload_for_metadata(self, metadata: dict[str, object]) -> None:
        storage_key = str(metadata.get("storage_key") or metadata.get("upload_storage_key") or "")
        if storage_key:
            await get_object_storage().delete(storage_key)

    def _document_metadata(self, job: IngestionJob, source_metadata: dict[str, object]) -> dict[str, object]:
        metadata = dict(source_metadata)
        if job.source_kind == "file":
            metadata.update(
                {
                    "upload_storage_key": job.job_metadata.get("storage_key"),
                    "upload_filename": job.job_metadata.get("filename"),
                    "upload_content_type": job.job_metadata.get("content_type"),
                    "upload_size_bytes": job.job_metadata.get("size_bytes"),
                }
            )
        return metadata

    def _record_metric(
        self,
        job: IngestionJob,
        key: str,
        started: float,
        extra: dict[str, object] | None = None,
    ) -> None:
        metrics = dict(job.job_metadata.get("metrics") or {})
        metrics[key] = round((time.perf_counter() - started) * 1000, 2)
        if extra:
            metrics.update(extra)
        job.job_metadata = {**job.job_metadata, "metrics": metrics}

    def _chunk_locator_metadata(
        self, content: str, source_metadata: dict[str, object]
    ) -> dict[str, object]:
        page_match = re.search(r"\[page\s+(\d+)\]", content, flags=re.IGNORECASE)
        if page_match:
            return {"page": int(page_match.group(1))}
        file_match = re.search(r"^#\s+(.+)$", content, flags=re.MULTILINE)
        if file_match and source_metadata.get("repo"):
            return {"file_path": file_match.group(1).strip()}
        return {}

    def _safe_filename(self, filename: str) -> str:
        name = Path(filename or "upload").name.strip() or "upload"
        return re.sub(r"[^A-Za-z0-9._ -]", "_", name)[:180]

    def _validate_upload(
        self,
        source_type: SourceType,
        filename: str,
        content: bytes,
        content_type: str | None,
    ) -> None:
        if len(content) > settings.max_upload_bytes:
            raise ValidationError("Uploaded file is too large")
        expected_types = SUPPORTED_UPLOAD_TYPES[source_type]
        if content_type and content_type.lower() not in expected_types:
            raise ValidationError("Uploaded file content type is not supported")
        if source_type == SourceType.pdf and not content.startswith(b"%PDF"):
            raise ValidationError("Uploaded PDF does not look like a valid PDF")

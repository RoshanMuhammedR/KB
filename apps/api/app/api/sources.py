from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ValidationError
from app.config.settings import settings
from app.db.deps import get_db
from app.features.auth.dependencies import get_current_user
from app.features.ingestion.schemas import (
    IngestResponse,
    IngestYouTubeRequest,
    JobResponse,
    SourceUrlIngestRequest,
)
from app.features.sources.catalog import SOURCE_CATALOG, SourceTypeInfo
from app.models.source import SourceType
from app.models.user import User
from app.schemas.common import DataResponse
from app.services.document_service import DocumentService
from app.services.job_dispatcher import dispatch_ingestion_job


router = APIRouter(prefix="/sources", tags=["sources"])


async def read_limited_upload(file: UploadFile) -> bytes:
    content = bytearray()
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        content.extend(chunk)
        if len(content) > settings.max_upload_bytes:
            raise ValidationError("Uploaded file is too large")
    return bytes(content)


@router.get("/types", response_model=DataResponse[list[SourceTypeInfo]])
async def source_types(_: User = Depends(get_current_user)) -> DataResponse[list[SourceTypeInfo]]:
    return DataResponse(data=SOURCE_CATALOG)


@router.post("/url", response_model=DataResponse[JobResponse])
async def ingest_url(
    payload: SourceUrlIngestRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[JobResponse]:
    try:
        source_type = SourceType(payload.source_type) if payload.source_type else None
    except ValueError as exc:
        raise ValidationError("Unsupported source type") from exc
    response = await DocumentService(db).create_url_job(user, str(payload.url), source_type)
    response = await dispatch_ingestion_job(db, user.id, response.id)
    return DataResponse(data=response)


@router.post("/file", response_model=DataResponse[JobResponse])
async def ingest_file(
    file: UploadFile = File(...),
    source_type: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[JobResponse]:
    if source_type and source_type not in {SourceType.pdf.value, SourceType.local_file.value}:
        raise ValidationError("Only PDF, .txt, and .md files are supported")
    content = await read_limited_upload(file)
    response = await DocumentService(db).create_file_job(
        user,
        file.filename or "upload",
        content,
        file.content_type,
    )
    response = await dispatch_ingestion_job(db, user.id, response.id)
    return DataResponse(data=response)


@router.post("/youtube", response_model=DataResponse[IngestResponse])
async def ingest_youtube(
    payload: IngestYouTubeRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[IngestResponse]:
    response = await DocumentService(db).ingest_youtube(user, str(payload.url))
    return DataResponse(data=response)

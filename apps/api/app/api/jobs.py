import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.db.deps import get_db
from app.features.auth.dependencies import get_current_user
from app.features.ingestion.schemas import JobResponse
from app.models.ingestion_job import IngestionJobStatus
from app.models.user import User
from app.repositories.job_repository import JobRepository
from app.config.settings import settings
from app.schemas.common import DataResponse, MessageResponse, PaginatedData
from app.services.document_service import DocumentService
from app.services.job_dispatcher import dispatch_ingestion_job


router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=DataResponse[PaginatedData[JobResponse]])
async def list_jobs(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[PaginatedData[JobResponse]]:
    jobs_repo = JobRepository(db)
    if await jobs_repo.mark_stale_running_failed(settings.ingestion_stale_after_minutes):
        await db.commit()
    service = DocumentService(db)
    jobs, total = await jobs_repo.list_for_user(user.id, limit=limit, offset=offset)
    return DataResponse(
        data=PaginatedData(
            items=[service.serialize_job(job) for job in jobs],
            total=total,
            limit=limit,
            offset=offset,
            has_more=offset + len(jobs) < total,
        )
    )


@router.delete("/completed", response_model=MessageResponse)
async def clear_completed(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await JobRepository(db).clear_completed(user.id)
    await db.commit()
    return MessageResponse(message="Completed jobs cleared")


@router.get("/{job_id}", response_model=DataResponse[JobResponse])
async def get_job(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[JobResponse]:
    job = await JobRepository(db).get_for_user(job_id, user.id)
    if not job:
        raise NotFoundError("Job not found")
    return DataResponse(data=DocumentService(db).serialize_job(job))


@router.post("/{job_id}/retry", response_model=DataResponse[JobResponse])
async def retry_job(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[JobResponse]:
    jobs = JobRepository(db)
    job = await jobs.get_for_user(job_id, user.id)
    if not job:
        raise NotFoundError("Job not found")
    if job.status not in {IngestionJobStatus.failed, IngestionJobStatus.cancelled}:
        raise ValidationError("Only failed or cancelled jobs can be retried")
    await DocumentService(db).cleanup_job_artifacts_for_retry(job)
    await jobs.reset(job)
    await db.commit()
    await db.refresh(job)
    response = await dispatch_ingestion_job(db, user.id, str(job.id))
    return DataResponse(data=response)


@router.delete("/{job_id}", response_model=MessageResponse)
async def cancel_job(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    jobs = JobRepository(db)
    job = await jobs.get_for_user(job_id, user.id)
    if not job:
        raise NotFoundError("Job not found")
    if job.status != IngestionJobStatus.queued:
        raise ValidationError("Only queued jobs can be cancelled")
    await jobs.delete_queued(job)
    await db.commit()
    return MessageResponse(message="Job cancelled")

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.features.ingestion.schemas import JobResponse
from app.queue.ingestion import enqueue_ingestion_job
from app.repositories.job_repository import JobRepository
from app.services.document_service import DocumentService


async def dispatch_ingestion_job(db: AsyncSession, user_id: uuid.UUID, job_id: str) -> JobResponse:
    jobs = JobRepository(db)
    job = await jobs.get_for_user(uuid.UUID(job_id), user_id)
    if job is None:
        raise ValueError("Job not found")
    try:
        enqueue_ingestion_job(str(job.id))
    except Exception as exc:
        await jobs.mark_failed(job, f"Queue unavailable: {exc}")
        await db.commit()
        await db.refresh(job)
    return DocumentService(db).serialize_job(job)

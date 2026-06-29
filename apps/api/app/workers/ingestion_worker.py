import asyncio
import uuid

from app.db.session import AsyncSessionLocal
from app.services.document_service import DocumentService
from app.workers.celery_app import celery_app


@celery_app.task(name="ingestion.process_job", max_retries=0)
def process_ingestion_job(job_id: str) -> None:
    asyncio.run(_process_ingestion_job(job_id))


async def _process_ingestion_job(job_id: str) -> None:
    async with AsyncSessionLocal() as db:
        await DocumentService(db).process_job(uuid.UUID(job_id))

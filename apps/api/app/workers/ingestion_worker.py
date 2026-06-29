import asyncio
import uuid

import dramatiq

from app.config.settings import settings
from app.db.session import AsyncSessionLocal
from app.queue.broker import redis_broker  # noqa: F401
from app.services.document_service import DocumentService


@dramatiq.actor(queue_name=settings.ingestion_queue_name, max_retries=0)
def process_ingestion_job(job_id: str) -> None:
    asyncio.run(_process_ingestion_job(job_id))


async def _process_ingestion_job(job_id: str) -> None:
    async with AsyncSessionLocal() as db:
        await DocumentService(db).process_job(uuid.UUID(job_id))

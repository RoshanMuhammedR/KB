import asyncio

from sqlalchemy import select

from app.config.settings import settings
from app.db.session import AsyncSessionLocal
from app.models.ingestion_job import IngestionJob, IngestionJobStatus
from app.queue.ingestion import enqueue_ingestion_job
from app.repositories.job_repository import JobRepository


async def main() -> None:
    async with AsyncSessionLocal() as db:
        stale_count = await JobRepository(db).mark_stale_running_failed(
            settings.ingestion_stale_after_minutes
        )
        if stale_count:
            await db.commit()
        result = await db.execute(
            select(IngestionJob.id)
            .where(IngestionJob.status == IngestionJobStatus.queued)
            .order_by(IngestionJob.created_at)
        )
        job_ids = [str(row[0]) for row in result.all()]

    for job_id in job_ids:
        enqueue_ingestion_job(job_id)

    print(f"Recovered {stale_count} stale running job(s)")
    print(f"Enqueued {len(job_ids)} queued ingestion job(s)")


if __name__ == "__main__":
    asyncio.run(main())

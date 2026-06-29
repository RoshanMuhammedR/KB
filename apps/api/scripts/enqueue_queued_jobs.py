import asyncio

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.ingestion_job import IngestionJob, IngestionJobStatus
from app.queue.ingestion import enqueue_ingestion_job


async def main() -> None:
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(IngestionJob.id)
            .where(IngestionJob.status == IngestionJobStatus.queued)
            .order_by(IngestionJob.created_at)
        )
        job_ids = [str(row[0]) for row in result.all()]

    for job_id in job_ids:
        enqueue_ingestion_job(job_id)

    print(f"Enqueued {len(job_ids)} queued ingestion job(s)")


if __name__ == "__main__":
    asyncio.run(main())

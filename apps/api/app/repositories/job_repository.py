import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ingestion_job import IngestionJob, IngestionJobStatus
from app.models.source import SourceType


class JobRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(
        self,
        user_id: uuid.UUID,
        source_type: SourceType,
        source_kind: str,
        source_value: str,
        metadata: dict[str, Any] | None = None,
    ) -> IngestionJob:
        job = IngestionJob(
            user_id=user_id,
            source_type=source_type,
            source_kind=source_kind,
            source_value=source_value,
            job_metadata=metadata or {},
        )
        self.db.add(job)
        await self.db.flush()
        return job

    async def get_for_user(self, job_id: uuid.UUID, user_id: uuid.UUID) -> IngestionJob | None:
        result = await self.db.execute(
            select(IngestionJob).where(IngestionJob.id == job_id, IngestionJob.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get(self, job_id: uuid.UUID) -> IngestionJob | None:
        return await self.db.get(IngestionJob, job_id)

    async def list_for_user(
        self, user_id: uuid.UUID, limit: int = 50, offset: int = 0
    ) -> tuple[list[IngestionJob], int]:
        total_result = await self.db.execute(
            select(func.count(IngestionJob.id)).where(IngestionJob.user_id == user_id)
        )
        result = await self.db.execute(
            select(IngestionJob)
            .where(IngestionJob.user_id == user_id)
            .order_by(IngestionJob.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all()), int(total_result.scalar_one())

    async def mark_running(self, job: IngestionJob, step: str, progress: int) -> None:
        job.status = IngestionJobStatus.running
        job.step = step
        job.progress = progress
        job.started_at = job.started_at or datetime.now(UTC)
        job.error = None
        await self.db.flush()

    async def update_progress(self, job: IngestionJob, step: str, progress: int) -> None:
        job.step = step
        job.progress = progress
        await self.db.flush()

    async def mark_completed(self, job: IngestionJob) -> None:
        job.status = IngestionJobStatus.completed
        job.step = "Ready"
        job.progress = 100
        job.completed_at = datetime.now(UTC)
        job.error = None
        await self.db.flush()

    async def mark_failed(self, job: IngestionJob, error: str) -> None:
        job.status = IngestionJobStatus.failed
        job.step = "Failed"
        job.error = error[:2000]
        job.completed_at = datetime.now(UTC)
        await self.db.flush()

    async def mark_stale_running_failed(self, older_than_minutes: int) -> int:
        cutoff = datetime.now(UTC) - timedelta(minutes=older_than_minutes)
        result = await self.db.execute(
            select(IngestionJob).where(
                IngestionJob.status == IngestionJobStatus.running,
                IngestionJob.updated_at < cutoff,
            )
        )
        jobs = list(result.scalars().all())
        for job in jobs:
            job.status = IngestionJobStatus.failed
            job.step = "Failed"
            job.error = "Job became stale while running. Please retry."
            job.completed_at = datetime.now(UTC)
        await self.db.flush()
        return len(jobs)

    async def reset(self, job: IngestionJob) -> None:
        job.status = IngestionJobStatus.queued
        job.step = "Waiting in queue"
        job.progress = 0
        job.error = None
        job.started_at = None
        job.completed_at = None
        await self.db.flush()

    async def delete_queued(self, job: IngestionJob) -> None:
        await self.db.delete(job)
        await self.db.flush()

    async def clear_completed(self, user_id: uuid.UUID) -> None:
        await self.db.execute(
            delete(IngestionJob).where(
                IngestionJob.user_id == user_id,
                IngestionJob.status == IngestionJobStatus.completed,
            )
        )
        await self.db.flush()

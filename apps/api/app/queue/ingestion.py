from app.workers.ingestion_worker import process_ingestion_job


def enqueue_ingestion_job(job_id: str) -> None:
    process_ingestion_job.delay(job_id)

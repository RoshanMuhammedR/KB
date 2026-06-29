from celery import Celery

from app.config.settings import settings


celery_app = Celery(
    "kb",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.ingestion_worker"],
)

celery_app.conf.update(
    accept_content=["json"],
    result_serializer="json",
    task_default_queue=settings.ingestion_queue_name,
    task_serializer="json",
    task_track_started=True,
    timezone="UTC",
    worker_prefetch_multiplier=1,
)

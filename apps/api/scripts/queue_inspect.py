from urllib.parse import urlparse

from redis import Redis

from app.config.settings import settings


def main() -> None:
    client = Redis.from_url(settings.redis_url, decode_responses=True)
    parsed = urlparse(settings.redis_url)
    print(f"Redis: {parsed.hostname or '127.0.0.1'}:{parsed.port or 6379}")

    queue_name = settings.ingestion_queue_name
    print(f"{queue_name} [list] {client.llen(queue_name)}")

    known_keys = [
        "unacked",
        "unacked_index",
        f"_kombu.binding.{queue_name}",
        "_kombu.binding.celery",
    ]
    celery_meta_keys = sorted(client.scan_iter("celery-task-meta-*"))
    keys = [key for key in known_keys if client.exists(key)] + celery_meta_keys
    if not keys:
        print("No Celery metadata keys found.")
        return

    for key in keys:
        key_type = client.type(key)
        if key_type == "list":
            count = client.llen(key)
        elif key_type == "zset":
            count = client.zcard(key)
        elif key_type == "set":
            count = client.scard(key)
        elif key_type == "hash":
            count = client.hlen(key)
        else:
            count = client.exists(key)
        print(f"{key} [{key_type}] {count}")


if __name__ == "__main__":
    main()

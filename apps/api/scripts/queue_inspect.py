from urllib.parse import urlparse

from redis import Redis

from app.config.settings import settings


def main() -> None:
    client = Redis.from_url(settings.redis_url, decode_responses=True)
    parsed = urlparse(settings.redis_url)
    print(f"Redis: {parsed.hostname or '127.0.0.1'}:{parsed.port or 6379}")
    keys = sorted(client.scan_iter("dramatiq:*"))
    if not keys:
        print("No Dramatiq queue keys found.")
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

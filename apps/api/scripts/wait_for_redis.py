import socket
import sys
import time
from urllib.parse import urlparse

from app.config.settings import settings


def main() -> None:
    parsed = urlparse(settings.redis_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 6379
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1):
                print(f"Redis is ready at {host}:{port}")
                return
        except OSError:
            time.sleep(1)
    print(f"Redis was not reachable at {host}:{port}", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()

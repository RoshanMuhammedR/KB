import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from urllib.parse import urlparse


def _redis_url() -> str:
    return os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")


def _is_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=1):
            return True
    except OSError:
        return False


def _sleep_until_stopped() -> None:
    stop = False

    def handle_stop(signum, frame) -> None:
        nonlocal stop
        stop = True

    signal.signal(signal.SIGINT, handle_stop)
    signal.signal(signal.SIGTERM, handle_stop)
    while not stop:
        time.sleep(1)


def main() -> None:
    parsed = urlparse(_redis_url())
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 6379
    if _is_open(host, port):
        print(f"Redis already running at {host}:{port}")
        _sleep_until_stopped()
        return

    if host not in {"127.0.0.1", "localhost", "::1"}:
        print(f"Redis is not reachable at {host}:{port}. Start Redis or check REDIS_URL.", file=sys.stderr)
        sys.exit(1)

    redis_server = shutil.which("redis-server")
    if not redis_server:
        print("redis-server is not installed. Install Redis or start one matching REDIS_URL.", file=sys.stderr)
        sys.exit(1)

    print(f"Starting local Redis at {host}:{port}")
    process = subprocess.Popen([redis_server, "--bind", host, "--port", str(port), "--save", "", "--appendonly", "no"])

    def stop_child(signum, frame) -> None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
        sys.exit(0)

    signal.signal(signal.SIGINT, stop_child)
    signal.signal(signal.SIGTERM, stop_child)
    try:
        return_code = process.wait()
    except KeyboardInterrupt:
        stop_child(signal.SIGINT, None)
    if return_code not in {0, -signal.SIGINT, -signal.SIGTERM}:
        sys.exit(return_code)


if __name__ == "__main__":
    main()

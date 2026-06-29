import os
import signal
import subprocess
import sys


def main() -> None:
    concurrency = os.getenv("WORKER_CONCURRENCY", "2")
    queue = os.getenv("INGESTION_QUEUE_NAME", "ingestion")
    command = [
        sys.executable,
        "-m",
        "celery",
        "-A",
        "app.workers.celery_app.celery_app",
        "worker",
        "--loglevel=INFO",
        f"--concurrency={concurrency}",
        "-Q",
        queue,
    ]
    run_until_stopped(command)


def run_until_stopped(command: list[str]) -> None:
    process = subprocess.Popen(command, start_new_session=True)

    def stop(signum, frame) -> None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=15)
        except ProcessLookupError:
            pass
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
        sys.exit(0)

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    try:
        return_code = process.wait()
    except KeyboardInterrupt:
        stop(signal.SIGINT, None)
    sys.exit(0 if return_code in {0, -signal.SIGTERM, -signal.SIGINT} else return_code)


if __name__ == "__main__":
    main()

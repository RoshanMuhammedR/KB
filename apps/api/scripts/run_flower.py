import os
import signal
import subprocess
import sys


def main() -> None:
    port = os.getenv("FLOWER_PORT", "5555")
    env = os.environ.copy()
    env.setdefault("FLOWER_UNAUTHENTICATED_API", "true")
    command = [
        sys.executable,
        "-m",
        "celery",
        "-A",
        "app.workers.celery_app.celery_app",
        "flower",
        f"--port={port}",
    ]
    run_until_stopped(command, env)


def run_until_stopped(command: list[str], env: dict[str, str]) -> None:
    process = subprocess.Popen(command, env=env, start_new_session=True)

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

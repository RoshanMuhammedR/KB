import fcntl
import subprocess
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[3]
VENV_DIR = ROOT_DIR / ".venv"
LOCK_PATH = VENV_DIR / ".setup.lock"
PYTHON = VENV_DIR / "bin" / "python"
REQUIREMENTS = ROOT_DIR / "requirements.txt"


def run(command: list[str]) -> None:
    subprocess.run(command, cwd=ROOT_DIR, check=True)


def main() -> None:
    VENV_DIR.mkdir(parents=True, exist_ok=True)
    with LOCK_PATH.open("w") as lock_file:
        fcntl.flock(lock_file, fcntl.LOCK_EX)
        run(["python3", "-m", "venv", str(VENV_DIR)])
        run(
            [
                str(PYTHON),
                "-m",
                "pip",
                "install",
                "-q",
                "-r",
                str(REQUIREMENTS),
            ]
        )


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)

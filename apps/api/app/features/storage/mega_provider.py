import asyncio
import tempfile
from pathlib import Path

from app.config.settings import settings
from app.core.exceptions import ProviderError
from app.features.storage.base import ObjectStorage


class MegaCmdStorage(ObjectStorage):
    """Uses official megacmd when the Python SDK is not a safe dependency."""

    async def upload_text(self, path: str, content: str) -> str:
        remote_path = f"{settings.mega_root_folder}/{path}".strip("/")
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as file:
            file.write(content)
            local_path = Path(file.name)

        try:
            await self._run("mega-login", settings.mega_email, settings.mega_password)
            await self._run("mega-mkdir", "-p", str(Path(remote_path).parent))
            await self._run("mega-put", str(local_path), remote_path)
        finally:
            local_path.unlink(missing_ok=True)
        return remote_path

    async def download_text(self, path: str) -> str:
        with tempfile.TemporaryDirectory() as directory:
            await self._run("mega-get", path, directory)
            downloaded = Path(directory) / Path(path).name
            return downloaded.read_text(encoding="utf-8")

    async def _run(self, *args: str) -> None:
        process = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()
        if process.returncode != 0:
            raise ProviderError(stderr.decode("utf-8", errors="ignore") or "MEGA command failed")


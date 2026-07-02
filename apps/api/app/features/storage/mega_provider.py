import asyncio
import tempfile
from pathlib import Path

from app.config.settings import settings
from app.core.exceptions import ProviderError
from app.features.storage.base import ObjectStorage


class MegaCmdStorage(ObjectStorage):
    """Uses official megacmd when the Python SDK is not a safe dependency."""

    async def upload_bytes(self, path: str, content: bytes, content_type: str | None = None) -> str:
        remote_path = f"{settings.mega_root_folder}/{path}".strip("/")
        with tempfile.NamedTemporaryFile("wb", delete=False) as file:
            file.write(content)
            local_path = Path(file.name)

        try:
            await self._run("mega-login", settings.mega_email, settings.mega_password)
            await self._run("mega-mkdir", "-p", str(Path(remote_path).parent))
            await self._run("mega-put", str(local_path), remote_path)
        finally:
            local_path.unlink(missing_ok=True)
        return remote_path

    async def download_bytes(self, path: str) -> bytes:
        with tempfile.TemporaryDirectory() as directory:
            await self._run("mega-get", path, directory)
            downloaded = Path(directory) / Path(path).name
            return downloaded.read_bytes()

    async def delete(self, path: str) -> None:
        if path:
            await self._run("mega-rm", path)

    async def upload_text(self, path: str, content: str) -> str:
        return await self.upload_bytes(path, content.encode("utf-8"), "text/plain; charset=utf-8")

    async def download_text(self, path: str) -> str:
        return (await self.download_bytes(path)).decode("utf-8")

    async def _run(self, *args: str) -> None:
        process = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()
        if process.returncode != 0:
            raise ProviderError(stderr.decode("utf-8", errors="ignore") or "MEGA command failed")

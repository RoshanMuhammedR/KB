from abc import ABC, abstractmethod


class ObjectStorage(ABC):
    @abstractmethod
    async def upload_bytes(self, path: str, content: bytes, content_type: str | None = None) -> str:
        """Persist bytes and return a provider-specific key/path."""

    @abstractmethod
    async def download_bytes(self, path: str) -> bytes:
        """Load bytes from a provider-specific key/path."""

    @abstractmethod
    async def delete(self, path: str) -> None:
        """Delete a provider-specific key/path if it exists."""

    @abstractmethod
    async def upload_text(self, path: str, content: str) -> str:
        """Persist text and return a provider-specific path."""

    @abstractmethod
    async def download_text(self, path: str) -> str:
        """Load text from a provider-specific path."""

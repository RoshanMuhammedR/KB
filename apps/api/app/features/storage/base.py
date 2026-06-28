from abc import ABC, abstractmethod


class ObjectStorage(ABC):
    @abstractmethod
    async def upload_text(self, path: str, content: str) -> str:
        """Persist text and return a provider-specific path."""

    @abstractmethod
    async def download_text(self, path: str) -> str:
        """Load text from a provider-specific path."""


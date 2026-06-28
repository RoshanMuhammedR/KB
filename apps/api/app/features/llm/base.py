from abc import ABC, abstractmethod
from collections.abc import AsyncIterator


class LLMProvider(ABC):
    @abstractmethod
    async def complete(self, messages: list[dict], **kwargs: object) -> str:
        """Return a single assistant response."""

    @abstractmethod
    async def stream(self, messages: list[dict], **kwargs: object) -> AsyncIterator[str]:
        """Yield assistant response chunks as they arrive."""


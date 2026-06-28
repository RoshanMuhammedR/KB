from abc import ABC, abstractmethod


class EmbeddingProvider(ABC):
    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per input text, preserving order."""

    @property
    @abstractmethod
    def dimensions(self) -> int:
        """Vector dimensionality used by pgvector."""


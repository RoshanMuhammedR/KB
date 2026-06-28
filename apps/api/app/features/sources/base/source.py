from abc import ABC, abstractmethod

from app.features.sources.base.types import RawDocument, SourceMetadata


class BaseSource(ABC):
    """Keeps ingestion closed to source-specific branching."""

    @abstractmethod
    async def load(self, identifier: str) -> RawDocument:
        """Fetch raw content for the given identifier."""

    @abstractmethod
    def extract_text(self, raw: RawDocument) -> str:
        """Return plain text from a raw source payload."""

    @abstractmethod
    def metadata(self, raw: RawDocument) -> SourceMetadata:
        """Return source-specific metadata for persistence and citations."""


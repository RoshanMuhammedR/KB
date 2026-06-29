from pathlib import Path

from app.core.exceptions import ValidationError
from app.features.sources.base.source import BaseSource
from app.features.sources.base.types import RawDocument, SourceMetadata


SUPPORTED_TEXT_SUFFIXES = {".txt", ".md", ".markdown"}


class LocalFileSource(BaseSource):
    async def load(self, identifier: str) -> RawDocument:
        path = Path(identifier)
        if path.suffix.lower() not in SUPPORTED_TEXT_SUFFIXES:
            raise ValidationError("Only .txt and .md files are supported in this pass")
        content = path.read_text(encoding="utf-8", errors="ignore")
        return RawDocument(
            identifier=str(path),
            title=path.name,
            content=content,
            metadata={"filename": path.name, "extension": path.suffix.lower()},
        )

    def extract_text(self, raw: RawDocument) -> str:
        return raw.content

    def metadata(self, raw: RawDocument) -> SourceMetadata:
        return SourceMetadata(
            title=raw.title,
            source_type="local_file",
            identifier=raw.identifier,
            metadata=raw.metadata,
        )


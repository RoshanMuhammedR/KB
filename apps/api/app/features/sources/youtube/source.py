from app.features.sources.base.source import BaseSource
from app.features.sources.base.types import RawDocument, SourceMetadata
from app.features.sources.youtube.transcript_loader import YouTubeTranscriptLoader


class YouTubeSource(BaseSource):
    def __init__(self, loader: YouTubeTranscriptLoader | None = None) -> None:
        self.loader = loader or YouTubeTranscriptLoader()

    async def load(self, identifier: str) -> RawDocument:
        return await self.loader.load(identifier)

    def extract_text(self, raw: RawDocument) -> str:
        return raw.content

    def metadata(self, raw: RawDocument) -> SourceMetadata:
        return SourceMetadata(
            title=raw.title,
            source_type="youtube",
            identifier=raw.identifier,
            metadata=raw.metadata,
        )


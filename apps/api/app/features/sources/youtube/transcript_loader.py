from app.core.exceptions import ProviderError
from app.features.sources.base.types import RawDocument


class YouTubeTranscriptLoader:
    """Contains LangChain's document shape at the boundary."""

    async def load(self, url: str) -> RawDocument:
        try:
            from langchain_community.document_loaders import YoutubeLoader

            docs = YoutubeLoader.from_youtube_url(url, add_video_info=True).load()
        except Exception as exc:
            raise ProviderError("Unable to load YouTube transcript") from exc

        if not docs:
            raise ProviderError("No transcript was found for this YouTube video")

        doc = docs[0]
        metadata = dict(doc.metadata or {})
        title = str(metadata.get("title") or url)
        return RawDocument(identifier=url, title=title, content=doc.page_content, metadata=metadata)


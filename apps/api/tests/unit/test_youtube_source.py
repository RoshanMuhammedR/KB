from app.features.sources.base.types import RawDocument
from app.features.sources.youtube.source import YouTubeSource


class FakeLoader:
    async def load(self, url: str) -> RawDocument:
        return RawDocument(
            identifier=url,
            title="Demo",
            content="Transcript",
            metadata={"title": "Demo"},
        )


async def test_youtube_source_keeps_langchain_shape_outside_loader() -> None:
    source = YouTubeSource(loader=FakeLoader())

    raw = await source.load("https://youtube.com/watch?v=test")
    metadata = source.metadata(raw)

    assert source.extract_text(raw) == "Transcript"
    assert metadata.source_type == "youtube"
    assert metadata.title == "Demo"


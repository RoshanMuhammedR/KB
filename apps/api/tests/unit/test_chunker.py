from app.features.chunking.chunker import TokenChunker


def test_chunker_creates_overlapping_chunks() -> None:
    text = " ".join(f"word-{index}" for index in range(120))
    chunker = TokenChunker(chunk_size=40, overlap=10)

    chunks = chunker.split(text)

    assert len(chunks) > 1
    assert chunks[0].chunk_index == 0
    assert chunks[0].token_count <= 40
    assert chunks[1].metadata["token_start"] < chunks[0].metadata["token_end"]


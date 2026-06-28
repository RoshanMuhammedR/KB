from dataclasses import dataclass


@dataclass(frozen=True)
class TextChunk:
    content: str
    chunk_index: int
    token_count: int
    metadata: dict[str, object]


class TokenChunker:
    """Uses token-sized windows so retrieval cost is predictable."""

    def __init__(self, chunk_size: int = 500, overlap: int = 100) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if overlap < 0 or overlap >= chunk_size:
            raise ValueError("overlap must be smaller than chunk_size")
        self.chunk_size = chunk_size
        self.overlap = overlap

    def split(self, text: str) -> list[TextChunk]:
        tokens = self._encode(text)
        if not tokens:
            return []

        chunks: list[TextChunk] = []
        start = 0
        index = 0
        while start < len(tokens):
            end = min(start + self.chunk_size, len(tokens))
            chunk_tokens = tokens[start:end]
            chunks.append(
                TextChunk(
                    content=self._decode(chunk_tokens),
                    chunk_index=index,
                    token_count=len(chunk_tokens),
                    metadata={"token_start": start, "token_end": end},
                )
            )
            if end == len(tokens):
                break
            start = end - self.overlap
            index += 1
        return chunks

    def _encode(self, text: str) -> list[int]:
        try:
            import tiktoken

            return tiktoken.get_encoding("cl100k_base").encode(text)
        except Exception:
            return list(range(len(text.split())))

    def _decode(self, tokens: list[int]) -> str:
        try:
            import tiktoken

            return tiktoken.get_encoding("cl100k_base").decode(tokens)
        except Exception:
            return " ".join(str(token) for token in tokens)


import httpx

from app.config.settings import settings
from app.core.exceptions import ProviderError
from app.features.embeddings.base import EmbeddingProvider


class AICreditsEmbeddingProvider(EmbeddingProvider):
    def __init__(self) -> None:
        self.base_url = settings.aicredits_base_url.rstrip("/")
        self.api_key = settings.aicredits_api_key
        self.model = settings.embedding_model

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{self.base_url}/embeddings",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model, "input": texts},
            )

        if response.status_code >= 400:
            raise ProviderError(f"Embedding provider failed with status {response.status_code}")

        payload = response.json()
        try:
            embeddings = [item["embedding"] for item in payload["data"]]
        except KeyError as exc:
            raise ProviderError("Embedding provider returned an unexpected response") from exc
        self._validate_dimensions(embeddings)
        return embeddings

    @property
    def dimensions(self) -> int:
        return settings.embedding_dimensions

    def _validate_dimensions(self, embeddings: list[list[float]]) -> None:
        for embedding in embeddings:
            if len(embedding) != self.dimensions:
                raise ProviderError(
                    "Embedding provider returned "
                    f"{len(embedding)} dimensions, but EMBEDDING_DIMENSIONS is {self.dimensions}"
                )

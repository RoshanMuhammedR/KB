from app.config.settings import settings
from app.core.exceptions import ProviderError
from app.features.embeddings.aicredits_provider import AICreditsEmbeddingProvider
from app.features.embeddings.base import EmbeddingProvider


def get_embedding_provider() -> EmbeddingProvider:
    if settings.embedding_provider == "aicredits":
        return AICreditsEmbeddingProvider()
    raise ProviderError(f"Unsupported embedding provider: {settings.embedding_provider}")


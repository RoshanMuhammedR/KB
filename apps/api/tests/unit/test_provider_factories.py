import pytest

from app.core.exceptions import ProviderError
from app.features.embeddings.aicredits_provider import AICreditsEmbeddingProvider
from app.features.embeddings.factory import get_embedding_provider
from app.features.llm.factory import get_llm_provider


def test_default_embedding_provider_is_aicredits() -> None:
    provider = get_embedding_provider()

    assert provider.dimensions == 1536


def test_embedding_provider_rejects_unexpected_dimensions() -> None:
    provider = AICreditsEmbeddingProvider()

    with pytest.raises(ProviderError, match="EMBEDDING_DIMENSIONS"):
        provider._validate_dimensions([[0.1, 0.2]])


@pytest.mark.asyncio
async def test_default_llm_provider_exposes_complete() -> None:
    provider = get_llm_provider()

    assert callable(provider.complete)

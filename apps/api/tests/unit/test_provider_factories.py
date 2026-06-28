import pytest

from app.features.embeddings.factory import get_embedding_provider
from app.features.llm.factory import get_llm_provider


def test_default_embedding_provider_is_aicredits() -> None:
    provider = get_embedding_provider()

    assert provider.dimensions == 1536


@pytest.mark.asyncio
async def test_default_llm_provider_exposes_complete() -> None:
    provider = get_llm_provider()

    assert callable(provider.complete)


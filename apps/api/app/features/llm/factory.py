from app.config.settings import settings
from app.core.exceptions import ProviderError
from app.features.llm.aicredits_provider import AICreditsLLMProvider
from app.features.llm.base import LLMProvider


def get_llm_provider() -> LLMProvider:
    if settings.llm_provider == "aicredits":
        return AICreditsLLMProvider()
    raise ProviderError(f"Unsupported LLM provider: {settings.llm_provider}")


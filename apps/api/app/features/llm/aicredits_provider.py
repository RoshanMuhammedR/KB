import json
from collections.abc import AsyncIterator

import httpx

from app.config.settings import settings
from app.core.exceptions import ProviderError
from app.features.llm.base import LLMProvider


class AICreditsLLMProvider(LLMProvider):
    def __init__(self) -> None:
        self.base_url = settings.aicredits_base_url.rstrip("/")
        self.api_key = settings.aicredits_api_key
        self.model = settings.llm_model

    async def complete(self, messages: list[dict], **kwargs: object) -> str:
        payload = {"model": self.model, "messages": messages, **kwargs}
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
            )

        if response.status_code >= 400:
            raise ProviderError(f"LLM provider failed with status {response.status_code}")

        data = response.json()
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise ProviderError("LLM provider returned an unexpected response") from exc

    async def stream(self, messages: list[dict], **kwargs: object) -> AsyncIterator[str]:
        payload = {"model": self.model, "messages": messages, "stream": True, **kwargs}
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
            ) as response:
                if response.status_code >= 400:
                    raise ProviderError(f"LLM provider failed with status {response.status_code}")
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    event = line.removeprefix("data: ").strip()
                    if event == "[DONE]":
                        break
                    chunk = json.loads(event)
                    delta = chunk.get("choices", [{}])[0].get("delta", {})
                    if content := delta.get("content"):
                        yield content


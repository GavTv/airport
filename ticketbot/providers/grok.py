"""Small OpenAI-compatible client for Grok via the configured gateway.

Grok may explain a provider-confirmed fare change, but it is never the source
of ticket prices or availability.
"""

import json
from typing import Any

import aiohttp


class GrokError(RuntimeError):
    """The configured Grok endpoint returned an unusable response."""


class GrokClient:
    def __init__(self, *, api_key: str, base_url: str, model: str) -> None:
        if not api_key:
            raise ValueError("GROK_API_KEY is not configured")
        self._api_key = api_key
        self._endpoint = f"{base_url.rstrip('/')}/chat/completions"
        self._model = model

    async def explain_change(self, snapshot: dict[str, Any]) -> str:
        """Explain a confirmed change using only the supplied provider snapshot."""
        system_prompt = (
            "Ты помощник Telegram-бота мониторинга авиабилетов. "
            "Коротко объясни только факты из переданного JSON. Не придумывай "
            "цены, наличие, рейсы, даты или изменения. Если данных недостаточно, "
            "скажи об этом. Ответ на русском, не более двух предложений."
        )
        body = {
            "model": self._model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": "Подтверждённое изменение от провайдера:\n"
                    + json.dumps(snapshot, ensure_ascii=False),
                },
            ],
        }
        timeout = aiohttp.ClientTimeout(total=20)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    self._endpoint,
                    json=body,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                ) as response:
                    if response.status >= 400:
                        raise GrokError(
                            f"Grok API returned HTTP {response.status}"
                        )
                    payload = await response.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
            raise GrokError("Could not reach the configured Grok API") from exc

        try:
            text = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise GrokError("Grok API response has an unexpected format") from exc
        if not isinstance(text, str) or not text.strip():
            raise GrokError("Grok API returned an empty message")
        return text.strip()

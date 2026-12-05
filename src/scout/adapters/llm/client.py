"""Minimal OpenAI-compatible chat client for model-authored artifacts."""

from __future__ import annotations

import httpx

from ...domain.errors import ConfigError, Unavailable


class ChatClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 60.0) -> None:
        if not api_key:
            raise ConfigError("No model API key configured.")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 900,
    ) -> str:
        url = f"{self.base_url}/chat/completions"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(
                    url,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": self.model,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                    },
                )
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:
            raise Unavailable(f"Model request failed: {str(exc)[:300]}") from exc
        choices = payload.get("choices") or []
        content = ""
        if choices:
            content = str((choices[0].get("message") or {}).get("content") or "")
        if not content.strip():
            raise Unavailable("The model returned no text.")
        return content.strip()

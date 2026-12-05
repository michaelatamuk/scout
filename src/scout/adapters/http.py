"""HTTP client with size, timeout, and basic retry controls."""

from __future__ import annotations

import time
from typing import Any

import httpx

from ..config import Settings
from ..log import get

log = get("http")


class HttpClient:
    def __init__(self, settings: Settings, *, transport: httpx.BaseTransport | None = None) -> None:
        self.settings = settings
        self._client = httpx.Client(
            timeout=httpx.Timeout(settings.request_timeout_seconds),
            headers={"User-Agent": settings.user_agent, "Accept": "*/*"},
            follow_redirects=True,
            max_redirects=3,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def get(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        max_bytes: int = 5_000_000,
    ) -> httpx.Response:
        last: Exception | None = None
        for attempt in range(3):
            try:
                response = self._client.get(url, params=params, headers=headers)
                if response.status_code == 429 or response.status_code >= 500:
                    retry_after = response.headers.get("retry-after")
                    wait = min(float(retry_after) if retry_after and retry_after.isdigit() else 0.5 * (attempt + 1), 5.0)
                    if attempt < 2:
                        time.sleep(wait)
                        continue
                response.raise_for_status()
                if len(response.content) > max_bytes:
                    raise ValueError(f"Response exceeds {max_bytes} bytes")
                return response
            except (httpx.HTTPError, ValueError) as exc:
                last = exc
                if attempt < 2 and not isinstance(exc, httpx.HTTPStatusError):
                    time.sleep(0.25 * (attempt + 1))
                    continue
                break
        raise last or RuntimeError("HTTP request failed")

    def get_json(self, url: str, *, params: dict[str, Any] | None = None) -> Any:
        return self.get(url, params=params).json()

    def get_text(self, url: str, *, params: dict[str, Any] | None = None, max_bytes: int = 5_000_000) -> str:
        return self.get(url, params=params, max_bytes=max_bytes).text

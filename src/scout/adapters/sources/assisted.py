"""Assisted sources: build a search URL, never fetch the board."""

from __future__ import annotations

from typing import Any, ClassVar
from urllib.parse import quote_plus

from ...domain.errors import Validation
from ...domain.urls import assert_public_url
from .base import FetchContext, FetchResult


class AssistedAdapter:
    adapter_type: ClassVar[str] = "assisted"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"assisted"})

    def validate_config(self, config: dict[str, Any]) -> None:
        template = str(config.get("search_url_template") or "")
        if not template.startswith(("http://", "https://")):
            raise Validation("Assisted source requires an http(s) config.search_url_template")
        if "{query}" not in template and "{query_path}" not in template:
            raise Validation("Assisted template must include {query} or {query_path}")
        assert_public_url(template.replace("{query}", "test").replace("{query_path}", "test").replace("{location}", "test"), resolve=False)

    def fetch(self, ctx: FetchContext) -> FetchResult:
        raise Validation("This source is user-assisted; use the search link instead of scanning.")

    def search_url(self, source: dict[str, Any], *, query: str, location: str = "", remote: str = "", language: str = "") -> str:
        config = source.get("config") or {}
        template = str(config.get("search_url_template") or "")
        self.validate_config(config)
        return (
            template.replace("{query}", quote_plus(query or ""))
            .replace("{query_path}", quote_plus(query or ""))
            .replace("{location}", quote_plus(location or ""))
            .replace("{remote}", quote_plus(remote or ""))
            .replace("{language}", quote_plus(language or ""))
        )


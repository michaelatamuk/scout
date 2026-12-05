"""Source adapter protocol and shared types."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar, Protocol

from ...domain.text import html_to_text, normalize_space, truncate
from ..http import HttpClient
from ..robots import RobotsCache


@dataclass(frozen=True, slots=True)
class RawJob:
    external_id: str
    title: str
    company: str
    url: str
    apply_url: str = ""
    location: str = ""
    description_html: str = ""
    description_text: str = ""
    posted_at: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str = ""
    salary_period: str = ""
    employment_type: str = ""
    remote_hint: str = ""
    language: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class FetchResult:
    jobs: list[RawJob]
    partial: bool = False
    etag: str = ""
    last_modified: str = ""
    errors: list[str] = field(default_factory=list)


@dataclass
class FetchContext:
    source: dict[str, Any]
    http: HttpClient
    robots: RobotsCache
    secrets: Any
    now: datetime
    pack: dict[str, Any]
    max_jobs: int = 500

    def config(self, key: str, default: Any = None) -> Any:
        return (self.source.get("config") or {}).get(key, default)

    def secret(self, name: str) -> str:
        if callable(self.secrets):
            return str(self.secrets(name) or "")
        if isinstance(self.secrets, dict):
            return str(self.secrets.get(name, "") or "")
        return ""


class SourceAdapter(Protocol):
    adapter_type: ClassVar[str]
    supported_modes: ClassVar[frozenset[str]]

    def validate_config(self, config: dict[str, Any]) -> None: ...
    def fetch(self, ctx: FetchContext) -> FetchResult: ...


def clean_description(html: str = "", text: str = "") -> str:
    if text:
        return normalize_space(text)
    return html_to_text(html)


def summary(value: str, limit: int = 180) -> str:
    return truncate(value, limit)


"""Adapter factory and config validation."""

from __future__ import annotations

from typing import Any

from ...domain.errors import Validation
from .aggregators import AdzunaAdapter, CareerjetAdapter, JoobleAdapter
from .amazon import AmazonAdapter
from .ashby import AshbyAdapter
from .assisted import AssistedAdapter
from .base import SourceAdapter
from .comeet import ComeetAdapter
from .email_alerts import EmailAlertsAdapter
from .greenhouse import GreenhouseAdapter
from .lever import LeverAdapter
from .manual import ManualAdapter
from .rss import RSSAdapter
from .workable import WorkableAdapter

ADAPTERS: dict[str, type] = {
    "greenhouse": GreenhouseAdapter,
    "amazon": AmazonAdapter,
    "lever": LeverAdapter,
    "ashby": AshbyAdapter,
    "workable": WorkableAdapter,
    "comeet": ComeetAdapter,
    "rss": RSSAdapter,
    "adzuna": AdzunaAdapter,
    "jooble": JoobleAdapter,
    "careerjet": CareerjetAdapter,
    "assisted": AssistedAdapter,
    "manual": ManualAdapter,
    "email": EmailAlertsAdapter,
}


def get_adapter(name: str) -> SourceAdapter:
    adapter_class = ADAPTERS.get(name)
    if adapter_class is None:
        raise Validation(f"Unknown source adapter: {name}", adapter=name)
    return adapter_class()


def validate_source(source: dict[str, Any]) -> None:
    adapter = get_adapter(str(source.get("adapter") or ""))
    adapter.validate_config(source.get("config") or {})
    mode = str(source.get("mode") or "")
    compliance = str(source.get("compliance") or "")
    if mode not in {"api", "rss", "email", "assisted", "manual"}:
        raise Validation(f"Unknown source mode: {mode}")
    if mode == "assisted" and compliance != "assisted":
        raise Validation("Assisted sources must use compliance=assisted")
    if mode == "manual" and compliance != "manual":
        raise Validation("Manual sources must use compliance=manual")
    if mode in {"api", "rss"} and compliance not in {"allowed", "credentialed"}:
        raise Validation("API/RSS sources must be allowed or credentialed")
    if mode == "assisted" and source.get("enabled"):
        # Assisted sources are "enabled" for UI purposes but are never scheduled.
        return
    if mode in {"manual", "email"} and source.get("enabled") and compliance == "manual":
        return


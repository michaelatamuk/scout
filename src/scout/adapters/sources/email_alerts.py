"""Optional email-alert source. IMAP is implemented as a P1 path; this adapter
only validates the registry entry so the source can be configured without a
scraper or an implicit mailbox connection.
"""

from __future__ import annotations

from typing import Any, ClassVar

from ...domain.errors import Validation
from .base import FetchContext, FetchResult


class EmailAlertsAdapter:
    adapter_type: ClassVar[str] = "email"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"email"})

    def validate_config(self, config: dict[str, Any]) -> None:
        folder = str(config.get("folder") or "INBOX")
        if not folder:
            raise Validation("Email source requires a folder")

    def fetch(self, ctx: FetchContext) -> FetchResult:
        raise Validation(
            "Email alerts are read through the optional IMAP settings, not a scheduled web fetch."
        )

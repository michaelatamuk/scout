"""robots.txt policy with a per-host cache."""

from __future__ import annotations

import time
import urllib.robotparser
from urllib.parse import urlparse

from ..log import get
from .http import HttpClient

log = get("robots")


class RobotsCache:
    def __init__(self, http: HttpClient, ttl_seconds: int = 86_400) -> None:
        self.http = http
        self.ttl = ttl_seconds
        self._cache: dict[str, tuple[float, urllib.robotparser.RobotFileParser | None]] = {}

    def _get(self, host_url: str) -> urllib.robotparser.RobotFileParser | None:
        now = time.time()
        cached = self._cache.get(host_url)
        if cached and cached[0] > now:
            return cached[1]
        parser: urllib.robotparser.RobotFileParser | None = None
        try:
            text = self.http.get_text(f"{host_url}/robots.txt", max_bytes=512_000)
            parser = urllib.robotparser.RobotFileParser()
            parser.parse(text.splitlines())
        except Exception as exc:
            log.debug("robots fetch failed for %s: %s", host_url, str(exc)[:120])
            parser = None
        self._cache[host_url] = (now + self.ttl, parser)
        return parser

    def can_fetch(self, url: str, *, fail_closed: bool = False) -> bool:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"}:
            return False
        base = f"{parsed.scheme}://{parsed.netloc}"
        parser = self._get(base)
        if parser is None:
            return not fail_closed
        try:
            return parser.can_fetch("*", url)
        except Exception:
            return not fail_closed

"""Text normalization and extraction helpers."""

from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from html.parser import HTMLParser

_WS = re.compile(r"\s+")
_BULLET = re.compile(r"^[\s\-*•·‣◦–—]+")
_LEGAL_SUFFIX = re.compile(
    r"\b(?:ltd|limited|inc|incorporated|llc|corp|corporation|gmbh|bv|plc|"
    r"בע\"מ|בעמ|בע״מ)\b\.?",
    re.IGNORECASE,
)
_NUM = re.compile(r"\d[\d,.]*\s*(?:%|percent|k|m|bn|million|billion)?", re.I)


class _TextExtractor(HTMLParser):
    BLOCKS = {
        "p",
        "div",
        "br",
        "li",
        "ul",
        "ol",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "tr",
        "section",
        "article",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0
        self._in_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self._in_script = True
            return
        if tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"}:
            self._in_script = False
            return
        if tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._in_script:
            self.parts.append(data)


def html_to_text(value: str) -> str:
    if not value:
        return ""
    parser = _TextExtractor()
    try:
        parser.feed(value)
    except Exception:
        return normalize_space(html.unescape(re.sub(r"<[^>]+>", " ", value)))
    return normalize_text("".join(parser.parts))


def normalize_space(value: str) -> str:
    return _WS.sub(" ", value).strip()


def normalize_text(value: str) -> str:
    text = unicodedata.normalize("NFKC", value or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [normalize_space(line) for line in text.split("\n")]
    cleaned: list[str] = []
    for line in lines:
        if line:
            cleaned.append(line)
        elif cleaned and cleaned[-1] != "":
            cleaned.append("")
    return "\n".join(cleaned).strip()


def strip_bullet(line: str) -> str:
    return _BULLET.sub("", line).strip()


def fold(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.casefold()


def words(value: str) -> list[str]:
    return re.findall(r"[\w#+.\-]+", fold(value), flags=re.UNICODE)


def company_key(value: str) -> str:
    text = fold(value)
    text = _LEGAL_SUFFIX.sub(" ", text)
    text = re.sub(r"[^\w\s]", " ", text)
    return normalize_space(text)


def canonical_job_key(title: str, company: str, location: str) -> str:
    raw = "\x1f".join([company_key(company), fold(normalize_space(title)), fold(normalize_space(location))])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def fingerprint(title: str, company: str, city: str) -> str:
    tokens = sorted(set(words(f"{title} {company} {city}")))
    return hashlib.sha256(" ".join(tokens).encode("utf-8")).hexdigest()[:24]


def numbers_in(value: str) -> list[str]:
    found: list[str] = []
    for match in _NUM.finditer(value or ""):
        text = normalize_space(match.group(0)).lower()
        if text:
            found.append(text)
    return found


def normalize_number(value: str) -> str:
    text = value.lower().replace(",", "").replace(" ", "")
    text = text.replace("percent", "%")
    multipliers = {"k": 1_000, "m": 1_000_000, "bn": 1_000_000_000, "million": 1_000_000, "billion": 1_000_000_000}
    for suffix, factor in multipliers.items():
        if text.endswith(suffix):
            try:
                return str(int(float(text[: -len(suffix)]) * factor))
            except ValueError:
                return text
    if text.endswith("%"):
        return text
    try:
        return str(int(float(text)))
    except ValueError:
        return text


def contains_any(text: str, needles: list[str]) -> bool:
    folded = fold(text)
    return any(fold(needle) in folded for needle in needles if needle)


def sentence_around(text: str, needle: str, limit: int = 420) -> str:
    if not text:
        return ""
    idx = fold(text).find(fold(needle))
    if idx < 0:
        return normalize_space(text)[:limit]
    start = max(text.rfind(".", 0, idx), text.rfind("\n", 0, idx), text.rfind("•", 0, idx))
    end_candidates = [pos for pos in (text.find(".", idx), text.find("\n", idx), text.find("•", idx)) if pos >= 0]
    end = min(end_candidates) + 1 if end_candidates else len(text)
    snippet = text[start + 1 : end]
    if len(snippet) > limit:
        snippet = snippet[:limit].rsplit(" ", 1)[0] + "…"
    return normalize_space(snippet)


def truncate(value: str, limit: int = 500) -> str:
    text = normalize_space(value)
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"


def slugify(value: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", fold(value))
    return text.strip("-")[:80] or "item"

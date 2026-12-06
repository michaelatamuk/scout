"""Deterministic relevance checks for discovery lists.

The matcher is intentionally conservative: a role outside the user's country or
outside the target role family should never look like a good fit just because the
experience and salary components score well.
"""

from __future__ import annotations

from typing import Any

ISRAEL_TOKENS = (
    "israel",
    "tel aviv",
    "tel-aviv",
    "telaviv",
    "herzliya",
    "petah tikva",
    "petach tikva",
    "haifa",
    "jerusalem",
    "ramat gan",
    "ra'anana",
    "raanana",
    "netanya",
    "be'er sheva",
    "beersheba",
    "holon",
    "bnei brak",
    "givatayim",
    "kfar saba",
    "modiin",
    "rehovot",
    "rishon",
    "ashdod",
    "ashkelon",
    "caesarea",
    "yokneam",
    "even yehuda",
    "or yehuda",
    "hod hasharon",
    "rosh haayin",
    "shoham",
    "yavne",
    "kiryat",
    "lod",
    "ramla",
)

FOREIGN_TOKENS = (
    "new york",
    "nyc",
    "san francisco",
    "london",
    "tokyo",
    "gurugram",
    "bangalore",
    "sao paulo",
    "lisbon",
    "prague",
    "warsaw",
    "sydney",
    "melbourne",
    "shanghai",
    "seoul",
    "bangkok",
    "beijing",
    "buenos aires",
    "toronto",
    "ontario",
    "austin",
    "boston",
    "chicago",
    "seattle",
    "atlanta",
    "florida",
    "ohio",
    "michigan",
    "pacnw",
    "remote us",
    "united states",
    "usa",
    "canada",
    "india",
    "japan",
    "brazil",
    "portugal",
    "czech",
    "poland",
    "australia",
    "china",
    "korea",
    "thailand",
    "united kingdom",
    "germany",
    "france",
    "spain",
    "netherlands",
    "dubai",
    "uae",
)

IRRELEVANT_TITLE_TOKENS = (
    "assistant",
    "account executive",
    "account manager",
    "sales",
    "business development",
    "marketing",
    "public relations",
    " pr ",
    "human resources",
    " hr ",
    "recruiter",
    "talent acquisition",
    "legal",
    "counsel",
    "finance",
    "accounting",
    "accounts payable",
    "customer success",
    "customer support",
    "support representative",
    "office manager",
    "partnership",
    "alliances",
    "deal desk",
    "pricing",
    "enablement",
    "designer",
    "product manager",
    "project manager",
    "operations manager",
)

TARGET_PHRASES = (
    "machine learning",
    "data scientist",
    "data science",
    "ai engineer",
    "ml engineer",
    "applied scientist",
    "research scientist",
)

TECHNICAL_TOKENS = (
    "engineer",
    "developer",
    "software",
    "backend",
    "frontend",
    "full stack",
    "full-stack",
    "platform",
    "devops",
    "data engineer",
    "data analyst",
    "analytics engineer",
    "mlops",
    "architect",
    "technical",
    "llm",
    "computer vision",
    "nlp",
)


def _text(job: dict[str, Any]) -> str:
    return " ".join(
        str(job.get(key) or "") for key in ("title", "location", "city")
    ).lower()


def location_kind(job: dict[str, Any]) -> str:
    text = _text(job)
    if any(token in text for token in ISRAEL_TOKENS):
        return "israel"
    if any(token in text for token in FOREIGN_TOKENS):
        return "foreign"
    return "unknown"


def is_israel_location(job: dict[str, Any]) -> bool:
    return location_kind(job) == "israel"


def title_is_relevant(title: str, preferences: dict[str, Any] | None = None) -> bool:
    text = f" {title.lower()} "
    if any(token in text for token in IRRELEVANT_TITLE_TOKENS):
        return any(token in text for token in TARGET_PHRASES)
    if any(token in text for token in TARGET_PHRASES):
        return True
    return any(token in text for token in TECHNICAL_TOKENS)


def is_relevant_job(job: dict[str, Any], preferences: dict[str, Any] | None = None) -> bool:
    return is_israel_location(job) and title_is_relevant(str(job.get("title") or ""), preferences)

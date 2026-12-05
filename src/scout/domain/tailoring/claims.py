"""Claim validation: numbers, entities, dates, and fact existence."""

from __future__ import annotations

import re
from typing import Any

from ..clock import date_range_years
from ..text import fold, normalize_number, numbers_in

_STOP = {
    "The",
    "A",
    "An",
    "I",
    "We",
    "My",
    "Our",
    "This",
    "That",
    "At",
    "In",
    "On",
    "For",
    "With",
    "And",
    "But",
    "Or",
    "As",
    "To",
    "Of",
    "Built",
    "Led",
    "Designed",
    "Shipped",
    "Owned",
    "Improved",
    "Reduced",
    "Increased",
    "Created",
    "Delivered",
    "Summary",
    "Experience",
    "Skills",
    "Education",
    "Projects",
    "Languages",
    "Certifications",
    "Targeting",
    "Seeking",
    "Looking",
    "Focused",
    "Experienced",
    "Passionate",
    "Based",
    "Managed",
    "Developed",
    "Worked",
    "Collaborated",
    "Python",
    "PostgreSQL",
    "Kubernetes",
    "Docker",
    "AWS",
    "GCP",
    "Azure",
    "React",
    "TypeScript",
    "JavaScript",
    "FastAPI",
    "Kafka",
    "Redis",
    "SQL",
}


def _corpus(facts: list[dict[str, Any]]) -> str:
    parts = []
    for fact in facts:
        for key in ("title", "detail", "organization", "role", "location", "metric", "scope", "source_quote", "evidence"):
            parts.append(str(fact.get(key) or ""))
        tags = fact.get("tags") or []
        if isinstance(tags, list):
            parts.extend(str(tag) for tag in tags)
        parts.extend([str(fact.get("start_date") or ""), str(fact.get("end_date") or "")])
    return " ".join(parts)


def _derived_years(facts: list[dict[str, Any]]) -> float:
    total = 0.0
    for fact in facts:
        if fact.get("kind") == "experience":
            total += date_range_years(str(fact.get("start_date") or ""), str(fact.get("end_date") or ""))
    return round(total, 1)


def _number_supported(number: str, corpus: str, facts: list[dict[str, Any]], text: str) -> bool:
    normalized = normalize_number(number)
    corpus_numbers = {normalize_number(item) for item in numbers_in(corpus)}
    if normalized in corpus_numbers or normalized in corpus:
        return True
    # Plain years are often expressed as "6+ years" while the fact has dates.
    if normalized.isdigit() and len(normalized) <= 2 and "year" in fold(text):
        derived = _derived_years(facts)
        if derived and abs(int(normalized) - round(derived)) <= 1:
            return True
    # Years in dates are allowed when they appear in start/end fields.
    if normalized.isdigit() and 1900 <= int(normalized) <= 2100:
        for fact in facts:
            if str(fact.get("start_date") or "").startswith(normalized) or str(fact.get("end_date") or "").startswith(normalized):
                return True
    return False


def _unknown_entities(text: str, corpus: str, allowed_extra: str) -> list[str]:
    if not re.search(r"[A-Za-z]", text):
        return []
    allowed = fold(corpus + " " + allowed_extra)
    tokens = re.findall(r"(?<![\w])[A-Z][A-Za-z0-9.+#-]{2,}", text)
    unknown = []
    for token in tokens:
        token = token.rstrip(".,;:!?")
        if token in _STOP:
            continue
        if fold(token) in allowed:
            continue
        if token.lower() in {"http", "https", "www", "com", "org", "israel", "tel", "aviv"}:
            continue
        unknown.append(token)
    return unknown


def validate_claim(
    text: str,
    fact_ids: list[str],
    facts_by_id: dict[str, dict[str, Any]],
    *,
    allowed_extra: str = "",
    allow_extra_numbers: bool = False,
) -> tuple[str, list[str], str]:
    """Returns (validation, reasons, explanation)."""

    facts = [facts_by_id[fact_id] for fact_id in fact_ids if fact_id in facts_by_id]
    if not facts:
        return "rejected", ["no_evidence"], "This sentence has no linked fact."
    corpus = fold(_corpus(facts))
    extra_numbers = (
        {normalize_number(item) for item in numbers_in(allowed_extra)} if allow_extra_numbers else set()
    )
    missing_numbers = [
        number
        for number in numbers_in(text)
        if normalize_number(number) not in extra_numbers and not _number_supported(number, corpus, facts, text)
    ]
    if missing_numbers:
        return (
            "rejected",
            ["number_not_in_fact"],
            f"This number is not supported by the linked facts: {', '.join(missing_numbers[:3])}.",
        )
    unknown = _unknown_entities(text, corpus, allowed_extra)
    if unknown:
        return (
            "needs_review",
            ["entity_needs_review"],
            "These names are not in the linked facts: " + ", ".join(unknown[:4]) + ". Confirm or reword.",
        )
    return "grounded", [], "Grounded by the linked facts."

"""Deterministic requirement extraction from a posting."""

from __future__ import annotations

import re
from html import unescape
from typing import Any

from ..text import fold, normalize_space, strip_bullet
from .lexicon import find_skills

_MUST = (
    "must ",
    "must have",
    "required",
    "requirement",
    "minimum",
    "at least",
    "need ",
    "needs ",
    "proven",
    "hands-on",
    "years of",
    "years'",
    "חובה",
    "נדרש",
    "נדרשת",
    "הכרחי",
)
_NICE = (
    "advantage",
    "plus",
    "preferred",
    "nice to have",
    "desirable",
    "bonus",
    "יתרון",
    "רצוי",
    "עדיף",
)
_SKIP = (
    "equal opportunity",
    "apply now",
    "privacy policy",
    "social security",
    "background check",
    "we are an equal",
    "הזדמנות שווה",
)
_SOFT = (
    "team player",
    "ownership",
    "collaboration",
    "collaborate",
    "cross-functional",
    "communication",
    "curious",
    "enthusiastic",
    "proactive",
    "self-starter",
    "problem solver",
    "attention to detail",
    "interpersonal",
    "go-to",
    "all-in",
    "employee obsessed",
    "customer obsessed",
    "ability to work",
    "work well with",
    "stakeholders",
)
_REQUIREMENT_CUES = (
    "experience with",
    "experience in",
    "proficiency",
    "proficient",
    "knowledge of",
    "understanding of",
    "familiarity",
    "hands-on",
    "background in",
    "degree in",
    "skilled in",
    "expertise",
    "strong ",
    "plus",
    "advantage",
)
_NON_REQUIREMENT = (
    "our stack",
    "our product",
    "our core product",
    "ceo",
    "we provide",
    "company description",
)
_HEADINGS = {
    "requirements": ("requirement", "qualifications", "what you bring", "you have", "must have", "דרישות", "כישורים"),
    "responsibilities": ("responsibility", "what you will do", "you will", "the role", "תפקיד", "אחריות"),
    "about": ("about us", "about the team", "company", "עלינו", "החברה"),
    "benefits": ("benefits", "perks", "what we offer", "הטבות"),
}


def _section_for(line: str, current: str) -> str:
    lowered = fold(line)
    if len(line) < 80:
        for section, needles in _HEADINGS.items():
            if any(needle in lowered for needle in needles):
                return section
    return current


def _sentences(line: str) -> list[str]:
    if len(line) <= 220:
        return [line]
    parts = re.split(r"(?<=[.!?])\s+", line)
    return [part.strip() for part in parts if part.strip()]


def extract_requirements(description: str, profile_skills: list[str] | None = None) -> list[dict[str, Any]]:
    raw = description or ""
    raw = re.sub(r"</?(?:li|p|div|h[1-6]|tr)[^>]*>|<br\s*/?>", "\n", raw, flags=re.IGNORECASE)
    text = unescape(re.sub(r"<[^>]+>", " ", raw)).replace("\xa0", " ")
    lines = [normalize_space(strip_bullet(line)) for line in text.splitlines()]
    section = "description"
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line in lines:
        if not line:
            continue
        section = _section_for(line, section)
        for sentence in _sentences(line):
            lowered = fold(sentence)
            if len(sentence) < 12:
                continue
            if section == "benefits" and not any(cue in lowered for cue in _MUST + _NICE):
                continue
            if any(skip in lowered for skip in _SKIP):
                continue
            if any(token in lowered for token in _SOFT):
                continue
            if any(token in lowered for token in _NON_REQUIREMENT):
                continue
            skills = find_skills(sentence, profile_skills or [])
            if skills:
                has_cue = any(cue in lowered for cue in _MUST + _NICE + _REQUIREMENT_CUES)
                if not has_cue and section not in {"requirements", "skills"}:
                    continue
                if section == "responsibilities" and not any(cue in lowered for cue in _MUST + _NICE):
                    continue
            if not skills:
                # Keep must-have statements without a known skill only if they are
                # about a constraint the matcher can still show as context.
                if not any(cue in lowered for cue in _MUST):
                    continue
                if not any(
                    word in lowered
                    for word in ("year", "degree", "language", "hebrew", "english", "authorization", "visa", "שנים", "תואר", "שפה")
                ):
                    continue
                kind = "must_have"
                skill = ""
                weight = 2.0
            else:
                if any(cue in lowered for cue in _MUST):
                    kind = "must_have"
                    weight = 3.0
                elif any(cue in lowered for cue in _NICE):
                    kind = "nice_to_have"
                    weight = 1.0
                elif section == "responsibilities":
                    kind = "responsibility"
                    weight = 0.5
                else:
                    kind = "nice_to_have"
                    weight = 0.75
                skill = skills[0][0]
            key = fold(sentence)
            if key in seen:
                continue
            seen.add(key)
            results.append(
                {
                    "kind": kind,
                    "text": sentence,
                    "skill": skill,
                    "quote": sentence,
                    "section": section,
                    "offset": text.find(sentence),
                    "weight": weight,
                }
            )
            if len(results) >= 80:
                return results
    return results


def years_required(description: str) -> int:
    matches = re.findall(r"(\d{1,2})\s*\+?\s*(?:years?|שנים|שנות)", fold(description or ""))
    values = [int(value) for value in matches if value.isdigit()]
    return min(values) if values else 0

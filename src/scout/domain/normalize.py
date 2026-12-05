"""Normalize raw postings into Scout's canonical job shape."""

from __future__ import annotations

import re
from typing import Any

from .text import (
    canonical_job_key,
    fingerprint,
    fold,
    html_to_text,
    normalize_space,
    normalize_text,
)

_CURRENCY = {"₪": "ILS", "ש״ח": "ILS", "nis": "ILS", "ils": "ILS", "$": "USD", "usd": "USD", "€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP"}
_PERIODS = [
    (("per month", "monthly", "month", "לחודש", "חודשי", "/mo"), "month"),
    (("per year", "annual", "yearly", "שנתי", "/yr", "year"), "year"),
    (("per hour", "hourly", "/hr", "hour"), "hour"),
    (("per day", "daily", "day"), "day"),
]


def parse_salary(text: str) -> dict[str, Any]:
    raw = text or ""
    currency = ""
    for symbol, code in _CURRENCY.items():
        if symbol in raw.lower():
            currency = code
            break
    period = ""
    lowered = fold(raw)
    for needles, value in _PERIODS:
        if any(needle.lower() in lowered for needle in needles):
            period = value
            break
    numbers = re.findall(r"\d[\d,.]*\s*[kKmM]?", raw)
    values: list[float] = []
    for number in numbers[:2]:
        cleaned = number.replace(",", "").strip()
        multiplier = 1.0
        if cleaned.lower().endswith("k"):
            multiplier = 1000.0
            cleaned = cleaned[:-1]
        elif cleaned.lower().endswith("m"):
            multiplier = 1_000_000.0
            cleaned = cleaned[:-1]
        try:
            values.append(float(cleaned) * multiplier)
        except ValueError:
            continue
    if not values:
        return {}
    low = min(values)
    high = max(values)
    return {
        "salary_min": low,
        "salary_max": high,
        "salary_currency": currency,
        "salary_period": period,
    }


def detect_remote(text: str, location: str = "") -> str:
    combined = fold(f"{text} {location}")
    if any(word in combined for word in ("hybrid", "היברידי", "היברידית", "משולב")):
        return "hybrid"
    if any(
        word in combined
        for word in ("fully remote", "remote", "work from home", "work-from-home", "מהבית", "עבודה מרחוק")
    ):
        return "remote"
    if any(word in combined for word in ("on-site", "onsite", "in office", "משרד", "במשרד")):
        return "onsite"
    return "unknown"


def detect_employment(text: str) -> str:
    combined = fold(text)
    if "intern" in combined or "התמחות" in combined:
        return "internship"
    if "part-time" in combined or "part time" in combined or "משרה חלקית" in combined:
        return "part_time"
    if "contract" in combined or "freelance" in combined or "פרילנס" in combined:
        return "contract"
    if "full-time" in combined or "full time" in combined or "משרה מלאה" in combined:
        return "full_time"
    return "unknown"


def detect_seniority(title: str, text: str = "") -> str:
    combined = fold(f"{title} {text}")
    if any(word in combined for word in ("intern", "internship", "התמחות")):
        return "intern"
    if any(word in combined for word in ("principal", "distinguished")):
        return "principal"
    if any(word in combined for word in ("staff", "architect")):
        return "staff"
    if any(word in combined for word in ("director", "vp", "head of")):
        return "director"
    if any(word in combined for word in ("engineering manager", "team lead", "tech lead", "lead ")):
        return "lead"
    if any(word in combined for word in ("senior", "sr.", "בכיר")):
        return "senior"
    if any(word in combined for word in ("junior", "jr.", "graduate", "entry level")):
        return "junior"
    if any(word in combined for word in ("mid-level", "mid level")):
        return "mid"
    return "unknown"


def detect_visa(text: str) -> str:
    lowered = fold(text)
    if any(
        phrase in lowered
        for phrase in (
            "no visa sponsorship",
            "unable to sponsor",
            "without sponsorship",
            "לא מספקים ספונסרשיפ",
            "אין ספונסרשיפ",
        )
    ):
        return "no"
    if any(
        phrase in lowered
        for phrase in ("visa sponsorship", "sponsorship available", "we sponsor", "ספונסרשיפ", "אשרת עבודה")
    ):
        return "yes"
    if any(
        phrase in lowered
        for phrase in ("must be authorized", "authorized to work", "work authorization", "אישור עבודה")
    ):
        return "required"
    return "unknown"


def detect_language(text: str) -> str:
    hebrew = sum(1 for ch in text if "\u0590" <= ch <= "\u05ff")
    latin = sum(1 for ch in text if "a" <= ch.lower() <= "z")
    if hebrew > 20 and hebrew > latin * 0.4:
        return "he"
    if latin > 40:
        return "en"
    return ""


def infer_location(location: str, cities: list[dict[str, Any]], default_country: str = "") -> tuple[str, str, str]:
    folded = fold(location)
    for entry in cities:
        names = [entry.get("name", "")] + list(entry.get("aliases", []))
        for name in names:
            if name and fold(name) in folded:
                return "", str(entry["name"]), str(entry.get("country", default_country))
    country = default_country
    if any(token in folded for token in ("israel", "ישראל", "il")):
        country = "IL"
    parts = [part.strip() for part in re.split(r"[,/|]", location) if part.strip()]
    city = parts[0] if parts else ""
    return location, city, country


def normalize_job(raw: Any, source: dict[str, Any], pack: dict[str, Any] | None = None) -> dict[str, Any]:
    pack = pack or {}
    description_html = getattr(raw, "description_html", "") or ""
    description_text = getattr(raw, "description_text", "") or ""
    if description_html and not description_text:
        description_text = html_to_text(description_html)
    description_text = normalize_text(description_text)
    title = normalize_space(getattr(raw, "title", "") or "Untitled role")
    company = normalize_space(getattr(raw, "company", "") or source.get("name", ""))
    location = normalize_space(getattr(raw, "location", "") or "")
    cities = pack.get("cities", []) if isinstance(pack, dict) else []
    full_location, city, country = infer_location(location, cities, str(pack.get("default_country", "")))
    if not country and source.get("country_codes"):
        country = str(source["country_codes"][0])
    salary = {
        "salary_min": getattr(raw, "salary_min", None),
        "salary_max": getattr(raw, "salary_max", None),
        "salary_currency": getattr(raw, "salary_currency", "") or "",
        "salary_period": getattr(raw, "salary_period", "") or "",
    }
    parsed = parse_salary(description_text)
    for key, value in parsed.items():
        if not salary.get(key):
            salary[key] = value
    remote_hint = getattr(raw, "remote_hint", "") or ""
    remote_mode = remote_hint or detect_remote(description_text, location)
    if remote_mode == "unknown" and not location:
        remote_mode = "unknown"
    language = getattr(raw, "language", "") or detect_language(description_text)
    visa = detect_visa(description_text)
    employment = getattr(raw, "employment_type", "") or detect_employment(description_text)
    return {
        "external_id": getattr(raw, "external_id", ""),
        "title": title,
        "company": company,
        "company_slug": fold(company).replace(" ", "-")[:80],
        "location": full_location or location,
        "city": city,
        "country": country,
        "remote_mode": remote_mode,
        "employment_type": employment,
        "seniority": detect_seniority(title, description_text),
        "description_md": description_text,
        "description_text": description_text,
        "language": language,
        **salary,
        "visa_sponsorship": visa,
        "url": getattr(raw, "url", "") or "",
        "apply_url": getattr(raw, "apply_url", "") or getattr(raw, "url", "") or "",
        "posted_at": getattr(raw, "posted_at", None),
        "expires_at": None,
        "canonical_key": canonical_job_key(title, company, full_location or location),
        "fingerprint": fingerprint(title, company, city),
    }

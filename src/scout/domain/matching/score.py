"""Deterministic, explainable matching."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from ..clock import date_range_years
from ..text import fold, sentence_around, words
from .extract import years_required
from .lexicon import find_skills, skill_label
from .relevance import location_kind, title_is_relevant

LEVELS = {
    "intern": 0,
    "junior": 1,
    "mid": 2,
    "senior": 3,
    "staff": 4,
    "principal": 5,
    "lead": 6,
    "manager": 6,
    "director": 7,
    "unknown": -1,
}
LANGUAGE_LEVELS = {"basic": 1, "conversational": 2, "professional": 3, "fluent": 4, "native": 5}


@dataclass
class Component:
    key: str
    label: str
    weight: int
    awarded: int
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "weight": self.weight,
            "awarded": self.awarded,
            "max": self.weight,
            "detail": self.detail,
        }


@dataclass
class MatchResult:
    score: int
    potential: int
    verdict: str
    must_have_pass: bool
    blocked_reason: str
    summary: str
    components: list[Component] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    signals: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "potential": self.potential,
            "verdict": self.verdict,
            "must_have_pass": self.must_have_pass,
            "blocked_reason": self.blocked_reason,
            "summary": self.summary,
            "components": [component.as_dict() for component in self.components],
            "evidence": self.evidence,
            "signals": self.signals,
            "matcher": "rules-v1",
        }


def _fact_text(fact: dict[str, Any]) -> str:
    tags = fact.get("tags") or []
    tags_text = " ".join(str(tag) for tag in tags) if isinstance(tags, list) else str(tags)
    return " ".join(
        str(fact.get(key) or "")
        for key in ("title", "detail", "organization", "role", "metric", "scope", "source_quote")
    ) + " " + tags_text


def _profile_skills(facts: list[dict[str, Any]]) -> list[str]:
    return [str(fact.get("title", "")) for fact in facts if fact.get("kind") == "skill" and fact.get("title")]


def find_fact_for_skill(skill: str, facts: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not skill:
        return None
    wanted = fold(skill)
    matches = []
    for fact in facts:
        found = {key for key, _alias in find_skills(_fact_text(fact), [skill])}
        if wanted in found or skill in found:
            matches.append(fact)
    if not matches:
        return None
    matches.sort(key=lambda fact: (1 if fact.get("verified") else 0, str(fact.get("end_date") or ""), str(fact.get("updated_at") or "")), reverse=True)
    return matches[0]


def _years_from_facts(facts: list[dict[str, Any]]) -> float:
    total = 0.0
    for fact in facts:
        if fact.get("kind") != "experience":
            continue
        years = date_range_years(str(fact.get("start_date") or ""), str(fact.get("end_date") or ""))
        if years:
            total += years
            continue
        text = " ".join(
            str(fact.get(key) or "")
            for key in ("title", "source_quote", "detail")
        )
        explicit = re.search(r"(\d+)\s*years?(?:\s*(\d+)\s*months?)?", text, re.IGNORECASE)
        if explicit:
            total += int(explicit.group(1)) + (int(explicit.group(2) or 0) / 12)
            continue
        found = [int(value) for value in re.findall(r"\b(19\d{2}|20\d{2})\b", text)]
        if found:
            start = min(found)
            end = datetime.now(UTC).year if "present" in text.lower() else max(found)
            total += max(0, end - start)
    return round(total, 1)


def _level(value: str) -> int:
    return LEVELS.get(value, -1)


def _salary_monthly(value: float | None, period: str) -> float | None:
    if value is None:
        return None
    if period == "month":
        return value
    if period == "year":
        return value / 12
    if period == "day":
        return value * 21
    if period == "hour":
        return value * 160
    return value


def _target_roles(prefs: dict[str, Any]) -> list[str]:
    roles: list[str] = []
    for item in prefs.get("target_roles") or []:
        if isinstance(item, dict):
            title = str(item.get("title", "")).strip()
            if title:
                roles.append(title)
            for alias in item.get("aliases") or []:
                if str(alias).strip():
                    roles.append(str(alias))
        elif isinstance(item, str) and item.strip():
            roles.append(item.strip())
    return roles


def _role_score(job_title: str, prefs: dict[str, Any]) -> tuple[int, str]:
    roles = _target_roles(prefs)
    if not roles:
        return 6, "No target roles configured; neutral role score."
    title = fold(job_title)
    if not title_is_relevant(job_title, prefs):
        return 0, "Title is outside your target role family."
    for role in roles:
        folded = fold(role)
        if folded and (folded in title or title in folded):
            return 10, f"Title matches target role “{role}”."
    title_words = set(words(job_title))
    for role in roles:
        if set(words(role)) & title_words:
            return 7, f"Adjacent to target role “{role}”."
    if "engineer" in title and any("engineer" in fold(role) for role in roles):
        return 5, "Same function, different title."
    return 2, "Title is not close to the configured target roles."


def _location(
    job: dict[str, Any], profile_data: dict[str, Any]
) -> tuple[int, list[dict[str, Any]], str]:
    prefs = profile_data.get("preferences", {})
    allowed = [str(item) for item in (prefs.get("locations") or [])]
    remote_modes = [str(item) for item in (prefs.get("remote_modes") or [])]
    city = str(job.get("city") or "")
    location_text = f"{job.get('location') or ''} {city}".lower()
    mode = str(job.get("remote_mode") or "unknown")
    evidence: list[dict[str, Any]] = []
    kind = location_kind(job)
    if kind == "israel":
        if city and allowed and any(
            fold(item) in fold(city) or fold(city) in fold(item) for item in allowed
        ):
            return 15, evidence, f"{city} is in your preferred locations."
        label = city or str(job.get("location") or "This role")
        return 13, evidence, f"{label} is in Israel but not in your preferred cities; treated as nearby."
    if kind == "foreign":
        if mode == "remote":
            evidence.append(
                {
                    "kind": "location",
                    "polarity": "risk",
                    "job_quote": job.get("location", ""),
                    "explanation": "Remote role outside Israel may still require work authorization or timezone fit.",
                    "weight": -6,
                }
            )
            return 4, evidence, "Remote, but outside Israel."
        evidence.append(
            {
                "kind": "location",
                "polarity": "risk",
                "job_quote": job.get("location", ""),
                "explanation": "Role is outside Israel while relocation is disabled.",
                "weight": -15,
            }
        )
        return 0, evidence, "Location conflicts with your relocation constraint."
    if mode == "remote" and (not remote_modes or mode in remote_modes):
        evidence.append(
            {
                "kind": "location",
                "polarity": "risk",
                "job_quote": location_text,
                "explanation": "Remote role with no clear country; confirm timezone and authorization.",
                "weight": -4,
            }
        )
        return 7, evidence, "Remote, but location is not fully specified."
    if not location_text.strip():
        return 8, evidence, "Location is not specified."
    return 8, evidence, "Location is not fully specified."


def _authorization(
    job: dict[str, Any], profile_data: dict[str, Any]
) -> tuple[int, list[dict[str, Any]], str]:
    constraints = profile_data.get("constraints", {})
    auth = [str(item) for item in (constraints.get("work_authorization") or [])]
    needs_visa = [str(item) for item in (constraints.get("needs_visa_countries") or [])]
    country = str(job.get("country") or "")
    profile_country = str((profile_data.get("profile") or {}).get("country") or "")
    visa = str(job.get("visa_sponsorship") or "unknown")
    evidence: list[dict[str, Any]] = []
    if country and country in auth:
        return 5, evidence, f"You declared work authorization in {country}."
    if not auth and location_kind(job) == "israel" and profile_country in {"", "IL"}:
        return 5, evidence, "Work authorization not set; treated as neutral for a role in your country. Confirm before applying."
    if not country:
        return 2, evidence, "Job country is unknown; authorization cannot be checked."
    if visa == "yes":
        return 4, evidence, "The posting signals visa sponsorship."
    if visa == "no" or country in needs_visa:
        evidence.append(
            {
                "kind": "authorization",
                "polarity": "risk",
                "job_quote": job.get("description_text", "")[:300],
                "explanation": f"The role requires existing authorization in {country} and you do not have it.",
                "weight": -5,
            }
        )
        return 0, evidence, f"No sponsorship for {country}."
    evidence.append(
        {
            "kind": "authorization",
            "polarity": "risk",
            "job_quote": "",
            "explanation": f"Authorization/sponsorship in {country} is not stated; confirm before applying.",
            "weight": -2,
        }
    )
    return 2, evidence, f"Authorization in {country} is unknown."


def _salary(
    job: dict[str, Any], profile_data: dict[str, Any]
) -> tuple[int, list[dict[str, Any]], str]:
    prefs = profile_data.get("preferences", {})
    floor = prefs.get("min_salary")
    expected_currency = str(prefs.get("salary_currency") or "")
    if floor is None:
        return 5, [], "No salary floor set; neutral, not a match signal."
    low = job.get("salary_min")
    high = job.get("salary_max")
    currency = str(job.get("salary_currency") or "")
    period = str(job.get("salary_period") or "")
    plausible = True
    if low is not None or high is not None:
        values = [float(value) for value in (low, high) if value is not None]
        if period in {"year", "month"} and values and max(values) < 1000:
            plausible = False
    if low is None and high is None or not plausible:
        return 4, [
            {
                "kind": "salary",
                "polarity": "risk",
                "job_quote": "",
                "explanation": "The posting does not state a usable salary; confirm it meets your floor.",
                "weight": -4,
            }
        ], "Salary is missing or unclear."
    if expected_currency and currency and currency != expected_currency:
        return 4, [
            {
                "kind": "salary",
                "polarity": "risk",
                "job_quote": "",
                "explanation": f"Salary is in {currency}, not {expected_currency}; no implicit FX conversion.",
                "weight": -4,
            }
        ], f"Salary currency ({currency}) differs from your floor currency."
    monthly_high = _salary_monthly(high if high is not None else low, period)
    monthly_low = _salary_monthly(low if low is not None else high, period)
    floor_value = float(floor)
    if monthly_high is not None and monthly_high >= floor_value:
        return 10, [], "Salary range meets your floor."
    if monthly_low is not None and monthly_low >= floor_value:
        return 10, [], "Salary range meets your floor."
    if monthly_high is not None and monthly_high >= floor_value * 0.85:
        return 2, [
            {
                "kind": "salary",
                "polarity": "risk",
                "job_quote": "",
                "explanation": "Salary is slightly below your floor; decide whether to negotiate.",
                "weight": -8,
            }
        ], "Salary is slightly below your floor."
    return 0, [
        {
            "kind": "salary",
            "polarity": "risk",
            "job_quote": "",
            "explanation": "Salary is below your floor.",
            "weight": -10,
        }
    ], "Salary is below your floor."


def _language(
    job: dict[str, Any], profile_data: dict[str, Any], requirements: list[dict[str, Any]]
) -> tuple[int, list[dict[str, Any]], str]:
    prefs = profile_data.get("preferences", {})
    languages = prefs.get("languages") or []
    known = {fold(str(item.get("name", ""))): str(item.get("level", "professional")) for item in languages if isinstance(item, dict)}
    required = []
    for req in requirements:
        if req.get("skill") in {"hebrew", "english", "arabic", "russian", "spanish", "french", "german"}:
            required.append(str(req["skill"]))
    if not required:
        return 5, [], "No explicit language requirement."
    evidence: list[dict[str, Any]] = []
    missing = [language for language in set(required) if language not in known]
    if missing:
        evidence.append(
            {
                "kind": "language",
                "polarity": "gap",
                "job_quote": next((req["quote"] for req in requirements if req.get("skill") in missing), ""),
                "explanation": f"No profile language evidence for {', '.join(sorted(missing))}.",
                "weight": -5,
            }
        )
        return 1, evidence, f"Language gap: {', '.join(sorted(missing))}."
    return 5, evidence, f"Language requirement covered ({', '.join(sorted(set(required)))})."


def score_job(
    job: dict[str, Any],
    requirements: list[dict[str, Any]],
    facts: list[dict[str, Any]],
    profile_data: dict[str, Any],
) -> MatchResult:
    prefs = profile_data.get("preferences", {})
    constraints = profile_data.get("constraints", {})
    profile_skills = _profile_skills(facts)
    evidence: list[dict[str, Any]] = []
    blockers: list[str] = []

    skill_requirements = [req for req in requirements if req.get("skill")]
    [req for req in skill_requirements if req.get("kind") == "must_have"]
    total_weight = sum(float(req.get("weight", 1)) for req in skill_requirements)
    supported_weight = 0.0
    missing_must: list[dict[str, Any]] = []
    seen_skills: set[str] = set()
    for req in skill_requirements:
        skill = str(req.get("skill") or "")
        if skill in seen_skills:
            supported_weight += float(req.get("weight", 1)) * 0.5
            continue
        seen_skills.add(skill)
        fact = find_fact_for_skill(skill, facts)
        if fact:
            supported_weight += float(req.get("weight", 1))
            evidence.append(
                {
                    "requirement_id": req.get("id"),
                    "skill": skill,
                    "kind": str(req.get("kind") or "nice_to_have"),
                    "polarity": "support",
                    "job_quote": req.get("quote", req.get("text", "")),
                    "job_section": req.get("section", ""),
                    "fact_id": fact.get("id"),
                    "fact_quote": sentence_around(_fact_text(fact), skill),
                    "weight": float(req.get("weight", 1)),
                    "explanation": f"Your profile has evidence of {skill_label(skill)}.",
                }
            )
        else:
            if req.get("kind") == "must_have":
                missing_must.append(req)
            evidence.append(
                {
                    "requirement_id": req.get("id"),
                    "skill": skill,
                    "kind": str(req.get("kind") or "nice_to_have"),
                    "polarity": "gap",
                    "job_quote": req.get("quote", req.get("text", "")),
                    "job_section": req.get("section", ""),
                    "fact_id": None,
                    "fact_quote": "",
                    "weight": -float(req.get("weight", 1)),
                    "explanation": f"No profile fact mentions {skill_label(skill)}.",
                }
            )

    skills_awarded = round(35 * (supported_weight / total_weight)) if total_weight else 21
    skills_detail = (
        f"{len([e for e in evidence if e['polarity'] == 'support'])} of {len(skill_requirements)} "
        "identified requirements supported."
        if total_weight
        else "No identifiable skill requirements; neutral score."
    )

    years_facts = _years_from_facts(facts)
    required_years = years_required(str(job.get("description_text") or ""))
    job_level = _level(str(job.get("seniority") or "unknown"))
    target_levels = [str(item) for item in (prefs.get("seniority") or [])]
    if target_levels:
        target = max(_level(item) for item in target_levels)
        if job_level < 0:
            if years_facts >= 5:
                exp_awarded = 18
            elif years_facts >= 3:
                exp_awarded = 14
            elif years_facts >= 1:
                exp_awarded = 12
            else:
                exp_awarded = 10
            if years_facts:
                exp_detail = f"Seniority not stated; your facts show about {years_facts} years, so experience scores {exp_awarded}/20."
            else:
                exp_detail = "Seniority not stated and no dated experience found; neutral 10/20. Add dates to your experience facts."
        else:
            diff = job_level - target
            if diff <= 0:
                exp_awarded = 20
                exp_detail = f"Role seniority ({job.get('seniority')}) is within your target."
            elif diff == 1:
                exp_awarded = 14
                exp_detail = "One level above your target; a stretch."
            elif diff == 2:
                exp_awarded = 8
                exp_detail = "Two levels above your target."
            else:
                exp_awarded = 4
                exp_detail = "Seniority is far above your target."
    else:
        exp_awarded = 10
        exp_detail = "No seniority preference set; neutral 10/20."
    if required_years and years_facts and years_facts + 1 < required_years:
        exp_awarded = max(4, exp_awarded - 6)
        exp_detail += f" Posting asks for {required_years} years; your facts show about {years_facts}."

    role_awarded, role_detail = _role_score(str(job.get("title") or ""), prefs)
    location_awarded, location_evidence, location_detail = _location(job, profile_data)
    salary_awarded, salary_evidence, salary_detail = _salary(job, profile_data)
    language_awarded, language_evidence, language_detail = _language(job, profile_data, requirements)
    auth_awarded, auth_evidence, auth_detail = _authorization(job, profile_data)
    evidence.extend(location_evidence + salary_evidence + language_evidence + auth_evidence)

    if location_awarded == 0 and "conflicts" in location_detail:
        blockers.append(location_detail)
    if auth_awarded == 0 and "sponsorship" in auth_detail:
        blockers.append(auth_detail)

    components = [
        Component("skills", "Skills", 35, skills_awarded, skills_detail),
        Component("experience", "Experience", 20, exp_awarded, exp_detail),
        Component("role", "Role", 10, role_awarded, role_detail),
        Component("location", "Location", 15, location_awarded, location_detail),
        Component("salary", "Salary", 10, salary_awarded, salary_detail),
        Component("language", "Language", 5, language_awarded, language_detail),
        Component("authorization", "Authorization", 5, auth_awarded, auth_detail),
    ]
    potential = min(100, sum(component.awarded for component in components))
    low_skill = bool(skill_requirements) and skills_awarded < 12
    if role_awarded == 0:
        potential = min(potential, 45)
    if location_awarded == 0:
        potential = min(potential, 45)
    if low_skill:
        potential = min(potential, 45)
    must_have_pass = not missing_must
    ready = min(potential, 49) if not must_have_pass else potential
    if role_awarded == 0:
        ready = min(ready, 35)
    if location_awarded == 0:
        ready = min(ready, 35)
    if low_skill:
        ready = min(ready, 44)
    blocked_reason = "; ".join(dict.fromkeys(blockers))
    if blocked_reason:
        verdict = "blocked"
    elif ready >= 80:
        verdict = "strong"
    elif ready >= 65:
        verdict = "good"
    elif ready >= 45:
        verdict = "stretch"
    else:
        verdict = "poor"

    support_skills = []
    for item in evidence:
        if item.get("polarity") == "support" and item.get("kind") in {"must_have", "nice_to_have"}:
            label = skill_label(str(item.get("explanation", "")).removeprefix("Your profile has evidence of ").rstrip("."))
            if label not in support_skills:
                support_skills.append(label)
    if blocked_reason:
        summary = f"Blocked: {blocked_reason}."
    elif missing_must:
        labels = [skill_label(str(req.get("skill") or "")) for req in missing_must[:2]]
        summary = f"One must-have gap: {', '.join(labels)}."
        if support_skills:
            summary += f" Strong on {', '.join(support_skills[:2])}."
    elif support_skills:
        summary = f"Strong match on {', '.join(support_skills[:3])}."
    elif skill_requirements:
        summary = (
            f"No skill evidence in your facts for {len(skill_requirements)} requirements. "
            "The score comes mostly from location, seniority and salary, not from skills."
        )
    else:
        summary = "No strong skill evidence found; review the posting manually."
    risks = [item for item in evidence if item.get("polarity") == "risk"]
    if risks and not blocked_reason:
        risk_labels = [str(item.get("explanation", "")).split(";")[0].rstrip(".") for item in risks[:2]]
        if risk_labels:
            summary += f" Risks: {'; '.join(risk_labels)}."

    return MatchResult(
        score=ready,
        potential=potential,
        verdict=verdict,
        must_have_pass=must_have_pass,
        blocked_reason=blocked_reason,
        summary=summary,
        components=components,
        evidence=evidence[:40],
        signals={
            "years_experience": years_facts,
            "years_required": required_years,
            "job_seniority": job.get("seniority"),
            "profile_skills": profile_skills,
            "constraints": constraints,
        },
    )

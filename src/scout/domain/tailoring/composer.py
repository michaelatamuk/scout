"""Deterministic CV and cover-letter composition from facts."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Any

from ..clock import date_range_years
from ..text import fold, normalize_space, truncate, words
from .claims import validate_claim

COMMON = {
    "with",
    "from",
    "that",
    "this",
    "your",
    "their",
    "have",
    "will",
    "work",
    "role",
    "team",
    "using",
    "across",
    "years",
    "experience",
}


@dataclass
class Composed:
    title: str
    content_md: str
    content_html: str
    claims: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _fact_text(fact: dict[str, Any]) -> str:
    return " ".join(
        str(fact.get(key) or "")
        for key in ("title", "detail", "organization", "role", "metric", "scope", "source_quote")
    )


def _fact_ref(fact: dict[str, Any]) -> dict[str, Any]:
    return {"id": fact.get("id"), "quote": truncate(str(fact.get("source_quote") or fact.get("detail") or fact.get("title") or ""), 300), "updated_at": fact.get("updated_at", "")}


def _score_fact(fact: dict[str, Any], job_text: str) -> float:
    tokens = set(words(job_text))
    fact_tokens = set(words(_fact_text(fact)))
    overlap = len(tokens & fact_tokens)
    score = overlap * 1.5
    if fact.get("verified"):
        score += 2
    if fact.get("metric"):
        score += 1.5
    if fact.get("end_date"):
        score += 1
    if len(str(fact.get("detail") or "")) > 40:
        score += 0.5
    return score


def _experience_facts(facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    experiences = [fact for fact in facts if fact.get("kind") == "experience"]
    experiences.sort(key=lambda fact: str(fact.get("start_date") or ""), reverse=True)
    return experiences[:4]


def _achievements_for(experience_id: str, facts: list[dict[str, Any]], job_text: str, limit: int = 3) -> list[dict[str, Any]]:
    achievements = [
        fact for fact in facts if fact.get("kind") == "achievement" and str(fact.get("parent_id") or "") == experience_id
    ]
    achievements.sort(key=lambda fact: _score_fact(fact, job_text), reverse=True)
    return achievements[:limit]


def _skill_facts(facts: list[dict[str, Any]], job_text: str) -> list[dict[str, Any]]:
    skills = [fact for fact in facts if fact.get("kind") == "skill" and fact.get("title")]
    job_tokens = set(words(job_text))

    def score(fact: dict[str, Any]) -> float:
        title = fold(str(fact.get("title") or ""))
        return (5 if title in fold(job_text) else 0) + len(set(words(title)) & job_tokens) + (1 if fact.get("verified") else 0)

    skills.sort(key=score, reverse=True)
    return skills[:12]


def _claim(
    section: str,
    text: str,
    facts: list[dict[str, Any]],
    facts_by_id: dict[str, dict[str, Any]],
    allowed_extra: str,
    sort_order: int,
) -> dict[str, Any]:
    ids = [str(fact["id"]) for fact in facts if fact.get("id")]
    validation, reasons, explanation = validate_claim(
        text, ids, facts_by_id, allowed_extra=allowed_extra
    )
    return {
        "section": section,
        "text": text,
        "facts": [_fact_ref(fact) for fact in facts],
        "validation": validation,
        "reasons": reasons,
        "explanation": explanation,
        "source_quotes": [str(fact.get("source_quote") or "") for fact in facts if fact.get("source_quote")],
        "sort_order": sort_order,
    }


def _date_span(fact: dict[str, Any]) -> str:
    start = str(fact.get("start_date") or "")
    end = str(fact.get("end_date") or "Present")
    return f"{start}–{end}" if start else ""


def _years(facts: list[dict[str, Any]]) -> int:
    total = sum(
        date_range_years(str(fact.get("start_date") or ""), str(fact.get("end_date") or ""))
        for fact in facts
        if fact.get("kind") == "experience"
    )
    return max(0, int(round(total)))


def compose_cv(
    profile_data: dict[str, Any],
    facts: list[dict[str, Any]],
    job: dict[str, Any],
    requirements: list[dict[str, Any]],
    *,
    tone: str = "direct",
    length: str = "standard",
) -> Composed:
    profile = profile_data.get("profile", {})
    profile_data.get("preferences", {})
    job_text = " ".join(
        [str(job.get("title") or ""), str(job.get("company") or ""), str(job.get("description_text") or "")]
        + [str(req.get("quote") or req.get("text") or "") for req in requirements]
    )
    allowed_extra = " ".join(
        [
            str(profile.get("full_name") or ""),
            str(profile.get("headline") or ""),
            str(profile.get("location") or ""),
            str(job.get("company") or ""),
            str(job.get("title") or ""),
        ]
    )
    facts_by_id = {str(fact["id"]): fact for fact in facts if fact.get("id")}
    experiences = _experience_facts(facts)
    skills = _skill_facts(facts, job_text)
    years = _years(experiences)
    top_skill_names = [str(fact.get("title") or "") for fact in skills[:5]]
    summary_facts = experiences[:1] + skills[:3]
    summary_bits = []
    if profile.get("headline"):
        summary_bits.append(str(profile["headline"]))
    elif experiences:
        summary_bits.append(str(experiences[0].get("title") or "Professional"))
    if years:
        summary_bits.append(f"with {years}+ years of experience")
    if top_skill_names:
        summary_bits.append(f"across {', '.join(top_skill_names[:3])}")
    summary = " ".join(summary_bits).strip()
    if summary and not summary.endswith("."):
        summary += "."
    if not summary:
        summary = "Professional profile built from verified facts."

    claims: list[dict[str, Any]] = []
    order = 0
    summary_claim = _claim("summary", summary, summary_facts, facts_by_id, allowed_extra, order)
    order += 1
    claims.append(summary_claim)

    lines: list[str] = []
    lines.append(f"# {profile.get('full_name') or 'Your name'}")
    header = " · ".join(
        part
        for part in [
            str(profile.get("headline") or ""),
            str(profile.get("location") or ""),
            str(profile.get("email") or ""),
            str(profile.get("phone") or ""),
        ]
        if part
    )
    if header:
        lines.append(header)
    links = " · ".join(
        part for part in [str(profile.get("linkedin_url") or ""), str(profile.get("github_url") or ""), str(profile.get("website") or "")] if part
    )
    if links:
        lines.append(links)
    lines.extend(["", "## Summary", summary, "", "## Experience"])

    for experience in experiences:
        heading = " · ".join(
            part
            for part in [
                str(experience.get("title") or ""),
                str(experience.get("organization") or ""),
                _date_span(experience),
                str(experience.get("location") or ""),
            ]
            if part
        )
        lines.append(f"### {heading}")
        heading_claim = _claim("experience.heading", heading, [experience], facts_by_id, allowed_extra, order)
        order += 1
        claims.append(heading_claim)
        achievements = _achievements_for(str(experience["id"]), facts, job_text)
        if achievements:
            for achievement in achievements:
                text = normalize_space(str(achievement.get("detail") or achievement.get("title") or ""))
                metric = str(achievement.get("metric") or "").strip()
                if metric and metric.lower() not in fold(text):
                    text = f"{text} ({metric})"
                if not text:
                    continue
                lines.append(f"- {text}")
                claims.append(_claim("experience.bullet", text, [achievement], facts_by_id, allowed_extra, order))
                order += 1
        elif experience.get("detail"):
            text = normalize_space(str(experience["detail"]))
            lines.append(f"- {text}")
            claims.append(_claim("experience.bullet", text, [experience], facts_by_id, allowed_extra, order))
            order += 1
        lines.append("")

    if skills:
        lines.extend(["## Skills"])
        skills_text = " · ".join(str(fact.get("title") or "") for fact in skills)
        lines.append(skills_text)
        claims.append(_claim("skills", skills_text, skills, facts_by_id, allowed_extra, order))
        order += 1
        lines.append("")

    projects = [fact for fact in facts if fact.get("kind") == "project"]
    if projects:
        selected = sorted(projects, key=lambda fact: _score_fact(fact, job_text), reverse=True)[:2]
        if any(_score_fact(project, job_text) > 1 for project in selected):
            lines.extend(["## Projects"])
            for project in selected:
                heading = " · ".join(
                    part for part in [str(project.get("title") or ""), str(project.get("organization") or ""), str(project.get("url") or "")] if part
                )
                lines.append(f"### {heading}")
                claims.append(_claim("project.heading", heading, [project], facts_by_id, allowed_extra, order))
                order += 1
                if project.get("detail"):
                    lines.append(str(project["detail"]))
                    claims.append(_claim("project.detail", str(project["detail"]), [project], facts_by_id, allowed_extra, order))
                    order += 1

    education = [fact for fact in facts if fact.get("kind") == "education"]
    if education:
        lines.extend(["", "## Education"])
        for item in education[:2]:
            text = " · ".join(
                part
                for part in [
                    str(item.get("organization") or ""),
                    str(item.get("title") or ""),
                    _date_span(item),
                ]
                if part
            )
            lines.append(text)
            claims.append(_claim("education", text, [item], facts_by_id, allowed_extra, order))
            order += 1

    languages = [fact for fact in facts if fact.get("kind") == "language"]
    if languages:
        lines.extend(["", "## Languages"])
        text = " · ".join(
            f"{item.get('title')}" + (f" — {item.get('detail')}" if item.get("detail") else "")
            for item in languages
        )
        lines.append(text)
        claims.append(_claim("languages", text, languages, facts_by_id, allowed_extra, order))

    content = "\n".join(lines).strip() + "\n"
    warnings = []
    if not skills:
        warnings.append("No skill facts; the Skills section is omitted.")
    if not experiences:
        warnings.append("No experience facts; the Experience section is empty.")
    if len(claims) > 20:
        warnings.append("Many claims; consider a shorter CV for this role.")
    return Composed(
        title=f"CV — {job.get('title')} — {job.get('company')}",
        content_md=content,
        content_html=md_to_html(content),
        claims=claims,
        warnings=warnings,
    )


def compose_cover_letter(
    profile_data: dict[str, Any],
    facts: list[dict[str, Any]],
    job: dict[str, Any],
    requirements: list[dict[str, Any]],
    *,
    tone: str = "direct",
    length: str = "standard",
) -> Composed:
    profile = profile_data.get("profile", {})
    job_text = " ".join([str(job.get("title") or ""), str(job.get("company") or ""), str(job.get("description_text") or "")])
    allowed_extra = " ".join(
        [str(profile.get("full_name") or ""), str(job.get("company") or ""), str(job.get("title") or "")]
    )
    facts_by_id = {str(fact["id"]): fact for fact in facts if fact.get("id")}
    experiences = _experience_facts(facts)
    skills = _skill_facts(facts, job_text)
    achievements = [
        fact for fact in facts if fact.get("kind") == "achievement"
    ]
    achievements.sort(key=lambda fact: _score_fact(fact, job_text), reverse=True)
    selected = achievements[:2] or experiences[:1]
    top_skills = ", ".join(str(fact.get("title") or "") for fact in skills[:4])
    company = str(job.get("company") or "your team")
    raw_title = str(job.get("title") or "this role")
    title = re.sub(r"\s*[-–—]?\s*(?:req(?:uisition)?\s*)?\d{3,}\s*$", "", raw_title).strip(" -–—") or raw_title
    greeting = "Dear hiring team," if tone != "formal" else "Dear Hiring Manager,"
    paragraphs: list[tuple[str, list[dict[str, Any]]]] = []
    if selected:
        first = selected[0]
        lead = f"I am applying for {title} at {company}. In my work at {first.get('organization') or 'my current role'}, I {str(first.get('detail') or '').rstrip('.')}."
        paragraphs.append((lead, [first]))
    else:
        paragraphs.append((f"I am applying for {title} at {company}.", []))
    if len(selected) > 1:
        body = " ".join(f"I also {str(item.get('detail') or '').rstrip('.')}." for item in selected[1:])
        paragraphs.append((body, selected[1:]))
    if top_skills:
        req = next((r for r in requirements if r.get("kind") in {"must_have", "nice_to_have"}), None)
        focus = str(req.get("skill") or "").replace("_", " ").strip() if req else ""
        if focus and focus.lower() not in {"unknown", "other"}:
            sentence = f"The role's focus on {focus} matches my experience with {top_skills}."
        else:
            sentence = f"The role's requirements are a good match for my experience with {top_skills}."
        paragraphs.append((sentence, skills[:4]))
    paragraphs.append((f"I would welcome the chance to discuss how my experience can help {company}.", []))
    lines = [greeting, ""]
    claims: list[dict[str, Any]] = []
    order = 0
    for text, used_facts in paragraphs:
        lines.extend([text, ""])
        if used_facts:
            claims.append(_claim("cover.paragraph", text, used_facts, facts_by_id, allowed_extra, order))
            order += 1
    lines.extend([str(profile.get("full_name") or "Your name"), ""])
    content = "\n".join(lines).strip() + "\n"
    return Composed(
        title=f"Cover letter — {title} — {company}",
        content_md=content,
        content_html=md_to_html(content),
        claims=claims,
        warnings=[] if claims else ["No factual paragraph could be grounded; add experience facts."],
    )


def md_to_html(markdown: str) -> str:
    lines = markdown.splitlines()
    output: list[str] = []
    in_list = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("# "):
            if in_list:
                output.append("</ul>")
                in_list = False
            output.append(f"<h1>{html.escape(stripped[2:])}</h1>")
        elif stripped.startswith("## "):
            if in_list:
                output.append("</ul>")
                in_list = False
            output.append(f"<h2>{html.escape(stripped[3:])}</h2>")
        elif stripped.startswith("### "):
            if in_list:
                output.append("</ul>")
                in_list = False
            output.append(f"<h3>{html.escape(stripped[4:])}</h3>")
        elif stripped.startswith("- "):
            if not in_list:
                output.append("<ul>")
                in_list = True
            output.append(f"<li>{html.escape(stripped[2:])}</li>")
        elif not stripped:
            if in_list:
                output.append("</ul>")
                in_list = False
        else:
            if in_list:
                output.append("</ul>")
                in_list = False
            output.append(f"<p>{html.escape(stripped)}</p>")
    if in_list:
        output.append("</ul>")
    body = "\n".join(output)
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>Scout document</title>"
        "<style>body{font-family:Georgia,serif;max-width:760px;margin:40px auto;line-height:1.55;color:#17201b}"
        "h1,h2,h3{font-family:Georgia,serif;line-height:1.2}h2{border-bottom:1px solid #d9d3c5;padding-bottom:4px}"
        "li{margin:3px 0}</style></head><body>" + body + "</body></html>"
    )

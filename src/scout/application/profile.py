"""Profile, CV import, and fact proposals."""

from __future__ import annotations

import csv
import hashlib
import io
import mimetypes
import re
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from ..domain.errors import Validation
from ..domain.matching.lexicon import find_skills, skill_label
from ..domain.text import normalize_text, truncate
from .context import Context

_SKILL_HEADINGS = {"skills", "core skills", "technologies", "tech stack", "כישורים"}
_EXP_HEADING = {"experience", "work experience", "employment", "ניסיון"}
_EDU_HEADING = {"education", "השכלה"}


_CONTACT_HEADINGS = {
    "contact",
    "contact details",
    "personal details",
    "profile",
    "resume",
    "cv",
    "curriculum vitae",
}
_PHONE_RE = re.compile(r"\+?\d[\d\s().-]{6,}\d")
_DATE_RANGE_RE = re.compile(
    r"^(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+)?\d{4}\s*[-\u2013\u2014]",
    re.IGNORECASE,
)


def _safe_filename(name: str) -> str:
    return "".join(ch for ch in name if ch.isalnum() or ch in {"-", "_", "."})[-120:] or "document"


def _extract_text(filename: str, payload: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        try:
            import io

            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(payload))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            raise Validation(f"Could not read the PDF: {exc}") from exc
    if suffix == ".docx":
        try:
            import io

            from docx import Document

            document = Document(io.BytesIO(payload))
            return "\n".join(paragraph.text for paragraph in document.paragraphs)
        except Exception as exc:
            raise Validation(f"Could not read the DOCX: {exc}") from exc
    try:
        return payload.decode("utf-8")
    except UnicodeDecodeError:
        return payload.decode("latin-1", errors="replace")


def import_cv(ctx: Context, *, filename: str, payload: bytes, kind: str = "cv") -> dict[str, Any]:
    if len(payload) > 25 * 1024 * 1024:
        raise Validation("The file exceeds the 25 MB limit.")
    suffix = Path(filename).suffix.lower()
    if suffix == ".zip":
        extracted = _linkedin_export(payload)
        text = normalize_text(extracted["text"])
        proposals = extracted["proposals"]
        identity = extracted["identity"]
        suggestions = extracted["suggestions"]
        source = "linkedin"
    else:
        text = normalize_text(_extract_text(filename, payload))
        proposals = parse_proposals(text)
        identity, suggestions = _infer_identity(text, proposals)
        source = "text"
    digest = hashlib.sha256(payload).hexdigest()
    relative = Path(digest[:2]) / digest[2:4] / _safe_filename(filename)
    destination = ctx.settings.files_dir / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(payload)
    document = ctx.profile.create_document(
        kind=kind,
        title=filename,
        filename=filename,
        mime_type=mimetypes.guess_type(filename)[0] or "application/octet-stream",
        size_bytes=len(payload),
        sha256=digest,
        storage_path=str(destination),
        text_content=text,
    )
    if not ctx.profile.list_cv_bases() and text:
        ctx.profile.create_cv_base("Base CV", text, document_id=str(document["id"]), is_default=True)
    ctx.audit("document.imported", "document", str(document["id"]), f"Imported {filename}")
    return {
        "document": document,
        "proposals": proposals,
        "identity": identity,
        "suggestions": suggestions,
        "source": source,
        "warnings": [],
    }


def import_text(ctx: Context, *, text: str, title: str = "Pasted CV") -> dict[str, Any]:
    text = normalize_text(text)
    if len(text) < 20:
        raise Validation("Paste a longer CV text.")
    proposals = parse_proposals(text)
    identity, suggestions = _infer_identity(text, proposals)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    document = ctx.profile.create_document(
        kind="cv",
        title=title,
        filename=f"{title}.md",
        mime_type="text/markdown",
        size_bytes=len(text),
        sha256=digest,
        storage_path="",
        text_content=text,
    )
    if not ctx.profile.list_cv_bases():
        ctx.profile.create_cv_base("Base CV", text, document_id=str(document["id"]), is_default=True)
    ctx.audit("document.imported", "document", str(document["id"]), f"Imported {title}")
    return {
        "document": document,
        "proposals": proposals,
        "identity": identity,
        "suggestions": suggestions,
        "source": "text",
        "warnings": [],
    }


def _pick(row: dict[str, Any], *names: str) -> str:
    values = {str(key).strip().lower(): value for key, value in row.items() if key is not None}
    for name in names:
        value = values.get(name.lower())
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _linkedin_rows(zf: zipfile.ZipFile) -> dict[str, list[dict[str, str]]]:
    wanted = {
        "profile.csv",
        "positions.csv",
        "skills.csv",
        "education.csv",
        "languages.csv",
        "projects.csv",
        "certifications.csv",
    }
    found: dict[str, list[dict[str, str]]] = {}
    total = 0
    for info in zf.infolist():
        if info.is_dir():
            continue
        total += int(info.file_size or 0)
        if total > 20 * 1024 * 1024:
            raise Validation("The archive is too large when unpacked.")
        name = Path(info.filename).name.lower()
        if name not in wanted:
            continue
        raw = zf.read(info)
        if len(raw) > 5 * 1024 * 1024:
            raise Validation(f"The archive file {info.filename} is too large.")
        text = raw.decode("utf-8-sig", errors="replace")
        found[name] = list(csv.DictReader(io.StringIO(text)))
    return found


def _linkedin_date(value: str) -> str:
    value = value.strip()
    if not value:
        return ""
    for fmt in ("%b %Y", "%B %Y", "%Y-%m-%d", "%m/%d/%Y", "%Y"):
        try:
            parsed = datetime.strptime(value, fmt)
            return parsed.strftime("%Y-%m") if fmt != "%Y" else parsed.strftime("%Y")
        except ValueError:
            continue
    return value


def _country_from_location(location: str) -> str:
    folded = location.lower()
    if any(token in folded for token in ("israel", "tel aviv", "herzliya", "haifa", "jerusalem", "ra'anana", "ramat gan")):
        return "IL"
    if any(token in folded for token in ("united states", " usa", "new york", "san francisco", "seattle", "boston")):
        return "US"
    if any(token in folded for token in ("united kingdom", " london", " uk")):
        return "GB"
    if any(token in folded for token in ("germany", "berlin", "munich")):
        return "DE"
    return ""


def _seniority(title: str) -> str:
    folded = title.lower()
    for word, value in (
        ("principal", "principal"),
        ("staff", "staff"),
        ("head of", "lead"),
        ("director", "director"),
        ("lead", "lead"),
        ("senior", "senior"),
        ("sr.", "senior"),
        ("sr ", "senior"),
        ("junior", "junior"),
        ("jr.", "junior"),
        ("intern", "intern"),
    ):
        if word in folded:
            return value
    return ""


def _looks_like_name(line: str) -> bool:
    if not 2 <= len(line) <= 60:
        return False
    lower = line.lower().strip(": ")
    if lower in _CONTACT_HEADINGS or _PHONE_RE.search(line):
        return False
    if "@" in line or "http" in lower or "www." in lower:
        return False
    if any(token in lower for token in ("engineer", "developer", "manager", "designer", "analyst", "scientist", "consultant", "director", "architect", "specialist", "summary", "experience", "skills", "education", "curriculum")):
        return False
    if any(char.isdigit() for char in line):
        return False
    return 1 <= len(line.split()) <= 5


def _looks_like_headline(line: str) -> bool:
    if not 3 <= len(line) <= 120:
        return False
    lower = line.lower().strip(": ")
    if lower in _CONTACT_HEADINGS or _PHONE_RE.search(line) or _DATE_RANGE_RE.match(line):
        return False
    if any(token in lower for token in ("@", "http", "www.", "curriculum", "summary", "experience", "skills", "education")):
        return False
    return lower not in _SKILL_HEADINGS | _EXP_HEADING | _EDU_HEADING


def _infer_identity(text: str, proposals: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    full_name = ""
    for line in lines[:8]:
        if _looks_like_name(line):
            full_name = line
            break
    headline = ""
    for line in lines[:12]:
        if line == full_name:
            continue
        if _looks_like_headline(line):
            headline = line
            break
    if not headline:
        for proposal in proposals:
            title = str(proposal.get("title") or "")
            if proposal.get("kind") == "experience" and title and _looks_like_headline(title):
                headline = title
                break
    location = ""
    for line in lines[:20]:
        if _country_from_location(line):
            location = line
            break
    role = headline.split(" at ")[0].strip() if " at " in headline else headline
    return (
        {
            "full_name": full_name,
            "headline": headline,
            "location": location,
            "country": _country_from_location(location),
            "linkedin_url": "",
        },
        {
            "target_roles": [role] if role else [],
            "locations": [location.split(",")[0].strip()] if location else [],
            "seniority": [_seniority(role)] if _seniority(role) else [],
        },
    )


def _linkedin_export(payload: bytes) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as zf:
            rows = _linkedin_rows(zf)
    except zipfile.BadZipFile as exc:
        raise Validation("That file is not a valid ZIP archive.") from exc
    if not rows:
        raise Validation(
            "That ZIP does not look like a LinkedIn data export. Download your data from LinkedIn and upload the ZIP."
        )

    profile_row = (rows.get("profile.csv") or [{}])[0]
    first = _pick(profile_row, "First Name", "FirstName")
    last = _pick(profile_row, "Last Name", "LastName")
    full_name = f"{first} {last}".strip()
    headline = _pick(profile_row, "Headline")
    location = _pick(profile_row, "Location", "Geo Location")
    summary = _pick(profile_row, "Summary")
    linkedin_url = _pick(profile_row, "Public Profile URL", "Public Profile Url")
    positions = rows.get("positions.csv") or []
    latest_title = ""
    for row in positions:
        title = _pick(row, "Title")
        if title:
            latest_title = title
            break

    proposals: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    def add(item: dict[str, Any]) -> None:
        key = (str(item.get("kind", "")), str(item.get("title", "")).lower(), str(item.get("organization", "")).lower())
        if not item.get("title") or key in seen:
            return
        seen.add(key)
        proposals.append(item)

    if summary:
        add(
            {
                "kind": "summary",
                "title": "Professional summary",
                "detail": summary,
                "source_quote": summary[:400],
                "confidence": 0.8,
            }
        )

    text_lines = ["# Profile", f"Name: {full_name}", f"Headline: {headline}", f"Location: {location}", ""]
    if summary:
        text_lines.extend(["# Summary", summary, ""])

    text_lines.append("# Experience")
    for row in positions:
        title = _pick(row, "Title")
        company = _pick(row, "Company Name", "Company")
        start = _linkedin_date(_pick(row, "Started On", "Start Date"))
        end = _linkedin_date(_pick(row, "Finished On", "End Date"))
        place = _pick(row, "Location")
        description = _pick(row, "Description")
        if not title and not company:
            continue
        add(
            {
                "kind": "experience",
                "title": title or company,
                "organization": company,
                "role": title,
                "start_date": start,
                "end_date": end,
                "location": place,
                "detail": " at ".join(part for part in (title, company) if part),
                "source_quote": "LinkedIn: " + " · ".join(part for part in (title, company, start, end) if part),
                "confidence": 0.85,
            }
        )
        text_lines.append(f"- {title or company} · {company} · {start} – {end}")
        for line in description.splitlines():
            line = line.strip().lstrip("-•* ").strip()
            if len(line) < 20:
                continue
            add(
                {
                    "kind": "achievement",
                    "title": truncate(line, 80),
                    "detail": line,
                    "organization": company,
                    "source_quote": line[:400],
                    "confidence": 0.7,
                }
            )
            text_lines.append(f"  - {line}")
    text_lines.append("")

    text_lines.append("# Skills")
    skill_names = []
    for row in rows.get("skills.csv") or []:
        name = _pick(row, "Name")
        if not name:
            continue
        skill_names.append(name)
        add(
            {
                "kind": "skill",
                "title": name,
                "detail": "LinkedIn skill",
                "source_quote": f"LinkedIn skill: {name}",
                "confidence": 0.9,
            }
        )
    text_lines.append(", ".join(skill_names))
    text_lines.append("")

    text_lines.append("# Education")
    for row in rows.get("education.csv") or []:
        school = _pick(row, "School Name", "School")
        degree = _pick(row, "Degree Name", "Degree")
        field = _pick(row, "Field Of Study", "Field")
        start = _linkedin_date(_pick(row, "Started On", "Start Date"))
        end = _linkedin_date(_pick(row, "Finished On", "End Date"))
        if not school:
            continue
        title = " · ".join(part for part in (degree, field, school) if part)
        add(
            {
                "kind": "education",
                "title": title,
                "organization": school,
                "detail": " · ".join(part for part in (degree, field, start, end) if part),
                "source_quote": "LinkedIn: " + title,
                "confidence": 0.85,
            }
        )
        text_lines.append(f"- {title} ({start} – {end})")
    text_lines.append("")

    for row in rows.get("languages.csv") or []:
        name = _pick(row, "Name")
        level = _pick(row, "Proficiency")
        if name:
            add(
                {
                    "kind": "language",
                    "title": name,
                    "detail": level or "LinkedIn language",
                    "source_quote": f"LinkedIn language: {name} {level}".strip(),
                    "confidence": 0.8,
                }
            )
    for row in rows.get("projects.csv") or []:
        name = _pick(row, "Title", "Name")
        description = _pick(row, "Description")
        if name:
            add(
                {
                    "kind": "project",
                    "title": name,
                    "detail": description,
                    "source_quote": description[:400] or f"LinkedIn project: {name}",
                    "confidence": 0.75,
                }
            )
    for row in rows.get("certifications.csv") or []:
        name = _pick(row, "Name")
        authority = _pick(row, "Authority")
        if name:
            add(
                {
                    "kind": "certification",
                    "title": name,
                    "organization": authority,
                    "detail": authority,
                    "source_quote": f"LinkedIn certification: {name}",
                    "confidence": 0.8,
                }
            )

    role_source = headline or latest_title
    role = role_source.split(" at ")[0].strip() if " at " in role_source else role_source
    identity = {
        "full_name": full_name,
        "headline": headline,
        "location": location,
        "country": _country_from_location(location),
        "linkedin_url": linkedin_url,
        "summary": summary,
    }
    suggestions = {
        "target_roles": [role] if role else [],
        "locations": [location.split(",")[0].strip()] if location else [],
        "seniority": [_seniority(role)] if _seniority(role) else [],
    }
    return {
        "text": "\n".join(text_lines).strip(),
        "proposals": proposals[:80],
        "identity": identity,
        "suggestions": suggestions,
    }


def parse_proposals(text: str) -> list[dict[str, Any]]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    section = "summary"
    proposals: list[dict[str, Any]] = []
    for line in lines:
        lowered = line.lower().strip(":")
        if lowered in _SKILL_HEADINGS:
            section = "skills"
            continue
        if lowered in _EXP_HEADING:
            section = "experience"
            continue
        if lowered in _EDU_HEADING:
            section = "education"
            continue
        if section == "skills":
            for skill in re.split(r"[,·|/]", line):
                name = skill.strip()
                if 1 < len(name) < 40:
                    proposals.append(
                        {
                            "kind": "skill",
                            "title": name,
                            "detail": "Imported from CV",
                            "source_quote": line,
                            "confidence": 0.75,
                        }
                    )
            continue
        if section == "experience":
            date_match = re.search(r"(19|20)\d{2}", line)
            if date_match and len(line) < 160:
                proposals.append(
                    {
                        "kind": "experience",
                        "title": line.split("·")[0].strip(),
                        "organization": line.split("·")[1].strip() if "·" in line else "",
                        "detail": line,
                        "source_quote": line,
                        "confidence": 0.6,
                    }
                )
                continue
            if line.startswith(("-", "•", "*")):
                proposals.append(
                    {
                        "kind": "achievement",
                        "title": truncate(line.lstrip("-•* "), 80),
                        "detail": line.lstrip("-•* "),
                        "source_quote": line,
                        "confidence": 0.65,
                    }
                )
            continue
        if section == "education":
            proposals.append(
                {
                    "kind": "education",
                    "title": line,
                    "detail": line,
                    "source_quote": line,
                    "confidence": 0.6,
                }
            )
    existing = {str(item.get("title") or "").strip().lower() for item in proposals}
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n", text) if part.strip()]
    for key, alias in find_skills(text):
        label = skill_label(key)
        if label.strip().lower() in existing:
            continue
        quote = next(
            (
                sentence
                for sentence in sentences
                if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", sentence, re.IGNORECASE)
            ),
            "",
        )
        if not quote:
            continue
        proposals.append(
            {
                "kind": "skill",
                "title": label,
                "detail": "Imported from CV",
                "source_quote": truncate(quote, 500),
                "confidence": 0.7,
            }
        )
        existing.add(label.strip().lower())
        if len([item for item in proposals if item.get("kind") == "skill"]) >= 25:
            break
    return proposals[:80]


def accept_proposals(ctx: Context, proposals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    facts = []
    for proposal in proposals[:80]:
        kind = str(proposal.get("kind") or "other")
        title = str(proposal.get("title") or "").strip()
        if not title:
            continue
        fact = ctx.profile.create_fact(
            {
                "kind": kind,
                "title": title,
                "detail": str(proposal.get("detail") or ""),
                "organization": str(proposal.get("organization") or ""),
                "role": str(proposal.get("role") or ""),
                "start_date": str(proposal.get("start_date") or ""),
                "end_date": str(proposal.get("end_date") or ""),
                "location": str(proposal.get("location") or ""),
                "metric": str(proposal.get("metric") or ""),
                "scope": str(proposal.get("scope") or ""),
                "evidence": str(proposal.get("evidence") or ""),
                "source_document_id": proposal.get("source_document_id"),
                "source_quote": str(proposal.get("source_quote") or ""),
                "verified": bool(proposal.get("verified")),
                "tags": proposal.get("tags") or [],
            }
        )
        facts.append(fact)
    ctx.audit("facts.accepted", "profile", "profile_me", f"Accepted {len(facts)} facts")
    return facts


def skill_suggestions(ctx: Context) -> list[str]:
    existing = {
        str(fact.get("title") or "").strip().lower()
        for fact in ctx.profile.list_facts()
        if fact.get("kind") == "skill"
    }
    suggestions: list[str] = []
    for base in ctx.profile.list_cv_bases():
        lines = [line.strip() for line in str(base.get("content_md") or "").splitlines()]
        in_skills = False
        for line in lines:
            lowered = line.lower().strip(":")
            if lowered in {"top skills", "skills", "core skills"}:
                in_skills = True
                continue
            if not in_skills:
                continue
            if not line or lowered in {"languages", "experience", "education", "summary", "certifications"}:
                in_skills = False
                continue
            for item in re.split(r"[,;|]", line):
                value = item.strip(" -•")
                if 2 <= len(value) <= 60 and value.lower() not in existing and value not in suggestions:
                    suggestions.append(value)
    return suggestions[:12]


def completeness(ctx: Context) -> dict[str, Any]:
    profile = ctx.profile.get() or {}
    facts = ctx.profile.list_facts()
    missing = []
    if not profile.get("profile", {}).get("full_name"):
        missing.append("name")
    if not profile.get("preferences", {}).get("target_roles"):
        missing.append("target roles")
    if not profile.get("preferences", {}).get("locations"):
        missing.append("locations")
    if not any(fact.get("kind") == "experience" for fact in facts):
        missing.append("one experience fact")
    if not any(fact.get("kind") == "skill" for fact in facts):
        missing.append("one skill fact")
    score = max(0, 100 - len(missing) * 15)
    return {"score": score, "missing": missing, "facts": len(facts)}

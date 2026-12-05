"""Profile, CV import, and fact proposals."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from ..domain.errors import Validation
from ..domain.text import normalize_text, truncate
from .context import Context

_SKILL_HEADINGS = {"skills", "core skills", "technologies", "tech stack", "כישורים"}
_EXP_HEADING = {"experience", "work experience", "employment", "ניסיון"}
_EDU_HEADING = {"education", "השכלה"}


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
    text = normalize_text(_extract_text(filename, payload))
    digest = hashlib.sha256(payload).hexdigest()
    relative = Path(digest[:2]) / digest[2:4] / _safe_filename(filename)
    destination = ctx.settings.files_dir / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(payload)
    document = ctx.profile.create_document(
        kind=kind,
        title=filename,
        filename=filename,
        mime_type="application/octet-stream",
        size_bytes=len(payload),
        sha256=digest,
        storage_path=str(destination),
        text_content=text,
    )
    if not ctx.profile.list_cv_bases() and text:
        ctx.profile.create_cv_base("Base CV", text, document_id=str(document["id"]), is_default=True)
    ctx.audit("document.imported", "document", str(document["id"]), f"Imported {filename}")
    return {"document": document, "proposals": parse_proposals(text), "warnings": []}


def import_text(ctx: Context, *, text: str, title: str = "Pasted CV") -> dict[str, Any]:
    text = normalize_text(text)
    if len(text) < 20:
        raise Validation("Paste a longer CV text.")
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
    return {"document": document, "proposals": parse_proposals(text), "warnings": []}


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

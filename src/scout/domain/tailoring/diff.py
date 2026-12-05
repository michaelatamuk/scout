"""Unified diffs and a human-readable change summary."""

from __future__ import annotations

import difflib
from typing import Any


def unified(base: str, target: str, *, fromfile: str = "base", tofile: str = "tailored") -> dict[str, Any]:
    base_lines = (base or "").splitlines()
    target_lines = (target or "").splitlines()
    diff_lines = list(
        difflib.unified_diff(base_lines, target_lines, fromfile=fromfile, tofile=tofile, lineterm="")
    )
    added = sum(1 for line in diff_lines if line.startswith("+") and not line.startswith("+++"))
    removed = sum(1 for line in diff_lines if line.startswith("-") and not line.startswith("---"))
    unchanged = sum(1 for line in diff_lines if line.startswith(" "))
    sections = []
    if added or removed:
        sections.append(f"{added} line(s) added, {removed} removed")
    else:
        sections.append("no textual changes")
    # Detect whether any numeric tokens changed, which is the trust-sensitive part.
    old_numbers = {token for token in _tokens(base_lines) if any(ch.isdigit() for ch in token)}
    new_numbers = {token for token in _tokens(target_lines) if any(ch.isdigit() for ch in token)}
    added_numbers = sorted(new_numbers - old_numbers)
    if added_numbers:
        sections.append("new numeric tokens: " + ", ".join(added_numbers[:6]))
    return {
        "unified": "\n".join(diff_lines),
        "stats": {"added": added, "removed": removed, "unchanged": unchanged},
        "summary": "; ".join(sections) + ".",
        "added_numbers": added_numbers,
    }


def _tokens(lines: list[str]) -> list[str]:
    import re

    return re.findall(r"\d[\d,.]*", " ".join(lines))

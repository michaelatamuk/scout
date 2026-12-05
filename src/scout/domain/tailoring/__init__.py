"""Tailoring: composition, claims, and diffs."""

from __future__ import annotations

from .claims import validate_claim
from .composer import Composed, compose_cover_letter, compose_cv, md_to_html
from .diff import unified

__all__ = [
    "Composed",
    "compose_cover_letter",
    "compose_cv",
    "md_to_html",
    "unified",
    "validate_claim",
]

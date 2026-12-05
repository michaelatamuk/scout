"""Deterministic matching. Pure domain code."""

from .extract import extract_requirements, years_required
from .score import MatchResult, score_job

__all__ = ["MatchResult", "extract_requirements", "score_job", "years_required"]

"""Matches, evidence, and feedback."""

from __future__ import annotations

import json
from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from .base import BaseRepo


class MatchRepo(BaseRepo):
    def next_version(self, job_id: str, profile_id: str = "profile_me") -> int:
        value = self.db.scalar(
            "SELECT COALESCE(MAX(version), 0) FROM matches WHERE job_id = ? AND profile_id = ?",
            (job_id, profile_id),
        )
        return int(value or 0) + 1

    def save(
        self,
        *,
        job_id: str,
        score: int,
        potential: int,
        verdict: str,
        components: list[dict[str, Any]],
        must_have_pass: bool,
        blocked_reason: str,
        summary: str,
        evidence: list[dict[str, Any]],
        matcher: str = "rules-v1",
        profile_id: str = "profile_me",
    ) -> dict[str, Any]:
        now = utc_now()
        match_id = new_id("match")
        version = self.next_version(job_id, profile_id)
        self.db.execute(
            "INSERT INTO matches(id, job_id, profile_id, version, score, potential, verdict, components_json, "
            "must_have_pass, blocked_reason, summary, matcher, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                match_id,
                job_id,
                profile_id,
                version,
                int(score),
                int(potential),
                verdict,
                json.dumps(components, ensure_ascii=False),
                1 if must_have_pass else 0,
                blocked_reason,
                summary,
                matcher,
                now,
            ),
        )
        for item in evidence:
            self.db.execute(
                "INSERT INTO match_evidence(id, match_id, requirement_id, kind, polarity, job_quote, "
                "job_section, fact_id, fact_quote, weight, explanation, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    new_id("ev"),
                    match_id,
                    item.get("requirement_id"),
                    item.get("kind", "requirement"),
                    item.get("polarity", "neutral"),
                    item.get("job_quote", ""),
                    item.get("job_section", ""),
                    item.get("fact_id"),
                    item.get("fact_quote", ""),
                    float(item.get("weight", 0)),
                    item.get("explanation", ""),
                    now,
                ),
            )
        return self.get(match_id) or {}

    def get(self, match_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM matches WHERE id = ?", (match_id,))
        if row is None:
            return None
        match = self.decode(row, "components") or {}
        match["evidence"] = self.evidence(match_id)
        return match

    def latest(self, job_id: str, profile_id: str = "profile_me") -> dict[str, Any] | None:
        row = self.db.query_one(
            "SELECT * FROM matches WHERE job_id = ? AND profile_id = ? ORDER BY version DESC LIMIT 1",
            (job_id, profile_id),
        )
        if row is None:
            return None
        match = self.decode(row, "components") or {}
        match["evidence"] = self.evidence(match["id"])
        return match

    def evidence(self, match_id: str) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT * FROM match_evidence WHERE match_id = ? ORDER BY polarity, weight DESC",
            (match_id,),
        )

    def add_feedback(self, job_id: str, signal: str, reasons: list[str], note: str = "") -> dict[str, Any]:
        feedback_id = new_id("fb")
        now = utc_now()
        self.db.execute(
            "INSERT INTO match_feedback(id, job_id, signal, reasons_json, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (feedback_id, job_id, signal, json.dumps(reasons, ensure_ascii=False), note, now),
        )
        row = self.db.query_one("SELECT * FROM match_feedback WHERE id = ?", (feedback_id,))
        return self.decode(row, "reasons") or {}

    def job_ids_for_match(self, limit: int = 50) -> list[str]:
        return [
            str(row["job_id"])
            for row in self.db.query(
                "SELECT m.job_id FROM matches m JOIN (SELECT job_id, MAX(version) AS v FROM matches GROUP BY job_id) x "
                "ON x.job_id = m.job_id AND x.v = m.version ORDER BY m.score DESC LIMIT ?",
                (limit,),
            )
        ]

    def overrides(self, job_id: str) -> set[str]:
        return {
            str(row["requirement_id"])
            for row in self.db.query("SELECT requirement_id FROM match_overrides WHERE job_id = ?", (job_id,))
        }

    def add_override(self, job_id: str, requirement_id: str, reason: str = "") -> None:
        self.db.execute(
            "INSERT INTO match_overrides(id, job_id, requirement_id, reason, created_at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(job_id, requirement_id) DO UPDATE SET reason = excluded.reason",
            (new_id("override"), job_id, requirement_id, reason, utc_now()),
        )


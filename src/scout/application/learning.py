"""Outcome and feedback analytics for the learning loop."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from .context import Context


def summary(ctx: Context) -> dict[str, Any]:
    feedback_rows = ctx.db.query("SELECT signal, reasons_json FROM match_feedback")
    reasons: Counter[str] = Counter()
    good = 0
    bad = 0
    for row in feedback_rows:
        if row.get("signal") == "good":
            good += 1
        elif row.get("signal") == "bad":
            bad += 1
        try:
            decoded = json.loads(str(row.get("reasons_json") or "[]"))
        except (TypeError, ValueError):
            decoded = []
        for reason in decoded if isinstance(decoded, list) else []:
            if str(reason).strip():
                reasons[str(reason).strip()] += 1

    states = {
        str(row["state"]): int(row["n"])
        for row in ctx.db.query("SELECT state, COUNT(*) AS n FROM applications GROUP BY state")
    }
    sources = ctx.db.query(
        "SELECT s.name AS name, COUNT(DISTINCT j.id) AS jobs, "
        "COALESCE(AVG(m.score), 0) AS avg_score "
        "FROM job_sources s "
        "LEFT JOIN job_origins o ON o.source_id = s.id "
        "LEFT JOIN jobs j ON j.id = o.job_id "
        "LEFT JOIN matches m ON m.job_id = j.id AND m.version = "
        "(SELECT MAX(version) FROM matches WHERE job_id = j.id) "
        "GROUP BY s.id ORDER BY jobs DESC, s.name LIMIT 12"
    )
    claim_row = ctx.db.query_one(
        "SELECT COUNT(*) AS total, "
        "COALESCE(SUM(CASE WHEN validation = 'rejected' THEN 1 ELSE 0 END), 0) AS rejected "
        "FROM document_claims"
    ) or {}
    documents = {
        "claims": int(claim_row.get("total") or 0),
        "rejected_claims": int(claim_row.get("rejected") or 0),
    }

    suggestions: list[str] = []
    if reasons:
        top, count = reasons.most_common(1)[0]
        suggestions.append(f"You often reject matches for {top} ({count} times). Scout should weight it down.")
    if states.get("applied", 0) and not states.get("interview", 0) and not states.get("interviewing", 0):
        suggestions.append("Applications are going out but no interviews yet; review document quality and source fit.")
    if documents["rejected_claims"]:
        suggestions.append("Some generated claims are rejected; regenerate those documents before export.")
    if not feedback_rows:
        suggestions.append("Mark a few roles good or bad so the matcher can learn your preferences.")

    return {
        "feedback": {
            "total": len(feedback_rows),
            "good": good,
            "bad": bad,
            "top_reasons": [{"reason": reason, "count": count} for reason, count in reasons.most_common(8)],
        },
        "applications": states,
        "sources": [
            {
                "name": row.get("name"),
                "jobs": int(row.get("jobs") or 0),
                "average_score": round(float(row.get("avg_score") or 0), 1),
            }
            for row in sources
        ],
        "documents": documents,
        "suggestions": suggestions,
    }

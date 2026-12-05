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
        "COALESCE(AVG(m.score), 0) AS avg_score, "
        "COUNT(DISTINCT a.id) AS applications "
        "FROM job_sources s "
        "LEFT JOIN job_origins o ON o.source_id = s.id "
        "LEFT JOIN jobs j ON j.id = o.job_id "
        "LEFT JOIN matches m ON m.job_id = j.id AND m.version = "
        "(SELECT MAX(version) FROM matches WHERE job_id = j.id) "
        "LEFT JOIN applications a ON a.job_id = j.id "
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

    submitted = sum(
        states.get(state, 0)
        for state in ("applied", "screening", "interview", "offer", "rejected", "withdrawn")
    )
    responses = sum(states.get(state, 0) for state in ("screening", "interview", "offer", "rejected"))
    response_rate = round(100 * responses / submitted, 1) if submitted else 0.0

    suggestions: list[str] = []
    if reasons:
        top, count = reasons.most_common(1)[0]
        suggestions.append(f"You often reject matches for {top} ({count} times). Scout should weight it down.")
    if submitted >= 3 and response_rate < 20:
        suggestions.append("Response rate is low; review source fit, document quality and targeting before sending more.")
    if states.get("interview", 0) and not states.get("offer", 0):
        suggestions.append("You are reaching interviews but not offers; practise stories and ask for interview feedback.")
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
        "funnel": {
            "submitted": submitted,
            "responses": responses,
            "response_rate": response_rate,
            "interviews": states.get("interview", 0),
            "offers": states.get("offer", 0),
            "rejections": states.get("rejected", 0),
        },
        "sources": [
            {
                "name": row.get("name"),
                "jobs": int(row.get("jobs") or 0),
                "average_score": round(float(row.get("avg_score") or 0), 1),
                "applications": int(row.get("applications") or 0),
            }
            for row in sources
        ],
        "documents": documents,
        "suggestions": suggestions,
    }

"""Offer records for comparison and negotiation."""

from __future__ import annotations

from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from .base import BaseRepo


class OfferRepo(BaseRepo):
    def create(self, fields: dict[str, Any]) -> dict[str, Any]:
        offer_id = new_id("offer")
        now = utc_now()
        self.db.execute(
            "INSERT INTO offers(id, application_id, job_id, company, title, location, currency, base_salary, "
            "bonus, equity_value, equity_years, period, remote_mode, commute_minutes, growth_score, risk_score, "
            "notes, status, decision_by, fx_rate, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                offer_id,
                fields.get("application_id"),
                fields.get("job_id"),
                fields.get("company", ""),
                fields.get("title", ""),
                fields.get("location", ""),
                fields.get("currency", "ILS"),
                float(fields.get("base_salary") or 0),
                float(fields.get("bonus") or 0),
                float(fields.get("equity_value") or 0),
                int(fields.get("equity_years") or 4),
                fields.get("period", "month"),
                fields.get("remote_mode", "unknown"),
                fields.get("commute_minutes"),
                int(fields.get("growth_score") or 3),
                int(fields.get("risk_score") or 3),
                fields.get("notes", ""),
                fields.get("status", "active"),
                fields.get("decision_by", ""),
                float(fields.get("fx_rate") or 1),
                now,
                now,
            ),
        )
        return self.get(offer_id) or {}

    def get(self, offer_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM offers WHERE id = ?", (offer_id,))
        return dict(row) if row else None

    def list_offers(self, status: str = "") -> list[dict[str, Any]]:
        if status:
            rows = self.db.query(
                "SELECT * FROM offers WHERE status = ? ORDER BY created_at DESC", (status,)
            )
        else:
            rows = self.db.query("SELECT * FROM offers ORDER BY created_at DESC")
        return [dict(row) for row in rows]

    def update(self, offer_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {
            "application_id",
            "job_id",
            "company",
            "title",
            "location",
            "currency",
            "base_salary",
            "bonus",
            "equity_value",
            "equity_years",
            "period",
            "remote_mode",
            "commute_minutes",
            "growth_score",
            "risk_score",
            "notes",
            "status",
            "decision_by",
            "fx_rate",
            "onboarding_mission_id",
        }
        values = {key: value for key, value in fields.items() if key in allowed}
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE offers SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), offer_id),
            )
        return self.get(offer_id) or {}

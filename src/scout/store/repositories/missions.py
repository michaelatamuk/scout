"""Missions, plans, events, artifacts, suggestions, and commitments."""

from __future__ import annotations

import json
from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from .base import BaseRepo


class MissionRepo(BaseRepo):
    def create(
        self,
        *,
        type: str,
        title: str,
        goal: str,
        success_criteria: str = "",
        priority: int = 3,
        status: str = "proposed",
        constraints: dict[str, Any] | None = None,
        created_by: str = "user",
        steps: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        mission_id = new_id("mission")
        now = utc_now()
        self.db.execute(
            "INSERT INTO missions(id, type, title, goal, success_criteria, status, priority, constraints_json, "
            "created_by, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                mission_id,
                type,
                title,
                goal,
                success_criteria,
                status,
                priority,
                json.dumps(constraints or {}, ensure_ascii=False),
                created_by,
                now,
                now,
            ),
        )
        for index, step in enumerate(steps or []):
            self.add_step(
                mission_id,
                title=step.get("title", f"Step {index + 1}"),
                owner=step.get("owner", "agent"),
                due_at=step.get("due_at"),
                seq=index + 1,
                input_data=step.get("input"),
            )
        self.add_event(mission_id, "mission.created", f"Mission created: {title}", actor=created_by)
        return self.get(mission_id) or {}

    def get(self, mission_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM missions WHERE id = ?", (mission_id,))
        if row is None:
            return None
        mission = self.decode(row, "constraints") or {}
        mission["steps"] = self.steps(mission_id)
        mission["events"] = self.events(mission_id)
        mission["artifacts"] = self.artifacts(mission_id)
        mission["runs"] = self.db.query(
            "SELECT id, kind, status, goal, started_at, finished_at, token_input, token_output, cost_usd "
            "FROM agent_runs WHERE mission_id = ? ORDER BY created_at DESC LIMIT 20",
            (mission_id,),
        )
        mission["approvals"] = self.db.query(
            "SELECT id, kind, status, title, expires_at, created_at FROM approvals "
            "WHERE agent_run_id IN (SELECT id FROM agent_runs WHERE mission_id = ?) ORDER BY created_at DESC",
            (mission_id,),
        )
        return mission

    def list_missions(self, *, status: str = "", type: str = "", limit: int = 100) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if type:
            clauses.append("type = ?")
            params.append(type)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.db.query(
            f"SELECT * FROM missions {where} ORDER BY priority, updated_at DESC LIMIT ?",
            (*params, limit),
        )
        result = []
        for row in rows:
            mission = self.decode(row, "constraints") or {}
            mission["step_counts"] = self.step_counts(str(mission["id"]))
            mission["pending_approvals"] = int(
                self.db.scalar(
                    "SELECT COUNT(*) FROM approvals a JOIN agent_runs r ON r.id = a.agent_run_id "
                    "WHERE r.mission_id = ? AND a.status = 'pending'",
                    (mission["id"],),
                )
                or 0
            )
            result.append(mission)
        return result

    def update(self, mission_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {
            "title",
            "goal",
            "success_criteria",
            "status",
            "priority",
            "constraints",
            "next_review_at",
        }
        values: dict[str, Any] = {}
        for key, value in fields.items():
            if key not in allowed:
                continue
            if key == "constraints":
                values["constraints_json"] = json.dumps(value, ensure_ascii=False)
            else:
                values[key] = value
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE missions SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), mission_id),
            )
            self.add_event(mission_id, "mission.updated", f"Mission updated: {', '.join(values)}")
        return self.get(mission_id) or {}

    def add_step(
        self,
        mission_id: str,
        *,
        title: str,
        owner: str = "agent",
        status: str = "pending",
        due_at: str | None = None,
        seq: int | None = None,
        input_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        step_id = new_id("step")
        now = utc_now()
        if seq is None:
            seq = int(self.db.scalar("SELECT COALESCE(MAX(seq), 0) + 1 FROM mission_steps WHERE mission_id = ?", (mission_id,)) or 1)
        self.db.execute(
            "INSERT INTO mission_steps(id, mission_id, seq, title, owner, status, due_at, input_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                step_id,
                mission_id,
                seq,
                title,
                owner,
                status,
                due_at,
                json.dumps(input_data or {}, ensure_ascii=False),
                now,
                now,
            ),
        )
        return self.db.query_one("SELECT * FROM mission_steps WHERE id = ?", (step_id,)) or {}

    def update_step(self, step_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {"title", "owner", "status", "due_at", "input", "output", "agent_run_id"}
        values: dict[str, Any] = {}
        for key, value in fields.items():
            if key not in allowed:
                continue
            if key in {"input", "output"}:
                values[f"{key}_json"] = json.dumps(value, ensure_ascii=False)
            else:
                values[key] = value
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE mission_steps SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), step_id),
            )
        row = self.db.query_one("SELECT * FROM mission_steps WHERE id = ?", (step_id,))
        return self.decode(row, "input", "output") or {}

    def steps(self, mission_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM mission_steps WHERE mission_id = ? ORDER BY seq", (mission_id,)
        )
        return [self.decode(row, "input", "output") or {} for row in rows]

    def step_counts(self, mission_id: str) -> dict[str, int]:
        rows = self.db.query(
            "SELECT status, COUNT(*) AS n FROM mission_steps WHERE mission_id = ? GROUP BY status",
            (mission_id,),
        )
        return {str(row["status"]): int(row["n"]) for row in rows}

    def add_event(
        self,
        mission_id: str,
        event_type: str,
        summary: str,
        *,
        actor: str = "agent",
        data: dict[str, Any] | None = None,
        agent_run_id: str = "",
    ) -> None:
        self.db.execute(
            "INSERT INTO mission_events(id, mission_id, at, type, summary, data_json, actor, agent_run_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                new_id("mev"),
                mission_id,
                utc_now(),
                event_type,
                summary[:2000],
                json.dumps(data or {}, ensure_ascii=False)[:20_000],
                actor,
                agent_run_id,
            ),
        )

    def events(self, mission_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM mission_events WHERE mission_id = ? ORDER BY at, id", (mission_id,)
        )
        return [self.decode(row, "data") or {} for row in rows]

    def add_artifact(
        self, mission_id: str, *, kind: str, entity_type: str, entity_id: str
    ) -> None:
        self.db.execute(
            "INSERT INTO mission_artifacts(id, mission_id, kind, entity_type, entity_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (new_id("mart"), mission_id, kind, entity_type, entity_id, utc_now()),
        )

    def artifacts(self, mission_id: str) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT * FROM mission_artifacts WHERE mission_id = ? ORDER BY created_at", (mission_id,)
        )

    def next_action(self, mission_id: str) -> dict[str, Any] | None:
        for step in self.steps(mission_id):
            if step.get("status") in {"pending", "waiting", "running"}:
                return step
        return None

    # -- suggestions -----------------------------------------------------
    def add_suggestion(
        self, *, kind: str, title: str, rationale: str = "", mission_id: str | None = None
    ) -> dict[str, Any]:
        suggestion_id = new_id("sug")
        self.db.execute(
            "INSERT INTO agent_suggestions(id, mission_id, kind, title, rationale, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, 'pending', ?)",
            (suggestion_id, mission_id, kind, title, rationale, utc_now()),
        )
        return self.db.query_one("SELECT * FROM agent_suggestions WHERE id = ?", (suggestion_id,)) or {}

    def suggestions(self, status: str = "pending") -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM agent_suggestions WHERE status = ? ORDER BY created_at DESC", (status,)
        )
        return [dict(row) for row in rows]

    def resolve_suggestion(self, suggestion_id: str, status: str) -> dict[str, Any] | None:
        self.db.execute("UPDATE agent_suggestions SET status = ? WHERE id = ?", (status, suggestion_id))
        return self.db.query_one("SELECT * FROM agent_suggestions WHERE id = ?", (suggestion_id,))

    # -- career plan / commitments --------------------------------------
    def set_career_plan(self, week_start: str, summary: str, priorities: list[dict[str, Any]]) -> dict[str, Any]:
        now = utc_now()
        existing = self.db.query_one("SELECT id FROM career_plan WHERE week_start = ?", (week_start,))
        if existing:
            self.db.execute(
                "UPDATE career_plan SET summary = ?, priorities_json = ?, updated_at = ? WHERE week_start = ?",
                (summary, json.dumps(priorities, ensure_ascii=False), now, week_start),
            )
            plan_id = str(existing["id"])
        else:
            plan_id = new_id("plan")
            self.db.execute(
                "INSERT INTO career_plan(id, week_start, summary, priorities_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (plan_id, week_start, summary, json.dumps(priorities, ensure_ascii=False), now, now),
            )
        return self.decode(
            self.db.query_one("SELECT * FROM career_plan WHERE id = ?", (plan_id,)), "priorities"
        ) or {}

    def get_career_plan(self, week_start: str) -> dict[str, Any] | None:
        return self.decode(
            self.db.query_one("SELECT * FROM career_plan WHERE week_start = ?", (week_start,)),
            "priorities",
        )

    def add_commitment(self, mission_id: str | None, kind: str, due_at: str, note: str = "") -> dict[str, Any]:
        commitment_id = new_id("commit")
        self.db.execute(
            "INSERT INTO agent_commitments(id, mission_id, kind, due_at, status, note, created_at) "
            "VALUES (?, ?, ?, ?, 'pending', ?, ?)",
            (commitment_id, mission_id, kind, due_at, note, utc_now()),
        )
        return self.db.query_one("SELECT * FROM agent_commitments WHERE id = ?", (commitment_id,)) or {}

    def due_commitments(self, now: str) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT * FROM agent_commitments WHERE status = 'pending' AND due_at <= ? ORDER BY due_at", (now,)
        )

    def counts(self) -> dict[str, int]:
        return {
            "active": int(self.db.scalar("SELECT COUNT(*) FROM missions WHERE status = 'active'") or 0),
            "waiting": int(self.db.scalar("SELECT COUNT(*) FROM missions WHERE status = 'waiting'") or 0),
            "done": int(self.db.scalar("SELECT COUNT(*) FROM missions WHERE status = 'done'") or 0),
        }


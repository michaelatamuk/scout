"""Agent runs, messages, tool calls, interrupts, artifacts, and memory."""

from __future__ import annotations

import json
from typing import Any

from ...domain.clock import day_key, utc_now
from ...domain.ids import new_id
from .base import BaseRepo


class AgentRepo(BaseRepo):
    # -- runs ------------------------------------------------------------
    def create_run(
        self,
        *,
        kind: str,
        goal: str,
        session_id: str,
        model_provider: str,
        model_name: str,
        prompt_version: str,
        trigger: str = "web",
        parent_run_id: str | None = None,
        mission_id: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        run_id = new_id("run")
        self.db.execute(
            "INSERT INTO agent_runs(id, kind, goal, status, trigger, session_id, parent_run_id, mission_id, "
            "model_provider, model_name, prompt_version, metadata_json, created_at) "
            "VALUES (?, ?, ?, 'queued', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run_id,
                kind,
                goal,
                trigger,
                session_id,
                parent_run_id,
                mission_id,
                model_provider,
                model_name,
                prompt_version,
                json.dumps(metadata or {}, ensure_ascii=False),
                utc_now(),
            ),
        )
        return self.get_run(run_id) or {}

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM agent_runs WHERE id = ?", (run_id,))
        return self.decode(row, "metadata") if row else None

    def tokens_today(self) -> int:
        row = self.db.query_one(
            "SELECT COALESCE(SUM(token_input + token_output), 0) AS total FROM agent_runs WHERE created_at >= ?",
            (day_key(),),
        )
        return int((row or {}).get("total") or 0)

    def list_runs(self, *, kind: str = "", status: str = "", limit: int = 50) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if kind:
            clauses.append("kind = ?")
            params.append(kind)
        if status:
            clauses.append("status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.db.query(
            f"SELECT * FROM agent_runs {where} ORDER BY created_at DESC LIMIT ?",
            (*params, limit),
        )
        return [self.decode(row, "metadata") or {} for row in rows]

    def start_run(self, run_id: str) -> None:
        self.db.execute(
            "UPDATE agent_runs SET status = 'running', started_at = ? WHERE id = ?",
            (utc_now(), run_id),
        )

    def finish_run(
        self,
        run_id: str,
        *,
        status: str,
        summary: str = "",
        error: str = "",
        token_input: int = 0,
        token_output: int = 0,
        cost_usd: float = 0.0,
    ) -> None:
        self.db.execute(
            "UPDATE agent_runs SET status = ?, finished_at = ?, summary = ?, error = ?, "
            "token_input = ?, token_output = ?, cost_usd = ? WHERE id = ?",
            (status, utc_now(), summary[:20_000], error[:4000], token_input, token_output, cost_usd, run_id),
        )

    def set_status(self, run_id: str, status: str) -> None:
        self.db.execute("UPDATE agent_runs SET status = ? WHERE id = ?", (status, run_id))

    def active_for_session(self, session_id: str) -> dict[str, Any] | None:
        row = self.db.query_one(
            "SELECT * FROM agent_runs WHERE session_id = ? AND status IN ('queued','running','waiting') "
            "ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        return self.decode(row, "metadata") if row else None

    def reconcile_running(self) -> int:
        rows = self.db.query("SELECT id FROM agent_runs WHERE status IN ('queued','running')")
        for row in rows:
            self.db.execute(
                "UPDATE agent_runs SET status = 'failed', finished_at = ?, "
                "error = 'Agent run stopped before completion' WHERE id = ?",
                (utc_now(), row["id"]),
            )
        return len(rows)

    # -- messages --------------------------------------------------------
    def add_message(
        self,
        run_id: str,
        *,
        role: str,
        content: str,
        tool_call_id: str = "",
        citations: list[dict[str, Any]] | None = None,
        visible: bool = True,
    ) -> dict[str, Any]:
        message_id = new_id("msg")
        self.db.execute(
            "INSERT INTO agent_messages(id, run_id, role, content, tool_call_id, citations_json, visible, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                message_id,
                run_id,
                role,
                content[:100_000],
                tool_call_id,
                json.dumps(citations or [], ensure_ascii=False),
                contribution(visible),
                utc_now(),
            ),
        )
        row = self.db.query_one("SELECT * FROM agent_messages WHERE id = ?", (message_id,))
        return self.decode(row, "citations") or {}

    def messages(self, run_id: str, *, visible_only: bool = False) -> list[dict[str, Any]]:
        where = "AND visible = 1" if visible_only else ""
        rows = self.db.query(
            f"SELECT * FROM agent_messages WHERE run_id = ? {where} ORDER BY created_at, id",
            (run_id,),
        )
        return [self.decode(row, "citations") or {} for row in rows]

    # -- tool calls ------------------------------------------------------
    def start_tool_call(
        self, run_id: str, tool_name: str, arguments: dict[str, Any], tool_call_id: str = ""
    ) -> dict[str, Any]:
        call_id = new_id("tc")
        self.db.execute(
            "INSERT INTO agent_tool_calls(id, run_id, tool_name, tool_call_id, arguments_json, status, started_at) "
            "VALUES (?, ?, ?, ?, ?, 'running', ?)",
            (
                call_id,
                run_id,
                tool_name,
                tool_call_id,
                json.dumps(arguments, ensure_ascii=False, default=str)[:50_000],
                utc_now(),
            ),
        )
        row = self.db.query_one("SELECT * FROM agent_tool_calls WHERE id = ?", (call_id,))
        return dict(row) if row else {}

    def finish_tool_call(
        self,
        call_id: str,
        *,
        status: str,
        result: dict[str, Any] | None = None,
        error: str = "",
        citations: list[dict[str, Any]] | None = None,
        approval_id: str = "",
    ) -> None:
        self.db.execute(
            "UPDATE agent_tool_calls SET status = ?, result_json = ?, finished_at = ?, error = ?, "
            "citations_json = ?, approval_id = CASE WHEN ? != '' THEN ? ELSE approval_id END WHERE id = ?",
            (
                status,
                json.dumps(result or {}, ensure_ascii=False, default=str)[:200_000],
                utc_now(),
                error[:4000],
                json.dumps(citations or [], ensure_ascii=False),
                approval_id,
                approval_id,
                call_id,
            ),
        )

    def tool_calls(self, run_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM agent_tool_calls WHERE run_id = ? ORDER BY started_at, id", (run_id,)
        )
        return [self.decode(row, "arguments", "result", "citations") or {} for row in rows]

    # -- interrupts ------------------------------------------------------
    def create_interrupt(
        self, run_id: str, *, tool_call_id: str, kind: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        interrupt_id = new_id("interrupt")
        self.db.execute(
            "INSERT INTO agent_interrupts(id, run_id, tool_call_id, kind, payload_json, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, 'open', ?)",
            (
                interrupt_id,
                run_id,
                tool_call_id,
                kind,
                json.dumps(payload, ensure_ascii=False, default=str)[:100_000],
                utc_now(),
            ),
        )
        row = self.db.query_one("SELECT * FROM agent_interrupts WHERE id = ?", (interrupt_id,))
        return self.decode(row, "payload") or {}

    def get_interrupt(self, interrupt_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM agent_interrupts WHERE id = ?", (interrupt_id,))
        return self.decode(row, "payload", "response") if row else None

    def open_interrupt(self, run_id: str) -> dict[str, Any] | None:
        row = self.db.query_one(
            "SELECT * FROM agent_interrupts WHERE run_id = ? AND status = 'open' ORDER BY created_at DESC LIMIT 1",
            (run_id,),
        )
        return self.decode(row, "payload", "response") if row else None

    def resolve_interrupt(self, interrupt_id: str, response: dict[str, Any]) -> dict[str, Any] | None:
        self.db.execute(
            "UPDATE agent_interrupts SET status = 'resolved', resolved_at = ?, response_json = ? "
            "WHERE id = ? AND status = 'open'",
            (utc_now(), json.dumps(response, ensure_ascii=False, default=str), interrupt_id),
        )
        return self.get_interrupt(interrupt_id)

    def interrupts(self, run_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM agent_interrupts WHERE run_id = ? ORDER BY created_at", (run_id,)
        )
        return [self.decode(row, "payload", "response") or {} for row in rows]

    # -- artifacts -------------------------------------------------------
    def add_artifact(
        self,
        run_id: str,
        *,
        kind: str,
        entity_type: str,
        entity_id: str,
        path: str = "",
        sha256: str = "",
    ) -> None:
        self.db.execute(
            "INSERT INTO agent_artifacts(id, run_id, kind, entity_type, entity_id, path, sha256, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (new_id("art"), run_id, kind, entity_type, entity_id, path, sha256, utc_now()),
        )

    def artifacts(self, run_id: str) -> list[dict[str, Any]]:
        return self.db.query("SELECT * FROM agent_artifacts WHERE run_id = ? ORDER BY created_at", (run_id,))

    # -- memory ----------------------------------------------------------
    def get_memory(self, scope: str, key: str) -> dict[str, Any] | None:
        return self.decode(
            self.db.query_one("SELECT * FROM agent_memory WHERE scope = ? AND key = ?", (scope, key)),
            "value",
            "evidence",
        )

    def set_memory(
        self,
        scope: str,
        key: str,
        value: Any,
        *,
        evidence: list[dict[str, Any]] | None = None,
        user_confirmed: bool = False,
    ) -> dict[str, Any]:
        now = utc_now()
        self.db.execute(
            "INSERT INTO agent_memory(id, scope, key, value_json, evidence_json, user_confirmed, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(scope, key) DO UPDATE SET value_json = excluded.value_json, "
            "evidence_json = excluded.evidence_json, user_confirmed = excluded.user_confirmed, updated_at = excluded.updated_at",
            (
                new_id("mem"),
                scope,
                key,
                json.dumps(value, ensure_ascii=False, default=str),
                json.dumps(evidence or [], ensure_ascii=False),
                1 if user_confirmed else 0,
                now,
                now,
            ),
        )
        return self.get_memory(scope, key) or {}

    # -- aggregate -------------------------------------------------------
    def detail(self, run_id: str) -> dict[str, Any]:
        run = self.get_run(run_id)
        return {
            "run": run,
            "messages": self.messages(run_id),
            "tool_calls": self.tool_calls(run_id),
            "interrupts": self.interrupts(run_id),
            "artifacts": self.artifacts(run_id),
        }


def contribution(value: bool) -> int:
    return 1 if value else 0

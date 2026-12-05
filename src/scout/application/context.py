"""Composition root shared by the web API, CLI, and worker."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from ..config import Settings, ensure_key, ensure_layout, load_settings, secret_from_env
from ..domain.errors import ConfigError
from ..log import configure, get
from ..store.database import Database
from ..store.migrate import ensure_schema
from ..store.repositories import (
    AgentRepo,
    ApplicationRepo,
    ApprovalRepo,
    DocumentRepo,
    InterviewRepo,
    JobRepo,
    MatchRepo,
    MissionRepo,
    OfferRepo,
    OpsRepo,
    ProfileRepo,
)

log = get("app")


@dataclass
class Context:
    settings: Settings
    db: Database
    profile: ProfileRepo
    jobs: JobRepo
    matches: MatchRepo
    missions: MissionRepo
    documents: DocumentRepo
    applications: ApplicationRepo
    offers: OfferRepo
    approvals: ApprovalRepo
    interviews: InterviewRepo
    ops: OpsRepo
    agent: AgentRepo
    actor: str = "web-user"

    # -- secrets ---------------------------------------------------------
    def _fernet(self) -> Fernet:
        return Fernet(ensure_key(self.settings))

    def set_secret(self, name: str, value: str) -> dict[str, Any]:
        token = self._fernet().encrypt(value.encode("utf-8")).decode("ascii")
        hint = value[-2:] if len(value) > 6 else ""
        self.ops.put_secret(name, token, hint)
        self.audit("secret.updated", "secret", name, f"Updated {name}", {"name": name})
        return self.secret_meta(name)

    def secret_value(self, name: str) -> str:
        env = secret_from_env(name)
        if env:
            return env
        row = self.ops.get_secret(name)
        if not row:
            return ""
        try:
            return self._fernet().decrypt(str(row["ciphertext"]).encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError) as exc:
            raise ConfigError(
                f"Stored secret {name!r} cannot be decrypted with the local key; re-enter it in Settings."
            ) from exc

    def secret_meta(self, name: str) -> dict[str, Any]:
        env = secret_from_env(name)
        row = self.ops.get_secret(name)
        return {
            "name": name,
            "configured": bool(env or row),
            "hint": row.get("hint", "") if row else "",
            "updated_at": row.get("updated_at", "") if row else "",
            "source": "env" if env else ("store" if row else "missing"),
        }

    def delete_secret(self, name: str) -> None:
        self.ops.delete_secret(name)
        self.audit("secret.deleted", "secret", name, f"Deleted {name}", {"name": name})

    # -- audit -----------------------------------------------------------
    def audit(
        self,
        action: str,
        entity_type: str,
        entity_id: str,
        summary: str,
        data: dict[str, Any] | None = None,
        request_id: str = "",
    ) -> None:
        self.ops.audit(
            actor=self.actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            summary=summary,
            data=data,
            request_id=request_id,
        )


def open_context(
    settings: Settings | None = None,
    *,
    home: Path | None = None,
    migrate: bool = True,
    seed: bool = True,
    actor: str = "web-user",
) -> Context:
    cfg = settings or load_settings(home=home)
    ensure_layout(cfg)
    configure(cfg.log_level, cfg.logs_dir)
    db = Database(cfg)
    if migrate:
        ensure_schema(db)
    ctx = Context(
        settings=cfg,
        db=db,
        profile=ProfileRepo(db),
        jobs=JobRepo(db),
        matches=MatchRepo(db),
        missions=MissionRepo(db),
        documents=DocumentRepo(db),
        applications=ApplicationRepo(db),
        offers=OfferRepo(db),
        approvals=ApprovalRepo(db),
        interviews=InterviewRepo(db),
        ops=OpsRepo(db),
        agent=AgentRepo(db),
        actor=actor,
    )
    ctx.profile.ensure()
    if seed:
        from .sources import ensure_registry

        ensure_registry(ctx)
    return ctx

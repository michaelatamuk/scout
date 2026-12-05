"""Checksummed, forward-only migrations."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from ..domain.clock import utc_now
from ..domain.errors import MigrationError
from .database import WRITE_LOCK, Database

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def _checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _files(directory: Path) -> dict[int, Path]:
    found: dict[int, Path] = {}
    for path in sorted(directory.glob("[0-9]*.sql")):
        try:
            version = int(path.name.split("_", 1)[0])
        except ValueError:
            continue
        if version in found:
            raise MigrationError(f"Migration version {version} is declared twice")
        found[version] = path
    return found


def _statements(script: str) -> list[str]:
    statements: list[str] = []
    buffer = ""
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statement = buffer.strip()
            if statement:
                statements.append(statement)
            buffer = ""
    tail = buffer.strip()
    if tail:
        statements.append(tail)
    return statements


def ensure_schema(db: Database, directory: Path | None = None) -> list[int]:
    folder = directory or MIGRATIONS_DIR
    files = _files(folder)
    with WRITE_LOCK:
        conn = db.connect()
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version INTEGER PRIMARY KEY, checksum TEXT NOT NULL, applied_at TEXT NOT NULL)"
            )
            conn.commit()
            rows = {
                int(row["version"]): str(row["checksum"])
                for row in conn.execute("SELECT version, checksum FROM schema_migrations")
            }
            applied: list[int] = []
            for version, path in sorted(files.items()):
                digest = _checksum(path)
                recorded = rows.get(version)
                if recorded is not None:
                    if recorded != digest:
                        raise MigrationError(
                            f"Migration {version} changed after it was applied ({path.name}); "
                            "add a new migration instead"
                        )
                    continue
                if db.dialect == "sqlite":
                    for statement in _statements(path.read_text(encoding="utf-8")):
                        conn.execute(statement)
                else:  # pragma: no cover - experimental
                    with conn.cursor() as cursor:
                        cursor.execute(path.read_text(encoding="utf-8"))
                conn.execute(
                    "INSERT INTO schema_migrations(version, checksum, applied_at) VALUES (?, ?, ?)",
                    (version, digest, utc_now()),
                )
                applied.append(version)
            conn.execute(
                "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            conn.execute(
                "INSERT INTO meta(key, value) VALUES ('schema_version', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (str(max(files) if files else 0),),
            )
            conn.commit()
            return applied
        except MigrationError:
            conn.rollback()
            raise
        except Exception as exc:
            conn.rollback()
            raise MigrationError(f"Migration failed: {exc}") from exc
        finally:
            conn.close()


def schema_version(db: Database) -> int:
    try:
        row = db.query_one("SELECT value FROM meta WHERE key = 'schema_version'")
    except Exception:
        return 0
    try:
        return int(row["value"]) if row else 0
    except (TypeError, ValueError):
        return 0


def migration_status(db: Database, directory: Path | None = None) -> dict[str, object]:
    folder = directory or MIGRATIONS_DIR
    files = _files(folder)
    try:
        rows = db.query("SELECT version, checksum, applied_at FROM schema_migrations ORDER BY version")
    except Exception:
        rows = []
    recorded = {int(row["version"]): row for row in rows}
    pending = [version for version in files if version not in recorded]
    return {
        "current": max(recorded) if recorded else 0,
        "latest": max(files) if files else 0,
        "pending": pending,
        "recorded": len(recorded),
        "migrations": rows,
    }

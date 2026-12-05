"""Database access: SQLite by default, experimental Postgres optional.

SQLite connections are opened per operation so web threads and the in-process
worker never share a connection. Writes take a process-wide lock; multi-statement
writes use BEGIN IMMEDIATE. This is a single-user design, not a connection pool.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any

from ..config import Settings
from ..domain.errors import ConfigError, Unavailable

WRITE_LOCK = threading.RLock()
_SQLITE_TIMEOUT = 10.0


def _placeholder(sql: str) -> str:
    # Scout only uses positional placeholders; no SQL literal in the codebase
    # contains '?' (tests assert this). Named parameters would be a larger change.
    return sql.replace("?", "%s")


class Database:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.dialect = "postgres" if settings.database_url.startswith(("postgresql://", "postgres://")) else "sqlite"
        if self.dialect == "sqlite":
            settings.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._pg_driver: Any = None
        if self.dialect == "postgres":
            try:
                import psycopg
                from psycopg.rows import dict_row

                self._pg_driver = (psycopg, dict_row)
            except ImportError as exc:  # pragma: no cover - optional extra
                raise ConfigError(
                    "Postgres requires the optional dependency: pip install 'scout-career[postgres]'"
                ) from exc

    # -- connections -----------------------------------------------------
    def connect(self) -> Any:
        if self.dialect == "sqlite":
            conn = sqlite3.connect(
                self.settings.db_path,
                timeout=_SQLITE_TIMEOUT,
                check_same_thread=False,
            )
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA busy_timeout=10000")
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA synchronous=NORMAL")
            with suppress(sqlite3.OperationalError):
                conn.execute("PRAGMA journal_mode=WAL")
            return conn
        psycopg, dict_row = self._pg_driver
        return psycopg.connect(self.settings.database_url, row_factory=dict_row)

    @staticmethod
    def _row(row: Any) -> dict[str, Any]:
        if row is None:
            return {}
        return dict(row)

    @staticmethod
    def _close(conn: Any) -> None:
        with suppress(Exception):
            conn.close()

    # -- reads -----------------------------------------------------------
    def query(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            cursor = conn.execute(_placeholder(sql) if self.dialect == "postgres" else sql, params)
            return [self._row(row) for row in cursor.fetchall()]
        except Exception as exc:
            raise Unavailable(self._db_error(exc)) from exc
        finally:
            self._close(conn)

    def query_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql: str, params: tuple[Any, ...] = ()) -> Any:
        row = self.query_one(sql, params)
        if not row:
            return None
        return next(iter(row.values()))

    # -- writes ----------------------------------------------------------
    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        with WRITE_LOCK:
            conn = self.connect()
            try:
                conn.execute(_placeholder(sql) if self.dialect == "postgres" else sql, params)
                conn.commit()
            except Exception as exc:
                with suppress(Exception):
                    conn.rollback()
                raise Unavailable(self._db_error(exc)) from exc
            finally:
                self._close(conn)

    def executemany(self, sql: str, rows: list[tuple[Any, ...]]) -> None:
        if not rows:
            return
        with WRITE_LOCK:
            conn = self.connect()
            try:
                conn.executemany(_placeholder(sql) if self.dialect == "postgres" else sql, rows)
                conn.commit()
            except Exception as exc:
                with suppress(Exception):
                    conn.rollback()
                raise Unavailable(self._db_error(exc)) from exc
            finally:
                self._close(conn)

    def executescript(self, script: str) -> None:
        with WRITE_LOCK:
            conn = self.connect()
            try:
                if self.dialect == "sqlite":
                    conn.executescript(script)
                else:  # pragma: no cover - experimental path
                    with conn.cursor() as cursor:
                        cursor.execute(script)
                conn.commit()
            finally:
                self._close(conn)

    @contextmanager
    def transaction(self) -> Iterator[Transaction]:
        with WRITE_LOCK:
            conn = self.connect()
            try:
                if self.dialect == "sqlite":
                    conn.execute("BEGIN IMMEDIATE")
                yield Transaction(conn, self.dialect)
                conn.commit()
            except Exception:
                with suppress(Exception):
                    conn.rollback()
                raise
            finally:
                self._close(conn)

    def backup(self, destination: Path) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with WRITE_LOCK:
            if self.dialect == "sqlite":
                source = self.connect()
                target = sqlite3.connect(destination)
                try:
                    source.backup(target)
                finally:
                    target.close()
                    self._close(source)
            else:  # pragma: no cover
                raise ConfigError("Use pg_dump for Postgres backups")

    def table_names(self) -> set[str]:
        if self.dialect == "sqlite":
            rows = self.query("SELECT name FROM sqlite_master WHERE type = 'table'")
        else:  # pragma: no cover
            rows = self.query("SELECT table_name AS name FROM information_schema.tables WHERE table_schema = 'public'")
        return {str(row["name"]) for row in rows}

    @staticmethod
    def _db_error(exc: Exception) -> str:
        text = str(exc)
        if "database is locked" in text.lower():
            return "The local database is busy; wait a moment and try again."
        return f"Database error: {text.splitlines()[0][:240]}"


class Transaction:
    def __init__(self, conn: Any, dialect: str) -> None:
        self.conn = conn
        self.dialect = dialect

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        self.conn.execute(_placeholder(sql) if self.dialect == "postgres" else sql, params)

    def executemany(self, sql: str, rows: list[tuple[Any, ...]]) -> None:
        if rows:
            self.conn.executemany(_placeholder(sql) if self.dialect == "postgres" else sql, rows)

    def query(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        cursor = self.conn.execute(_placeholder(sql) if self.dialect == "postgres" else sql, params)
        return [Database._row(row) for row in cursor.fetchall()]

    def query_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

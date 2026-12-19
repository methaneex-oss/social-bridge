"""Durable, credential-safe execution audit events."""
from __future__ import annotations

import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from social_bridge.connections.store import default_database_path


class ExecutionAuditStore:
    """Persist execution metadata without storing raw arguments, secrets, or results."""

    def __init__(self, database_path: str | Path | None = None):
        self.database_path = Path(database_path or default_database_path()).expanduser()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()
        try:
            os.chmod(self.database_path.parent, 0o700)
            if self.database_path.exists():
                os.chmod(self.database_path, 0o600)
        except OSError:
            pass

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.database_path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA journal_mode=WAL")
            yield db
            if db.in_transaction:
                db.commit()
        except Exception:
            if db.in_transaction:
                db.rollback()
            raise
        finally:
            db.close()

    def _initialize(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS execution_events (
                    id TEXT PRIMARY KEY,
                    connector TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    connection_id TEXT,
                    actor_id TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('running','succeeded','failed')),
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    error_type TEXT
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_execution_events_created ON execution_events(finished_at DESC)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_execution_events_connector ON execution_events(connector, finished_at DESC)")

    def begin(
        self, *, connector: str, tool_name: str, connection_id: str | None,
        actor_id: str = "local", started_at: str,
    ) -> str:
        event_id = str(uuid.uuid4())
        with self._connect() as db:
            db.execute("""
                INSERT INTO execution_events (
                    id, connector, tool_name, connection_id, actor_id,
                    status, started_at, finished_at, duration_ms, error_type
                ) VALUES (?, ?, ?, ?, ?, 'running', ?, NULL, 0, NULL)
            """, (event_id, connector, tool_name, connection_id, actor_id, started_at))
        return event_id

    def finish(
        self, event_id: str, *, status: str, duration_ms: int,
        error_type: str | None = None,
    ) -> None:
        if status not in ("succeeded", "failed"):
            raise ValueError("Final audit status must be succeeded or failed")
        with self._connect() as db:
            cursor = db.execute("""
                UPDATE execution_events
                SET status=?, finished_at=?, duration_ms=?, error_type=?
                WHERE id=? AND status='running'
            """, (
                status, datetime.now(timezone.utc).isoformat(),
                max(0, int(duration_ms)), error_type, event_id,
            ))
            if cursor.rowcount != 1:
                raise KeyError(f"Running audit event not found: {event_id}")

    def record(
        self, *, connector: str, tool_name: str, connection_id: str | None,
        actor_id: str = "local", status: str, started_at: str,
        duration_ms: int, error_type: str | None = None,
    ) -> str:
        if status not in ("succeeded", "failed"):
            raise ValueError("Audit status must be succeeded or failed")
        event_id = str(uuid.uuid4())
        finished_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute("""
                INSERT INTO execution_events (
                    id, connector, tool_name, connection_id, actor_id,
                    status, started_at, finished_at, duration_ms, error_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                event_id, connector, tool_name, connection_id, actor_id,
                status, started_at, finished_at, max(0, int(duration_ms)),
                error_type,
            ))
        return event_id

    def list(
        self, *, connector: str | None = None, tool_name: str | None = None,
        status: str | None = None, limit: int = 100,
    ) -> list[dict[str, Any]]:
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        query = "SELECT * FROM execution_events WHERE 1=1"
        params: list[Any] = []
        for column, value in (
            ("connector", connector), ("tool_name", tool_name), ("status", status),
        ):
            if value is not None:
                query += f" AND {column}=?"
                params.append(value)
        query += " ORDER BY finished_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as db:
            rows = db.execute(query, params).fetchall()
        return [dict(row) for row in rows]

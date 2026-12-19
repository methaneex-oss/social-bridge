"""Durable SQLite job queue with explicit at-least-once execution semantics."""
from __future__ import annotations

import json
import os
from contextlib import contextmanager
import logging
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from social_bridge.connections.store import default_database_path
from social_bridge.security.secrets import SecretCipher

log = logging.getLogger(__name__)


def _now():
    return datetime.now(timezone.utc)


def _iso(value: datetime):
    return value.astimezone(timezone.utc).isoformat()


@dataclass(frozen=True)
class Job:
    id: str
    tool_name: str
    arguments: dict[str, Any] | None
    status: str
    run_at: str
    attempts: int
    max_attempts: int
    lease_owner: str | None
    lease_until: str | None
    result: Any
    error: str | None
    idempotency_key: str | None
    created_at: str
    updated_at: str


class JobQueue:
    """Persistent queue. Expired running jobs become interrupted, never auto-replayed."""

    def __init__(self, database_path: str | Path | None = None, cipher: SecretCipher | None = None):
        self.database_path = Path(database_path or default_database_path()).expanduser()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._cipher = cipher
        self._initialize()
        if self._cipher is not None or os.environ.get("SOCIAL_BRIDGE_MASTER_KEY"):
            self._migrate_legacy_payloads()
        try:
            self.database_path.parent.chmod(0o700)
            if self.database_path.exists():
                self.database_path.chmod(0o600)
        except OSError:
            pass

    @property
    def cipher(self) -> SecretCipher:
        if self._cipher is None:
            self._cipher = SecretCipher()
        return self._cipher

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.database_path, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA foreign_keys=ON")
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
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    tool_name TEXT NOT NULL,
                    arguments_json TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN
                        ('queued','running','succeeded','failed','interrupted')),
                    run_at TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    max_attempts INTEGER NOT NULL DEFAULT 1,
                    lease_owner TEXT,
                    lease_until TEXT,
                    result_json TEXT,
                    error TEXT,
                    idempotency_key TEXT UNIQUE,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_jobs_due ON jobs(status, run_at)")

    def _migrate_legacy_payloads(self) -> int:
        """Encrypt plaintext payloads written by earlier Social Bridge versions."""
        changed = 0
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, arguments_json, result_json, error FROM jobs"
            ).fetchall()
            for row in rows:
                updates = {}
                for column in ("arguments_json", "result_json", "error"):
                    value = row[column]
                    if isinstance(value, str):
                        updates[column] = self.cipher.encrypt(value)
                if updates:
                    db.execute(
                        "UPDATE jobs SET arguments_json=?, result_json=?, error=? WHERE id=?",
                        (
                            updates.get("arguments_json", row["arguments_json"]),
                            updates.get("result_json", row["result_json"]),
                            updates.get("error", row["error"]),
                            row["id"],
                        ),
                    )
                    changed += 1
        if changed:
            log.warning("Encrypted legacy plaintext payloads in %s job records", changed)
        return changed

    def _job(self, row, include_payload: bool = True):
        arguments = (
            json.loads(self.cipher.decrypt(row["arguments_json"]))
            if include_payload else None
        )
        result = (
            json.loads(self.cipher.decrypt(row["result_json"]))
            if include_payload and row["result_json"] else None
        )
        return Job(
            id=row["id"], tool_name=row["tool_name"],
            arguments=arguments, status=row["status"],
            run_at=row["run_at"], attempts=row["attempts"],
            max_attempts=row["max_attempts"], lease_owner=row["lease_owner"],
            lease_until=row["lease_until"], result=result,
            error=(self.cipher.decrypt(row["error"]) if include_payload and row["error"] else ("[redacted]" if row["error"] else None)),
            idempotency_key=row["idempotency_key"],
            created_at=row["created_at"], updated_at=row["updated_at"],
        )

    def enqueue(
        self, tool_name: str, arguments: dict[str, Any], *,
        run_at: datetime | None = None, idempotency_key: str | None = None,
        max_attempts: int = 1,
    ) -> Job:
        if not isinstance(tool_name, str) or not tool_name or tool_name.strip() != tool_name:
            raise ValueError("tool_name must be a non-empty normalized string")
        if not isinstance(arguments, dict):
            raise TypeError("arguments must be an object")
        if idempotency_key is not None and (
            not isinstance(idempotency_key, str) or not idempotency_key
            or len(idempotency_key) > 255
        ):
            raise ValueError("idempotency_key must be a non-empty string of at most 255 characters")
        if isinstance(max_attempts, bool) or max_attempts != 1:
            raise ValueError("Automatic retries are disabled for side-effecting tools; use explicit retry after inspection.")
        now = _now()
        due = run_at or now
        if not isinstance(due, datetime) or due.tzinfo is None or due.utcoffset() is None:
            raise ValueError("run_at must be a timezone-aware datetime")
        job_id = str(uuid.uuid4())
        with self._connect() as db:
            if idempotency_key:
                existing = db.execute(
                    "SELECT * FROM jobs WHERE idempotency_key=?", (idempotency_key,)
                ).fetchone()
                if existing:
                    stored_arguments = json.loads(self.cipher.decrypt(existing["arguments_json"]))
                    if existing["tool_name"] != tool_name or stored_arguments != arguments:
                        raise ValueError("idempotency_key already exists with different job content")
                    return self._job(existing)
            db.execute("""
                INSERT INTO jobs (
                    id, tool_name, arguments_json, status, run_at, attempts,
                    max_attempts, idempotency_key, created_at, updated_at
                ) VALUES (?, ?, ?, 'queued', ?, 0, 1, ?, ?, ?)
            """, (
                job_id, tool_name, self.cipher.encrypt(json.dumps(arguments, sort_keys=True)),
                _iso(due), idempotency_key, _iso(now), _iso(now),
            ))
            return self._job(db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone())

    def get(self, job_id: str, include_payload: bool = True) -> Job:
        with self._connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise KeyError(f"Job not found: {job_id}")
        return self._job(row, include_payload=include_payload)

    def list(self, status: str | None = None, limit: int = 100) -> list[Job]:
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        query = "SELECT * FROM jobs"
        params: list[Any] = []
        if status:
            allowed = {"queued", "running", "succeeded", "failed", "interrupted"}
            if status not in allowed:
                raise ValueError("status must be one of: " + ", ".join(sorted(allowed)))
            query += " WHERE status=?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as db:
            return [self._job(row, include_payload=False) for row in db.execute(query, params).fetchall()]

    def claim_next(self, worker_id: str, lease_seconds: int = 300) -> Job | None:
        if not isinstance(worker_id, str) or not worker_id:
            raise ValueError("worker_id is required")
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or lease_seconds < 10:
            raise ValueError("lease_seconds must be at least 10")
        now = _now()
        lease_until = now + timedelta(seconds=lease_seconds)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""
                SELECT * FROM jobs
                WHERE status='queued' AND run_at <= ?
                ORDER BY run_at, created_at LIMIT 1
            """, (_iso(now),)).fetchone()
            if row is None:
                db.commit()
                return None
            changed = db.execute("""
                UPDATE jobs SET status='running', attempts=attempts+1,
                    lease_owner=?, lease_until=?, updated_at=?
                WHERE id=? AND status='queued'
            """, (worker_id, _iso(lease_until), _iso(now), row["id"])).rowcount
            if changed != 1:
                db.rollback()
                return None
            db.commit()
        return self.get(row["id"])

    def renew_lease(self, job_id: str, worker_id: str, lease_seconds: int = 600) -> bool:
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or lease_seconds < 10:
            raise ValueError("lease_seconds must be at least 10")
        now = _now()
        until = _iso(now + timedelta(seconds=lease_seconds))
        with self._connect() as db:
            changed = db.execute("""
                UPDATE jobs SET lease_until=?, updated_at=?
                WHERE id=? AND status='running' AND lease_owner=?
            """, (until, _iso(now), job_id, worker_id)).rowcount
        return changed == 1

    def complete(self, job_id: str, worker_id: str, result: Any) -> Job:
        now = _iso(_now())
        with self._connect() as db:
            changed = db.execute("""
                UPDATE jobs SET status='succeeded', result_json=?, error=NULL,
                    lease_owner=NULL, lease_until=NULL, updated_at=?
                WHERE id=? AND status='running' AND lease_owner=?
            """, (self.cipher.encrypt(json.dumps(result, default=str)), now, job_id, worker_id)).rowcount
        if changed != 1:
            raise RuntimeError("Job lease lost; refusing to record completion")
        return self.get(job_id)

    def fail(self, job_id: str, worker_id: str, error: str) -> Job:
        now = _iso(_now())
        with self._connect() as db:
            changed = db.execute("""
                UPDATE jobs SET status='failed', error=?,
                    lease_owner=NULL, lease_until=NULL, updated_at=?
                WHERE id=? AND status='running' AND lease_owner=?
            """, (self.cipher.encrypt(error[:4000]), now, job_id, worker_id)).rowcount
        if changed != 1:
            raise RuntimeError("Job lease lost; refusing to record failure")
        return self.get(job_id)

    def recover_expired(self) -> int:
        now = _iso(_now())
        with self._connect() as db:
            cursor = db.execute("""
                UPDATE jobs SET status='interrupted',
                    error=?, lease_owner=NULL, lease_until=NULL, updated_at=?
                WHERE status='running' AND lease_until < ?
            """, (self.cipher.encrypt("Worker lease expired; outcome may be unknown. Inspect before retrying."), now, now))
            return cursor.rowcount

    def retry(
        self, job_id: str, *, confirm_external_state_checked: bool = False,
        approval_id: str | None = None,
    ) -> Job:
        if confirm_external_state_checked is not True:
            raise ValueError(
                "Explicitly confirm that the provider was checked for an existing side effect before retrying."
            )
        now = _iso(_now())
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT status, tool_name, arguments_json FROM jobs WHERE id=?", (job_id,),
            ).fetchone()
            if row is None:
                raise KeyError(f"Job not found: {job_id}")
            if row["status"] not in ("failed", "interrupted"):
                raise RuntimeError("Only failed or interrupted jobs can be manually retried")
            arguments = json.loads(self.cipher.decrypt(row["arguments_json"]))
            requires_approval = "approval_id" in arguments
            try:
                from social_bridge.integrations import get_default_registry
                _, registered_tool = get_default_registry().tool(row["tool_name"])
                requires_approval = registered_tool.requires_approval
            except KeyError:
                pass
            if requires_approval:
                if not isinstance(approval_id, str) or not approval_id:
                    raise ValueError("A fresh approval_id is required to retry this write job")
                arguments["approval_id"] = approval_id
            elif approval_id is not None:
                raise ValueError("approval_id is only valid when retrying a write job")
            changed = db.execute("""
                UPDATE jobs SET status='queued', run_at=?, error=NULL,
                    result_json=NULL, arguments_json=?, attempts=0,
                    lease_owner=NULL, lease_until=NULL, updated_at=?
                WHERE id=? AND status IN ('failed','interrupted')
            """, (
                now, self.cipher.encrypt(json.dumps(arguments, sort_keys=True)),
                now, job_id,
            )).rowcount
            if changed != 1:
                raise RuntimeError("Only failed or interrupted jobs can be manually retried")
        return self.get(job_id)

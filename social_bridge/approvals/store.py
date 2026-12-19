"""One-time, argument-bound approval tokens for side-effecting tools."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from social_bridge.connections.store import default_database_path


def _arguments_hash(arguments: dict) -> str:
    payload = {key: value for key, value in arguments.items() if key != "approval_id"}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class ApprovalStore:
    """Approvals are one-time, short-lived, and bound to exact tool arguments."""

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
                CREATE TABLE IF NOT EXISTS execution_approvals (
                    token_hash TEXT PRIMARY KEY,
                    connector TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    connection_id TEXT,
                    arguments_hash TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_execution_approvals_expiry ON execution_approvals(expires_at)")

    def create(
        self, connector: str, tool_name: str, arguments: dict, *,
        ttl_seconds: int = 300,
    ) -> str:
        if not connector or not tool_name or not isinstance(arguments, dict):
            raise ValueError("connector, tool_name, and object arguments are required")
        if not isinstance(ttl_seconds, int) or isinstance(ttl_seconds, bool) or not 30 <= ttl_seconds <= 2_592_000:
            raise ValueError("Approval TTL must be between 30 seconds and 30 days")
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        now = datetime.now(timezone.utc)
        expires = (now + timedelta(seconds=ttl_seconds)).isoformat()
        connection_id = arguments.get("connection_id")
        with self._connect() as db:
            db.execute("DELETE FROM execution_approvals WHERE expires_at < ?", (now.isoformat(),))
            db.execute("""
                INSERT INTO execution_approvals (
                    token_hash, connector, tool_name, connection_id,
                    arguments_hash, expires_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                token_hash, connector, tool_name, connection_id,
                _arguments_hash(arguments), expires, now.isoformat(),
            ))
        return token

    def consume(
        self, token: str, connector: str, tool_name: str, arguments: dict,
    ) -> None:
        if not isinstance(token, str) or not token:
            raise PermissionError("A user-approved execution token is required")
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM execution_approvals WHERE token_hash=?",
                (token_hash,),
            ).fetchone()
            if row is None:
                raise PermissionError("Approval token is unknown, expired, or already used")
            if row["expires_at"] < now:
                db.execute("DELETE FROM execution_approvals WHERE token_hash=?", (token_hash,))
                db.commit()
                raise PermissionError("Approval token has expired")
            expected_hash = _arguments_hash(arguments)
            if (
                row["connector"] != connector
                or row["tool_name"] != tool_name
                or not hmac.compare_digest(row["arguments_hash"], expected_hash)
            ):
                raise PermissionError("Approval token does not match this connector, tool, or argument set")
            db.execute("DELETE FROM execution_approvals WHERE token_hash=?", (token_hash,))
            db.commit()

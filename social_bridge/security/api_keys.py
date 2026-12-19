"""Hashed API-key management for authenticated remote REST access."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from social_bridge.connections.store import default_database_path


class APIKeyStore:
    ITERATIONS = 310_000

    def __init__(self, database_path: str | Path | None = None):
        self.database_path = Path(database_path or default_database_path()).expanduser()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()
        try:
            self.database_path.parent.chmod(0o700)
            self.database_path.chmod(0o600)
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
                CREATE TABLE IF NOT EXISTS api_keys (
                    key_id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    salt BLOB NOT NULL,
                    digest BLOB NOT NULL,
                    scopes_json TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('active','revoked')),
                    created_at TEXT NOT NULL,
                    expires_at TEXT
                )
            """)

    @classmethod
    def _derive(cls, token: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", token.encode("utf-8"), salt, cls.ITERATIONS)

    def create(
        self, label: str, scopes: list[str], expires_at: str | None = None,
    ) -> tuple[str, dict]:
        allowed = {"read", "execute", "jobs", "connections", "admin"}
        if not isinstance(label, str) or not label.strip():
            raise ValueError("API key label is required")
        if not isinstance(scopes, list) or any(not isinstance(scope, str) for scope in scopes):
            raise ValueError("API key scopes must be a list of strings")
        normalized = sorted(set(scopes))
        if not label.strip():
            raise ValueError("API key label is required")
        if not normalized or not set(normalized).issubset(allowed):
            raise ValueError("Scopes must be selected from: " + ", ".join(sorted(allowed)))
        if expires_at:
            expiry = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                raise ValueError("expires_at must include a timezone")
            expires_at = expiry.astimezone(timezone.utc).isoformat()
        key_id = secrets.token_hex(6)
        token = f"sb_live_{key_id}_{secrets.token_urlsafe(32)}"
        salt = secrets.token_bytes(16)
        digest = self._derive(token, salt)
        created = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute("""
                INSERT INTO api_keys
                (key_id, label, salt, digest, scopes_json, status, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, 'active', ?, ?)
            """, (key_id, label.strip(), salt, digest, json.dumps(normalized), created, expires_at))
        return token, {
            "key_id": key_id, "label": label.strip(), "scopes": normalized,
            "status": "active", "created_at": created, "expires_at": expires_at,
        }

    def verify(self, token: str) -> dict | None:
        if not isinstance(token, str) or len(token) > 256:
            return None
        parts = token.split("_", 3)
        if len(parts) != 4 or parts[0:2] != ["sb", "live"] or not parts[3]:
            return None
        key_id = parts[2]
        with self._connect() as db:
            row = db.execute("SELECT * FROM api_keys WHERE key_id=?", (key_id,)).fetchone()
        if row is None or row["status"] != "active":
            return None
        if row["expires_at"]:
            expiry = datetime.fromisoformat(row["expires_at"])
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            if expiry <= datetime.now(timezone.utc):
                return None
        candidate = self._derive(token, row["salt"])
        if not hmac.compare_digest(candidate, row["digest"]):
            return None
        return {
            "key_id": row["key_id"], "label": row["label"],
            "scopes": json.loads(row["scopes_json"]),
        }

    def list(self, include_revoked: bool = False) -> list[dict]:
        query = "SELECT key_id, label, scopes_json, status, created_at, expires_at FROM api_keys"
        if not include_revoked:
            query += " WHERE status='active'"
        query += " ORDER BY created_at DESC"
        with self._connect() as db:
            rows = db.execute(query).fetchall()
        return [{
            "key_id": row["key_id"], "label": row["label"],
            "scopes": json.loads(row["scopes_json"]), "status": row["status"],
            "created_at": row["created_at"], "expires_at": row["expires_at"],
        } for row in rows]

    def revoke(self, key_id: str) -> None:
        with self._connect() as db:
            cursor = db.execute(
                "UPDATE api_keys SET status='revoked', digest=? WHERE key_id=? AND status='active'",
                (secrets.token_bytes(32), key_id),
            )
        if cursor.rowcount == 0:
            raise KeyError(f"Active API key not found: {key_id}")

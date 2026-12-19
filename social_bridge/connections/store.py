"""SQLite-backed connection metadata with encrypted credentials."""
from __future__ import annotations

import json
from contextlib import contextmanager
import os
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from social_bridge.security.secrets import SecretCipher


def default_database_path() -> Path:
    configured = os.environ.get("SOCIAL_BRIDGE_DATABASE")
    if configured:
        return Path(configured).expanduser()
    data_dir = Path(os.environ.get(
        "SOCIAL_BRIDGE_DATA_DIR",
        str(Path.home() / ".local" / "share" / "social-bridge"),
    )).expanduser()
    return data_dir / "social-bridge.sqlite3"


@dataclass(frozen=True)
class Connection:
    id: str
    connector: str
    account_id: str
    account_label: str | None
    status: str
    scopes: tuple[str, ...]
    expires_at: str | None
    created_at: str
    updated_at: str


class ConnectionStore:
    """Store connection metadata separately from encrypted credential material."""

    def __init__(self, database_path: str | Path | None = None, cipher: SecretCipher | None = None):
        self.database_path = Path(database_path or default_database_path()).expanduser()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._cipher = cipher
        self._initialize()
        try:
            os.chmod(self.database_path.parent, 0o700)
            if self.database_path.exists():
                os.chmod(self.database_path, 0o600)
        except OSError:
            pass

    @property
    def cipher(self) -> SecretCipher:
        if self._cipher is None:
            self._cipher = SecretCipher()
        return self._cipher

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.database_path, timeout=30)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA journal_mode = WAL")
            yield connection
            if connection.in_transaction:
                connection.commit()
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS connections (
                    id TEXT PRIMARY KEY,
                    connector TEXT NOT NULL,
                    account_id TEXT NOT NULL,
                    account_label TEXT,
                    status TEXT NOT NULL CHECK(status IN ('connected', 'revoked', 'expired', 'error')),
                    scopes_json TEXT NOT NULL,
                    expires_at TEXT,
                    credential_ciphertext BLOB NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(connector, account_id)
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_connections_connector ON connections(connector)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS oauth_states (
                    state_hash TEXT PRIMARY KEY,
                    connector TEXT NOT NULL,
                    redirect_uri TEXT NOT NULL,
                    verifier_ciphertext BLOB NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_oauth_states_expiry ON oauth_states(expires_at)")

    @staticmethod
    def _record(row: sqlite3.Row) -> Connection:
        return Connection(
            id=row["id"], connector=row["connector"], account_id=row["account_id"],
            account_label=row["account_label"], status=row["status"],
            scopes=tuple(json.loads(row["scopes_json"])),
            expires_at=row["expires_at"], created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def save(
        self, connector: str, account_id: str, credential: str, *,
        account_label: str | None = None, scopes: Iterable[str] = (),
        expires_at: str | None = None,
    ) -> Connection:
        if not isinstance(connector, str) or not connector.strip():
            raise ValueError("connector must be a non-empty string")
        if not isinstance(account_id, str) or not account_id.strip():
            raise ValueError("account_id must be a non-empty string")
        if not isinstance(credential, str) or not credential:
            raise ValueError("credential must be a non-empty string")
        if account_label is not None and not isinstance(account_label, str):
            raise ValueError("account_label must be a string")
        if isinstance(scopes, (str, bytes)):
            raise ValueError("scopes must be an iterable of strings, not a single string")
        try:
            normalized_scopes = set(scopes)
        except TypeError as exc:
            raise ValueError("scopes must be an iterable of strings") from exc
        if any(not isinstance(scope, str) or not scope for scope in normalized_scopes):
            raise ValueError("scopes must contain only non-empty strings")
        encrypted = self.cipher.encrypt(credential)
        now = datetime.now(timezone.utc).isoformat()
        connection_id = str(uuid.uuid4())
        with self._connect() as db:
            db.execute("""
                INSERT INTO connections (
                    id, connector, account_id, account_label, status, scopes_json,
                    expires_at, credential_ciphertext, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'connected', ?, ?, ?, ?, ?)
                ON CONFLICT(connector, account_id) DO UPDATE SET
                    account_label=excluded.account_label,
                    status='connected',
                    scopes_json=excluded.scopes_json,
                    expires_at=excluded.expires_at,
                    credential_ciphertext=excluded.credential_ciphertext,
                    updated_at=excluded.updated_at
            """, (
                connection_id, connector, account_id, account_label,
                json.dumps(sorted(normalized_scopes)), expires_at, encrypted, now, now,
            ))
            row = db.execute(
                "SELECT * FROM connections WHERE connector=? AND account_id=?",
                (connector, account_id),
            ).fetchone()
            return self._record(row)

    def save_api_key(
        self, connector: str, account_id: str, api_key: str, *,
        account_label: str | None = None, scopes: Iterable[str] = (),
    ) -> Connection:
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("api_key must be a non-empty string")
        return self.save(
            connector, account_id,
            json.dumps({"auth_type": "api_key", "api_key": api_key}),
            account_label=account_label, scopes=scopes,
        )

    def list(self, connector: str | None = None, include_revoked: bool = False) -> list[Connection]:
        query = "SELECT * FROM connections WHERE 1=1"
        params: list[object] = []
        if connector:
            query += " AND connector=?"
            params.append(connector)
        if not include_revoked:
            query += " AND status='connected'"
        query += " ORDER BY connector, account_id"
        with self._connect() as db:
            return [self._record(row) for row in db.execute(query, params).fetchall()]

    def get_metadata(self, connection_id: str, *, include_revoked: bool = False) -> Connection:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM connections WHERE id=?", (connection_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"Connection not found: {connection_id}")
        connection = self._record(row)
        if not include_revoked and connection.status != "connected":
            raise PermissionError("Connection is not active")
        return connection

    def get_credential(self, connection_id: str) -> str:
        with self._connect() as db:
            row = db.execute(
                "SELECT credential_ciphertext, status FROM connections WHERE id=?",
                (connection_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"Connection not found: {connection_id}")
        if row["status"] != "connected":
            raise PermissionError("Connection is not active")
        return self.cipher.decrypt(row["credential_ciphertext"])

    def get_api_key(self, connection_id: str) -> str:
        try:
            credential = json.loads(self.get_credential(connection_id))
        except json.JSONDecodeError as exc:
            raise ValueError("Connection does not contain a structured API-key credential") from exc
        if not isinstance(credential, dict) or credential.get("auth_type") != "api_key":
            raise ValueError("Connection does not use API-key authentication")
        api_key = credential.get("api_key")
        if not isinstance(api_key, str) or not api_key:
            raise ValueError("Stored API-key credential is invalid")
        return api_key

    def revoke(self, connection_id: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            cursor = db.execute(
                "UPDATE connections SET status='revoked', credential_ciphertext=?, updated_at=? WHERE id=?",
                (self.cipher.encrypt("revoked"), now, connection_id),
            )
            if cursor.rowcount == 0:
                raise KeyError(f"Connection not found: {connection_id}")

    def create_oauth_state(
        self, state: str, connector: str, redirect_uri: str,
        verifier: str, expires_at: str,
    ) -> None:
        import hashlib
        now = datetime.now(timezone.utc).isoformat()
        state_hash = hashlib.sha256(state.encode("utf-8")).hexdigest()
        with self._connect() as db:
            db.execute("DELETE FROM oauth_states WHERE expires_at < ?", (now,))
            db.execute("""
                INSERT INTO oauth_states (
                    state_hash, connector, redirect_uri, verifier_ciphertext,
                    expires_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                state_hash, connector, redirect_uri,
                self.cipher.encrypt(verifier), expires_at, now,
            ))

    def consume_oauth_state(self, state: str) -> dict:
        import hashlib
        if not isinstance(state, str) or not state:
            raise ValueError("OAuth state must be a non-empty string")
        state_hash = hashlib.sha256(state.encode("utf-8")).hexdigest()
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM oauth_states WHERE state_hash=?", (state_hash,)
            ).fetchone()
            if row is None:
                raise KeyError("OAuth state is unknown or already used")
            db.execute("DELETE FROM oauth_states WHERE state_hash=?", (state_hash,))
            db.commit()
        if row["expires_at"] < now:
            raise PermissionError("OAuth state has expired; restart authorization")
        return {
            "connector": row["connector"],
            "redirect_uri": row["redirect_uri"],
            "verifier": self.cipher.decrypt(row["verifier_ciphertext"]),
        }

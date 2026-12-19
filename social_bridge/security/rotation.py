"""Atomic Fernet master-key rotation for all encrypted backend records."""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

from social_bridge.connections.store import default_database_path
from social_bridge.security.secrets import SecretCipher, SecretConfigurationError


_ENCRYPTED_COLUMNS = {
    "connections": ("credential_ciphertext",),
    "oauth_states": ("verifier_ciphertext",),
    "jobs": ("arguments_json", "result_json", "error"),
}


def rotate_master_key(
    new_key: str,
    *,
    database_path: str | Path | None = None,
    old_key: str | None = None,
) -> dict[str, int]:
    """Re-encrypt all persisted secrets in one SQLite transaction.

    Legacy plaintext job fields from earlier releases are encrypted during
    rotation. Any invalid ciphertext aborts the entire transaction.
    """
    current_raw = old_key if old_key is not None else os.environ.get("SOCIAL_BRIDGE_MASTER_KEY")
    if not current_raw:
        raise SecretConfigurationError("SOCIAL_BRIDGE_MASTER_KEY must contain the current key.")
    if not isinstance(new_key, str) or not new_key:
        raise ValueError("A new Fernet key is required.")
    if current_raw == new_key:
        raise ValueError("The new master key must differ from the current master key.")

    old_cipher = SecretCipher(current_raw)
    new_cipher = SecretCipher(new_key)
    path = Path(database_path or default_database_path()).expanduser()
    if not path.exists():
        raise FileNotFoundError(f"Social Bridge database not found: {path}")

    counts: dict[str, int] = {}
    db = sqlite3.connect(path, timeout=30, isolation_level=None)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        existing_tables = {
            row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        for table, columns in _ENCRYPTED_COLUMNS.items():
            if table not in existing_tables:
                continue
            changed_rows = set()
            for column in columns:
                rows = db.execute(
                    f"SELECT rowid, {column} FROM {table} WHERE {column} IS NOT NULL"
                ).fetchall()
                for row_id, stored in rows:
                    raw = stored.encode("utf-8") if isinstance(stored, str) else bytes(stored)
                    try:
                        plaintext = old_cipher.decrypt(raw)
                    except SecretConfigurationError:
                        # Only the historical job queue stored plaintext payloads.
                        if table != "jobs" or raw.startswith(b"gAAAA"):
                            raise
                        plaintext = raw.decode("utf-8")
                        if column in ("arguments_json", "result_json"):
                            json.loads(plaintext)
                    encrypted = new_cipher.encrypt(plaintext)
                    db.execute(
                        f"UPDATE {table} SET {column}=? WHERE rowid=?",
                        (encrypted, row_id),
                    )
                    changed_rows.add(row_id)
            counts[table] = len(changed_rows)
        db.commit()
    except Exception:
        if db.in_transaction:
            db.rollback()
        raise
    finally:
        db.close()

    try:
        path.parent.chmod(0o700)
        path.chmod(0o600)
    except OSError:
        pass
    return counts

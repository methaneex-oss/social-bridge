"""Authenticated encryption for connection credentials.

The master key must be supplied through SOCIAL_BRIDGE_MASTER_KEY. Social Bridge
never silently creates or stores a master key beside encrypted credentials.
"""
from __future__ import annotations

import os

from cryptography.fernet import Fernet, InvalidToken


class SecretConfigurationError(RuntimeError):
    """Raised when credential encryption is not configured safely."""


class SecretCipher:
    def __init__(self, key: str | bytes | None = None):
        raw = key if key is not None else os.environ.get("SOCIAL_BRIDGE_MASTER_KEY")
        if not raw:
            raise SecretConfigurationError(
                "SOCIAL_BRIDGE_MASTER_KEY is not set. Generate a Fernet key and "
                "provide it through your process environment or secret manager."
            )
        if isinstance(raw, str):
            raw = raw.encode("ascii")
        try:
            self._fernet = Fernet(raw)
        except (ValueError, TypeError) as exc:
            raise SecretConfigurationError(
                "SOCIAL_BRIDGE_MASTER_KEY must be a valid URL-safe base64 Fernet key."
            ) from exc

    @staticmethod
    def generate_key() -> str:
        return Fernet.generate_key().decode("ascii")

    def encrypt(self, value: str) -> bytes:
        if not isinstance(value, str) or not value:
            raise ValueError("Secret value must be a non-empty string")
        return self._fernet.encrypt(value.encode("utf-8"))

    def decrypt(self, value: bytes) -> str:
        try:
            return self._fernet.decrypt(value).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError) as exc:
            raise SecretConfigurationError(
                "Credential decryption failed. The master key may be wrong or data corrupted."
            ) from exc

"""Generic OAuth 2.0 Authorization Code + PKCE workflow.

Provider endpoints and client configuration are supplied through environment
variables. This module deliberately does not assume every provider implements
identical OAuth extensions or account-discovery APIs.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable
from urllib.parse import urlsplit

from social_bridge.connections import ConnectionStore


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_NO_REDIRECT_OPENER = urllib.request.build_opener(_NoRedirectHandler)
MAX_OAUTH_RESPONSE_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class OAuth2Config:
    connector: str
    client_id: str
    authorization_url: str
    token_url: str
    redirect_uri: str
    scopes: tuple[str, ...]
    client_secret: str | None = None
    token_auth_method: str = "client_secret_post"
    use_pkce: bool = True
    account_info_url: str | None = None
    account_id_json_path: str | None = None
    account_label_json_path: str | None = None
    scope_separator: str = "space"

    def __post_init__(self):
        if not self.connector or not self.client_id:
            raise ValueError("connector and client_id are required")
        for name, value in (
            ("authorization_url", self.authorization_url),
            ("token_url", self.token_url),
        ):
            parsed = urlsplit(value)
            if (
                parsed.scheme != "https" or not parsed.hostname
                or parsed.username or parsed.password or parsed.fragment
            ):
                raise ValueError(f"{name} must be an absolute HTTPS URL without userinfo or fragment")
        redirect = urlsplit(self.redirect_uri)
        local_http = redirect.scheme == "http" and redirect.hostname in (
            "localhost", "127.0.0.1", "::1",
        )
        if (
            not ((redirect.scheme == "https" and redirect.hostname) or local_http)
            or redirect.username or redirect.password or redirect.fragment
        ):
            raise ValueError("redirect_uri must use HTTPS or loopback HTTP, without userinfo or fragment")
        if self.token_auth_method not in (
            "client_secret_post", "client_secret_basic", "none",
        ):
            raise ValueError("Unsupported OAuth token authentication method")
        if self.scope_separator not in ("space", "comma"):
            raise ValueError("scope_separator must be space or comma")
        if self.account_info_url:
            profile_url = urlsplit(self.account_info_url)
            if (
                profile_url.scheme != "https" or not profile_url.hostname
                or profile_url.username or profile_url.password or profile_url.fragment
            ):
                raise ValueError("account_info_url must be an absolute HTTPS URL without userinfo or fragment")
            if not self.account_id_json_path:
                raise ValueError("account_id_json_path is required with account_info_url")
        elif self.account_id_json_path or self.account_label_json_path:
            raise ValueError("account_info_url is required for account identity JSON paths")

    @classmethod
    def from_environment(cls, connector: str) -> "OAuth2Config":
        if not isinstance(connector, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", connector):
            raise ValueError("connector must be a normalized lowercase identifier")
        prefix = "SOCIAL_BRIDGE_" + connector.upper().replace("-", "_") + "_OAUTH_"
        def required(name):
            value = os.environ.get(prefix + name)
            if not value:
                raise RuntimeError(f"Missing environment variable {prefix + name}")
            return value
        scopes = tuple(
            item.strip() for item in os.environ.get(prefix + "SCOPES", "").split(",")
            if item.strip()
        )
        auth_method = os.environ.get(prefix + "TOKEN_AUTH_METHOD", "client_secret_post")
        if auth_method not in ("client_secret_post", "client_secret_basic", "none"):
            raise ValueError("TOKEN_AUTH_METHOD must be client_secret_post, client_secret_basic, or none")
        return cls(
            connector=connector,
            client_id=required("CLIENT_ID"),
            authorization_url=required("AUTHORIZATION_URL"),
            token_url=required("TOKEN_URL"),
            redirect_uri=required("REDIRECT_URI"),
            scopes=scopes,
            client_secret=os.environ.get(prefix + "CLIENT_SECRET"),
            token_auth_method=auth_method,
            use_pkce=os.environ.get(prefix + "PKCE", "true").lower() not in ("0", "false", "no"),
            account_info_url=os.environ.get(prefix + "ACCOUNT_INFO_URL"),
            account_id_json_path=os.environ.get(prefix + "ACCOUNT_ID_JSON_PATH"),
            account_label_json_path=os.environ.get(prefix + "ACCOUNT_LABEL_JSON_PATH"),
            scope_separator=os.environ.get(prefix + "SCOPE_SEPARATOR", "space"),
        )


class OAuth2Client:
    def __init__(
        self,
        config: OAuth2Config,
        store: ConnectionStore | None = None,
        post: Callable[[str, dict[str, str], dict[str, str]], dict] | None = None,
        get: Callable[[str, dict[str, str]], dict] | None = None,
    ):
        self.config = config
        self.store = store or ConnectionStore()
        self._post = post or self._http_post
        self._get = get or self._http_get_json

    @staticmethod
    def _http_post(url: str, form: dict[str, str], headers: dict[str, str]) -> dict:
        data = urllib.parse.urlencode(form).encode("utf-8")
        request = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with _NO_REDIRECT_OPENER.open(request, timeout=30) as response:
                payload = response.read(MAX_OAUTH_RESPONSE_BYTES + 1)
                if len(payload) > MAX_OAUTH_RESPONSE_BYTES:
                    raise RuntimeError("OAuth token endpoint response exceeded the 2 MiB limit")
        except urllib.error.HTTPError as exc:
            exc.close()
            raise RuntimeError(f"OAuth token endpoint returned HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"OAuth token endpoint unavailable: {exc.reason}") from exc
        try:
            result = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuntimeError("OAuth token endpoint returned invalid JSON") from exc
        if not isinstance(result, dict) or result.get("error"):
            error_code = result.get("error") if isinstance(result, dict) else None
            raise RuntimeError(f"OAuth token exchange failed: {error_code or 'invalid response'}")
        if not result.get("access_token"):
            raise RuntimeError("OAuth token response did not contain access_token")
        return result

    @staticmethod
    def _http_get_json(url: str, headers: dict[str, str]) -> dict:
        request = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with _NO_REDIRECT_OPENER.open(request, timeout=30) as response:
                payload = response.read(MAX_OAUTH_RESPONSE_BYTES + 1)
                if len(payload) > MAX_OAUTH_RESPONSE_BYTES:
                    raise RuntimeError("OAuth account-info response exceeded the 2 MiB limit")
        except urllib.error.HTTPError as exc:
            exc.close()
            raise RuntimeError(f"OAuth account-info endpoint returned HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"OAuth account-info endpoint unavailable: {exc.reason}") from exc
        try:
            result = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuntimeError("OAuth account-info endpoint returned invalid JSON") from exc
        if not isinstance(result, dict):
            raise RuntimeError("OAuth account-info endpoint returned a non-object response")
        return result

    @staticmethod
    def _json_path(payload: dict, path: str):
        value = payload
        for part in path.split("."):
            if isinstance(value, list) and part.isdigit():
                index = int(part)
                if index >= len(value):
                    return None
                value = value[index]
            elif isinstance(value, dict) and part in value:
                value = value[part]
            else:
                return None
        return value

    def _discover_account(self, access_token: str) -> tuple[str, str | None]:
        if not self.config.account_info_url or not self.config.account_id_json_path:
            raise ValueError(
                "account_id is required unless provider account discovery is configured "
                "with ACCOUNT_INFO_URL and ACCOUNT_ID_JSON_PATH"
            )
        profile = self._get(
            self.config.account_info_url,
            {"Accept": "application/json", "Authorization": "Bearer " + access_token},
        )
        account_id = self._json_path(profile, self.config.account_id_json_path)
        if not isinstance(account_id, (str, int)) or not str(account_id):
            raise RuntimeError("Provider account discovery did not return a valid account ID")
        label = None
        if self.config.account_label_json_path:
            candidate = self._json_path(profile, self.config.account_label_json_path)
            if isinstance(candidate, (str, int)) and str(candidate):
                label = str(candidate)
        return str(account_id), label

    def begin(self, state_ttl_seconds: int = 600) -> dict:
        if state_ttl_seconds < 60 or state_ttl_seconds > 1800:
            raise ValueError("OAuth state TTL must be between 60 and 1800 seconds")
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("ascii")).digest()
        ).rstrip(b"=").decode("ascii")
        params = {
            "response_type": "code",
            "client_id": self.config.client_id,
            "redirect_uri": self.config.redirect_uri,
            "state": state,
        }
        if self.config.scopes:
            params["scope"] = ("," if self.config.scope_separator == "comma" else " ").join(self.config.scopes)
        if self.config.use_pkce:
            params["code_challenge"] = challenge
            params["code_challenge_method"] = "S256"
        expires = datetime.now(timezone.utc) + timedelta(seconds=state_ttl_seconds)
        self.store.create_oauth_state(
            state, self.config.connector, self.config.redirect_uri,
            verifier, expires.isoformat(),
        )
        separator = "&" if "?" in self.config.authorization_url else "?"
        return {
            "authorization_url": self.config.authorization_url + separator + urllib.parse.urlencode(params),
            "state": state,
            "expires_at": expires.isoformat(),
        }

    def _token_request(self, form: dict[str, str]) -> dict:
        headers = {"Accept": "application/json"}
        if self.config.token_auth_method == "client_secret_basic":
            if not self.config.client_secret:
                raise RuntimeError("OAuth client secret is required for client_secret_basic")
            raw = f"{self.config.client_id}:{self.config.client_secret}".encode("utf-8")
            headers["Authorization"] = "Basic " + base64.b64encode(raw).decode("ascii")
        elif self.config.token_auth_method == "client_secret_post":
            if not self.config.client_secret:
                raise RuntimeError("OAuth client secret is required for client_secret_post")
            form["client_secret"] = self.config.client_secret
            form["client_id"] = self.config.client_id
        else:
            form["client_id"] = self.config.client_id
        result = self._post(self.config.token_url, form, headers)
        if not isinstance(result, dict) or not isinstance(result.get("access_token"), str) or not result["access_token"]:
            raise RuntimeError("OAuth token endpoint did not return a valid access_token")
        return result

    def complete(
        self, state: str, code: str, account_id: str | None = None, *,
        account_label: str | None = None,
    ):
        if not isinstance(state, str) or not state or not isinstance(code, str) or not code:
            raise ValueError("OAuth state and code must be non-empty strings")
        if account_id is not None and (
            not isinstance(account_id, str) or not account_id.strip()
        ):
            raise ValueError("account_id must be a non-empty string when supplied")
        if account_label is not None and (
            not isinstance(account_label, str) or not account_label.strip()
        ):
            raise ValueError("account_label must be a non-empty string when supplied")
        if account_id is None and (
            not self.config.account_info_url or not self.config.account_id_json_path
        ):
            raise ValueError(
                "account_id is required unless provider account discovery is configured"
            )
        pending = self.store.consume_oauth_state(state)
        if pending["connector"] != self.config.connector:
            raise PermissionError("OAuth state belongs to a different connector")
        form = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": pending["redirect_uri"],
        }
        if self.config.use_pkce:
            form["code_verifier"] = pending["verifier"]
        tokens = self._token_request(form)
        if account_id is None:
            account_id, discovered_label = self._discover_account(tokens["access_token"])
            if account_label is None:
                account_label = discovered_label
        expires_in = int(tokens.get("expires_in", 0) or 0)
        expires_at = (
            (datetime.now(timezone.utc) + timedelta(seconds=expires_in)).isoformat()
            if expires_in > 0 else None
        )
        scopes = tokens.get("scope")
        if isinstance(scopes, str):
            scopes = scopes.replace(",", " ").split()
        if not isinstance(scopes, list):
            scopes = list(self.config.scopes)
        connection = self.store.save(
            self.config.connector, account_id, json.dumps(tokens),
            account_label=account_label, scopes=scopes, expires_at=expires_at,
        )
        return connection

    def refresh(self, connection_id: str):
        connection = next(
            (item for item in self.store.list(include_revoked=True) if item.id == connection_id),
            None,
        )
        if connection is None:
            raise KeyError(f"Connection not found: {connection_id}")
        if connection.connector != self.config.connector:
            raise ValueError("Connection belongs to a different OAuth connector")
        if connection.status != "connected":
            raise PermissionError("Connection is not active")
        tokens = json.loads(self.store.get_credential(connection_id))
        refresh_token = tokens.get("refresh_token")
        if not refresh_token:
            raise RuntimeError("This connection has no refresh_token; reauthorization is required")
        fresh = self._token_request({
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        })
        if not fresh.get("refresh_token"):
            fresh["refresh_token"] = refresh_token
        expires_in = int(fresh.get("expires_in", 0) or 0)
        expires_at = (
            (datetime.now(timezone.utc) + timedelta(seconds=expires_in)).isoformat()
            if expires_in > 0 else None
        )
        scopes = fresh.get("scope")
        if isinstance(scopes, str):
            scopes = scopes.replace(",", " ").split()
        if not isinstance(scopes, list):
            scopes = list(connection.scopes)
        return self.store.save(
            connection.connector, connection.account_id, json.dumps(fresh),
            account_label=connection.account_label, scopes=scopes,
            expires_at=expires_at,
        )

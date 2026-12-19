"""Shared helpers for Social Bridge (stdlib only, no installs).

Secrets live in secrets/ next to this file and NEVER leave this device
except as OAuth tokens sent to Google/Meta/TikTok/X over HTTPS.
"""

import json
import logging
import os
import re
import time
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SECRETS = HERE / "secrets"
META_GRAPH = "https://graph.facebook.com/v21.0"
log = logging.getLogger(__name__)


def load_json(name):
    p = SECRETS / name
    if not p.exists():
        return None
    if "token" in name:
        log.warning(
            "Reading legacy plaintext credential file %s; migrate this account to the encrypted connection store.",
            p,
        )
    return json.loads(p.read_text(encoding="utf-8"))


def save_json(name, data):
    SECRETS.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(SECRETS, 0o700)
    except OSError:
        pass
    p = SECRETS / name
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


def _write_curl_headers(
    path, headers, *, url, method, response_headers_path, body_path,
    data_path=None, form_fields=None,
):
    """Write all curl options to a private config; secrets never enter argv."""
    lines = [
        "silent",
        "max-time = 180",
        "max-filesize = 10485760",
        "request = " + json.dumps(method.upper()),
        "dump-header = " + json.dumps(response_headers_path),
        "output = " + json.dumps(body_path),
        "write-out = " + json.dumps("%{http_code}"),
    ]
    for key, value in headers.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise TypeError("HTTP header names and values must be strings")
        if any(char in key or char in value for char in ("\r", "\n")):
            raise ValueError("HTTP header names and values must not contain newlines")
        lines.append("header = " + json.dumps(f"{key}: {value}"))
    if data_path is not None:
        lines.append("data-binary = " + json.dumps("@" + data_path))
    for field in form_fields or ():
        lines.append("form = " + json.dumps(field))
    lines.append("url = " + json.dumps(url))
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def _validate_provider_url(url):
    parsed = urllib.parse.urlsplit(url)
    if (
        parsed.scheme != "https" or not parsed.hostname
        or parsed.username or parsed.password or parsed.fragment
    ):
        raise ValueError("Provider HTTP requests require an absolute HTTPS URL without userinfo or fragment")


def _safe_http_error(status, method, url):
    from urllib.parse import urlsplit
    parsed = urlsplit(url)
    host = parsed.hostname or "unknown-host"
    return RuntimeError(f"HTTP {status} {method.upper()} request to {host}; response body suppressed")


def http(method, url, data=None, headers=None, form=False, params=None):
    """curl-backed HTTP transport with private header files and redacted errors."""
    import subprocess
    import tempfile

    _validate_provider_url(url)
    h = dict(headers or {})
    body = None
    if params:
        parsed = urllib.parse.urlsplit(url)
        separator = "&" if parsed.query else "?"
        url = f"{url}{separator}{urllib.parse.urlencode(params)}"
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            h.setdefault("Content-Type", "application/x-www-form-urlencoded")
        elif isinstance(data, (str, bytes)):
            body = data.encode() if isinstance(data, str) else data
        else:
            body = json.dumps(data).encode()
            h.setdefault("Content-Type", "application/json")

    with tempfile.TemporaryDirectory() as td:
        header_config = os.path.join(td, "curl-headers.conf")
        body_path = os.path.join(td, "body")
        response_headers_path = os.path.join(td, "response-headers")
        data_path = None
        if body is not None:
            data_path = os.path.join(td, "request-body")
            Path(data_path).write_bytes(body)
            try:
                os.chmod(data_path, 0o600)
            except OSError:
                pass
        _write_curl_headers(
            header_config, h, url=url, method=method,
            response_headers_path=response_headers_path, body_path=body_path,
            data_path=data_path,
        )
        try:
            os.chmod(header_config, 0o600)
        except OSError:
            pass
        cmd = ["curl", "--disable", "--config", header_config]
        out = subprocess.run(cmd, capture_output=True, text=True)
        if out.returncode != 0:
            raise RuntimeError(f"HTTP transport failed (curl exit {out.returncode})")
        status_text = out.stdout.strip()
        if not status_text.isdigit():
            raise RuntimeError("HTTP transport returned an invalid status code")
        status = int(status_text)
        response_headers = {}
        if os.path.exists(response_headers_path):
            for line in Path(response_headers_path).read_text(errors="ignore").splitlines():
                if ": " in line:
                    key, value = line.split(": ", 1)
                    response_headers[key] = value.strip()
        raw = Path(body_path).read_bytes() if os.path.exists(body_path) else b""
        if status >= 400 and status != 308:
            raise _safe_http_error(status, method, url)
        return status, response_headers, raw


def http_multipart(method, url, fields=None, files=None, headers=None):
    """curl-backed multipart transport; authentication headers stay out of argv."""
    import subprocess
    import tempfile

    _validate_provider_url(url)
    with tempfile.TemporaryDirectory() as td:
        header_config = os.path.join(td, "curl-headers.conf")
        response_headers_path = os.path.join(td, "response-headers")
        body_path = os.path.join(td, "body")
        safe_headers = {
            key: value for key, value in (headers or {}).items()
            if key.lower() != "content-type"
        }
        form_fields = []
        for key, value in (fields or {}).items():
            if (
                not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", key)
                or not isinstance(value, str) or "\r" in value or "\n" in value
            ):
                raise ValueError("Multipart field names and values must be safe strings")
            form_fields.append(f"{key}={value}")
        for field, file_info in (files or {}).items():
            if not isinstance(field, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", field):
                raise ValueError("Multipart file field name is invalid")
            if not isinstance(file_info, tuple) or len(file_info) != 3:
                raise ValueError("Multipart file values must be (filename, bytes, content_type)")
            filename, content, content_type = file_info
            if not isinstance(filename, str) or not isinstance(content, bytes):
                raise TypeError("Multipart filenames must be strings and file contents must be bytes")
            if not isinstance(content_type, str) or not re.fullmatch(r"[A-Za-z0-9.+-]+/[A-Za-z0-9.+-]+", content_type):
                raise ValueError("Multipart content_type must be a valid media type")
            safe_filename = re.sub(r"[^A-Za-z0-9_.-]", "_", Path(filename).name)
            file_path = os.path.join(td, f"upload-{len(os.listdir(td))}")
            Path(file_path).write_bytes(content)
            try:
                os.chmod(file_path, 0o600)
            except OSError:
                pass
            form_fields.append(f"{field}=@{file_path};filename={safe_filename};type={content_type}")
        _write_curl_headers(
            header_config, safe_headers, url=url, method=method,
            response_headers_path=response_headers_path, body_path=body_path,
            form_fields=form_fields,
        )
        try:
            os.chmod(header_config, 0o600)
        except OSError:
            pass
        cmd = ["curl", "--disable", "--config", header_config]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"HTTP multipart transport failed (curl exit {result.returncode})")
        status_text = result.stdout.strip()
        if not status_text.isdigit():
            raise RuntimeError("HTTP multipart transport returned an invalid status code")
        status = int(status_text)
        response_headers = {}
        if os.path.exists(response_headers_path):
            for line in Path(response_headers_path).read_text(errors="ignore").splitlines():
                if ": " in line:
                    key, value = line.split(": ", 1)
                    response_headers[key] = value.strip()
        response_body = Path(body_path).read_bytes() if os.path.exists(body_path) else b""
        if status >= 400:
            raise _safe_http_error(status, method, url)
        return status, response_headers, response_body


def http_multipart(method, url, fields=None, files=None, headers=None):
    """curl-backed multipart/form-data request for media upload APIs."""
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        header_path = os.path.join(td, "headers")
        body_path = os.path.join(td, "body")
        cmd = [
            "curl", "-s", "--max-time", "180", "-X", method,
            "-D", header_path, "-o", body_path, "-w", "%{http_code}",
        ]
        for key, value in (headers or {}).items():
            if key.lower() != "content-type":
                cmd += ["-H", f"{key}: {value}"]
        for key, value in (fields or {}).items():
            cmd += ["-F", f"{key}={value}"]
        for field, file_info in (files or {}).items():
            filename, content, content_type = file_info
            file_path = os.path.join(td, f"upload-{len(os.listdir(td))}")
            with open(file_path, "wb") as output:
                output.write(content)
            cmd += ["-F", f"{field}=@{file_path};filename={filename};type={content_type}"]
        cmd.append(url)
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"curl multipart failed {result.returncode}: {result.stderr[:400]}")
        status = int(result.stdout.strip()[-3:])
        response_headers = {}
        if os.path.exists(header_path):
            for line in open(header_path, errors="ignore").read().splitlines():
                if ": " in line:
                    key, value = line.split(": ", 1)
                    response_headers[key] = value.strip()
        body = open(body_path, "rb").read() if os.path.exists(body_path) else b""
        if status >= 400:
            raise RuntimeError(
                f"HTTP {status} {method} {url.split('?')[0]}: "
                f"{body.decode('utf-8', 'replace')[:800]}"
            )
        return status, response_headers, body


def connection_token_data(connector, connection_id=None):
    """Return one active encrypted-store token payload, refreshing when needed.

    Multiple connected accounts require explicit account selection. The legacy
    JSON fallback remains temporarily available for migration compatibility.
    """
    from datetime import datetime, timezone
    from social_bridge.connections import ConnectionStore

    store = ConnectionStore()
    matches = store.list(connector=connector)
    if connection_id is not None:
        if not isinstance(connection_id, str) or not connection_id:
            raise ValueError("connection_id must be a non-empty string")
        matches = [item for item in matches if item.id == connection_id]
        if len(matches) != 1:
            raise KeyError(f"Active {connector} connection not found: {connection_id}")
    else:
        if not matches:
            return None
        selected_account = os.environ.get(
            "SOCIAL_BRIDGE_" + connector.upper().replace("-", "_") + "_ACCOUNT_ID"
        )
        if selected_account:
            matches = [item for item in matches if item.account_id == selected_account]
        if len(matches) != 1:
            env_name = "SOCIAL_BRIDGE_" + connector.upper().replace("-", "_") + "_ACCOUNT_ID"
            raise RuntimeError(
                f"Multiple {connector} accounts are connected or the selected account is missing; "
                f"set {env_name} or pass connection_id."
            )
    connection = matches[0]
    if connection.expires_at:
        expires = datetime.fromisoformat(connection.expires_at)
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if (expires - datetime.now(timezone.utc)).total_seconds() <= 120:
            from social_bridge.auth.oauth2 import OAuth2Client, OAuth2Config
            OAuth2Client(OAuth2Config.from_environment(connector), store).refresh(connection.id)
    return json.loads(store.get_credential(connection.id))


def google_client():
    raw = load_json("google_credentials.json")
    if not raw:
        raise RuntimeError("YouTube not set up: missing secrets/google_credentials.json")
    c = raw.get("installed") or raw.get("web") or raw
    return c["client_id"], c["client_secret"]


def google_access_token(connection_id=None):
    connected = connection_token_data("youtube", connection_id=connection_id)
    if connected:
        access_token = connected.get("access_token")
        if access_token:
            return access_token
        raise RuntimeError("Stored YouTube connection has no access_token; reauthorization is required.")
    tok = load_json("google_token.json")
    if not tok:
        raise RuntimeError("YouTube not connected: run auth flow")
    if tok.get("expires_at", 0) - time.time() > 120 and tok.get("access_token"):
        return tok["access_token"]
    cid, secret = google_client()
    _, _, body = http("POST", "https://oauth2.googleapis.com/token", {
        "grant_type": "refresh_token",
        "refresh_token": tok["refresh_token"],
        "client_id": cid,
        "client_secret": secret,
    }, form=True)
    fresh = json.loads(body)
    tok["access_token"] = fresh["access_token"]
    tok["expires_at"] = time.time() + int(fresh.get("expires_in", 3600))
    save_json("google_token.json", tok)
    return tok["access_token"]


def meta_info(connection_id: str | None = None):
    if connection_id:
        from social_bridge.connections import ConnectionStore

        store = ConnectionStore()
        connection = store.get_metadata(connection_id)
        if connection.connector != "instagram":
            raise PermissionError("Selected connection is not an Instagram connection")
        try:
            credential = json.loads(store.get_credential(connection_id))
        except (TypeError, json.JSONDecodeError) as exc:
            raise RuntimeError("Stored Instagram connection credential is invalid") from exc
        if not isinstance(credential, dict):
            raise RuntimeError("Stored Instagram connection credential is invalid")
        page_token = credential.get("page_access_token") or credential.get("access_token")
        if credential.get("auth_type") == "api_key":
            page_token = credential.get("api_key")
        if not isinstance(page_token, str) or not page_token:
            raise RuntimeError("Stored Instagram connection has no Page Access Token")
        return {
            "ig_user_id": connection.account_id,
            "page_access_token": page_token,
            "page_id": credential.get("page_id"),
        }
    m = load_json("meta_token.json")
    if not m:
        raise RuntimeError("Instagram/Meta not connected: add an encrypted Instagram connection")
    return m


def meta_app():
    raw = load_json("meta_app.json")
    if not raw:
        raise RuntimeError("Missing secrets/meta_app.json {app_id, app_secret}")
    return str(raw["app_id"]), str(raw["app_secret"])
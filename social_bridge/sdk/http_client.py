"""Dependency-light HTTP client for the Social Bridge REST API."""
from __future__ import annotations

import json
import ipaddress
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_NO_REDIRECT_OPENER = build_opener(_NoRedirectHandler)


class SocialBridgeAPIError(RuntimeError):
    def __init__(self, status_code: int, payload: Any):
        self.status_code = status_code
        self.payload = payload
        message = (
            payload.get("message") or payload.get("error")
            if isinstance(payload, dict) else str(payload)
        )
        super().__init__(f"Social Bridge API HTTP {status_code}: {message}")


class RemoteSocialBridgeClient:
    """HTTP SDK client. Remote deployments should pass a scoped API key."""

    def __init__(self, base_url: str, api_key: str | None = None, timeout: float = 30.0):
        parsed = urlsplit(base_url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("base_url must be an absolute HTTP(S) URL")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("base_url must not contain credentials, query parameters, or a fragment")
        try:
            loopback = parsed.hostname == "localhost" or ipaddress.ip_address(parsed.hostname).is_loopback
        except ValueError:
            loopback = False
        if not loopback and parsed.scheme != "https":
            raise ValueError("Remote Social Bridge API connections must use HTTPS")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def _request(self, method: str, path: str, payload: dict | None = None):
        url = self.base_url + path
        headers = {"Accept": "application/json"}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        request = Request(url, data=body, headers=headers, method=method)
        try:
            with _NO_REDIRECT_OPENER.open(request, timeout=self.timeout) as response:
                raw = response.read(10 * 1024 * 1024 + 1)
                if len(raw) > 10 * 1024 * 1024:
                    raise RuntimeError("Social Bridge API response exceeded the 10 MiB limit")
                return json.loads(raw.decode("utf-8")) if raw else None
        except HTTPError as exc:
            raw = exc.read(1024 * 1024)
            try:
                detail = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                detail = {"message": raw.decode("utf-8", "replace")}
            raise SocialBridgeAPIError(exc.code, detail) from exc
        except URLError as exc:
            raise RuntimeError(f"Social Bridge API unavailable: {exc.reason}") from exc

    def connectors(self):
        return self._request("GET", "/api/v1/connectors")["connectors"]

    def search_tools(self, query: str | None = None, connector: str | None = None):
        params = {}
        if query:
            params["q"] = query
        if connector:
            params["connector"] = connector
        suffix = "?" + urlencode(params) if params else ""
        return self._request("GET", "/api/v1/tools" + suffix)["tools"]

    def tool_schema(self, name: str):
        return self._request("GET", "/api/v1/tools/" + quote(name, safe=""))

    def execute(self, name: str, arguments: dict[str, Any] | None = None):
        return self._request(
            "POST", "/api/v1/tools/" + quote(name, safe="") + "/execute",
            {"arguments": arguments or {}},
        )["result"]

    def enqueue(self, name: str, arguments: dict[str, Any], idempotency_key: str | None = None):
        payload = {"tool_name": name, "arguments": arguments}
        if idempotency_key:
            payload["idempotency_key"] = idempotency_key
        return self._request("POST", "/api/v1/jobs", payload)

    def list_jobs(self, status: str | None = None, limit: int = 100):
        params = {"limit": limit}
        if status:
            params["status"] = status
        return self._request("GET", "/api/v1/jobs?" + urlencode(params))["jobs"]

    def get_job(self, job_id: str):
        return self._request("GET", "/api/v1/jobs/" + quote(job_id, safe=""))

    def retry_job(
        self, job_id: str, *, confirm_external_state_checked: bool,
        approval_id: str | None = None,
    ):
        payload = {"confirm_external_state_checked": confirm_external_state_checked}
        if approval_id is not None:
            payload["approval_id"] = approval_id
        return self._request(
            "POST", "/api/v1/jobs/" + quote(job_id, safe="") + "/retry", payload,
        )

    def create_approval(
        self, tool_name: str, arguments: dict, *,
        ttl_seconds: int = 300, confirm: bool = False,
    ):
        if confirm is not True:
            raise ValueError("Explicit confirmation is required to create a tool approval")
        return self._request("POST", "/api/v1/approvals", {
            "tool_name": tool_name, "arguments": arguments,
            "ttl_seconds": ttl_seconds, "confirm": True,
        })

    def list_audit(
        self, *, connector: str | None = None, tool_name: str | None = None,
        status: str | None = None, limit: int = 100,
    ):
        params = {"limit": limit}
        if connector:
            params["connector"] = connector
        if tool_name:
            params["tool_name"] = tool_name
        if status:
            params["status"] = status
        return self._request("GET", "/api/v1/audit?" + urlencode(params))["events"]

    def add_api_key_connection(
        self, connector: str, account_id: str, api_key: str, *,
        account_label: str | None = None, scopes: list[str] | None = None,
    ):
        payload = {
            "connector": connector, "account_id": account_id,
            "api_key": api_key, "scopes": scopes or [],
        }
        if account_label:
            payload["account_label"] = account_label
        return self._request("POST", "/api/v1/connections", payload)

    def list_connections(self, connector: str | None = None):
        suffix = "?" + urlencode({"connector": connector}) if connector else ""
        return self._request("GET", "/api/v1/connections" + suffix)["connections"]

    def begin_auth(self, connector: str):
        return self._request("POST", "/api/v1/auth/begin", {"connector": connector})

    def complete_auth(
        self, connector: str, state: str, code: str, account_id: str | None = None,
        account_label: str | None = None,
    ):
        payload = {
            "connector": connector, "state": state,
            "code": code,
        }
        if account_id is not None:
            payload["account_id"] = account_id
        if account_label:
            payload["account_label"] = account_label
        return self._request("POST", "/api/v1/auth/complete", payload)

    def refresh_connection(self, connector: str, connection_id: str):
        return self._request("POST", "/api/v1/auth/refresh", {
            "connector": connector, "connection_id": connection_id,
        })

    def revoke_connection(self, connection_id: str, *, approval_id: str):
        if not isinstance(approval_id, str) or not approval_id:
            raise ValueError("A one-time operator approval_id is required")
        return self._request(
            "POST", "/api/v1/connections/" + quote(connection_id, safe="") + "/revoke",
            {"approval_id": approval_id},
        )

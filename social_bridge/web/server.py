"""Local REST API over the shared Social Bridge integration services.

The service binds to loopback by default. Remote binding requires explicit opt-in,
scoped API keys, and a declared TLS-terminating reverse proxy.
"""
from __future__ import annotations

import ipaddress
import json
import os
import logging
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from social_bridge.connections import ConnectionStore
from social_bridge.integrations import get_default_registry
from social_bridge.jobs import JobQueue
from social_bridge.auth import OAuth2Client, OAuth2Config
from social_bridge.security.api_keys import APIKeyStore
from social_bridge.audit import ExecutionAuditStore
from social_bridge.approvals import ApprovalStore

MAX_REQUEST_BYTES = 1024 * 1024
log = logging.getLogger(__name__)


def _json(status: int, payload: dict):
    return status, "application/json; charset=utf-8", payload


def route_request(
    method: str, target: str, body: bytes = b"", *, actor_id: str = "local-rest",
):
    parsed = urlsplit(target)
    path = parsed.path
    query = parse_qs(parsed.query)
    registry = get_default_registry()

    if method == "GET" and path in ("/api/health", "/api/v1/health"):
        return _json(200, {"ok": True, "service": "social-bridge"})
    if method == "GET" and path == "/api/status":
        return _json(200, {
            "service": "social-bridge",
            "state": "backend_api",
            "provider_live_verification": "pending",
        })
    if method == "GET" and path == "/api/v1/connectors":
        return _json(200, {"connectors": [{
            "key": item.key,
            "display_name": item.display_name,
            "description": item.description,
            "categories": list(item.categories),
            "auth_methods": list(item.auth_methods),
            "tools": len(item.tools),
        } for item in registry.connectors()]})
    if method == "GET" and path == "/api/v1/tools":
        matches = registry.tools(
            query=(query.get("q") or [None])[0],
            connector=(query.get("connector") or [None])[0],
        )
        return _json(200, {"tools": [{
            **tool.public_schema(),
            "connector": manifest.key,
        } for manifest, tool in matches]})
    if method == "POST" and path == "/api/v1/approvals":
        try:
            request = json.loads(body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _json(400, {"error": "invalid_json"})
        if (
            not isinstance(request, dict)
            or request.get("confirm") is not True
            or not isinstance(request.get("tool_name"), str)
            or not isinstance(request.get("arguments"), dict)
        ):
            return _json(400, {
                "error": "explicit_confirmation_required",
                "message": "Confirm approval of this exact tool call and provide an arguments object.",
            })
        try:
            ttl = request.get("ttl_seconds", 300)
            if request["tool_name"] == "revoke_connection":
                if set(request["arguments"]) != {"connection_id"}:
                    return _json(400, {"error": "invalid_approval_request", "message": "revoke_connection approval requires exactly one connection_id"})
                ConnectionStore().get_metadata(request["arguments"]["connection_id"])
                approval_id = ApprovalStore().create(
                    "social_bridge", "revoke_connection", request["arguments"],
                    ttl_seconds=ttl,
                )
            else:
                manifest, tool = registry.tool(request["tool_name"])
                if not tool.requires_approval:
                    return _json(400, {"error": "approval_not_required"})
                registry.authorize(
                    request["tool_name"],
                    {**request["arguments"], "approval_id": "pending-validation"},
                )
                approval_id = ApprovalStore().create(
                    manifest.key, request["tool_name"], request["arguments"],
                    ttl_seconds=ttl,
                )
        except PermissionError as exc:
            return _json(403, {"error": "approval_forbidden", "message": str(exc)})
        except (KeyError, ValueError, TypeError) as exc:
            return _json(400, {"error": "invalid_approval_request", "message": str(exc)})
        return _json(201, {
            "tool_name": request["tool_name"], "approval_id": approval_id,
            "expires_in_seconds": ttl,
        })
    if method == "GET" and path == "/api/v1/audit":
        try:
            limit = int((query.get("limit") or ["100"])[0])
            events = ExecutionAuditStore().list(
                connector=(query.get("connector") or [None])[0],
                tool_name=(query.get("tool_name") or [None])[0],
                status=(query.get("status") or [None])[0],
                limit=limit,
            )
        except ValueError as exc:
            return _json(400, {"error": "invalid_query", "message": str(exc)})
        return _json(200, {"events": events})
    if method == "GET" and path == "/api/v1/jobs":
        try:
            limit = int((query.get("limit") or ["100"])[0])
            jobs = JobQueue().list(
                status=(query.get("status") or [None])[0], limit=limit,
            )
        except ValueError as exc:
            return _json(400, {"error": "invalid_query", "message": str(exc)})
        return _json(200, {"jobs": [{
            "id": job.id, "tool_name": job.tool_name, "status": job.status,
            "run_at": job.run_at, "attempts": job.attempts,
            "has_error": bool(job.error), "created_at": job.created_at,
        } for job in jobs]})
    if method == "POST" and path == "/api/v1/jobs":
        try:
            request = json.loads(body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _json(400, {"error": "invalid_json"})
        if not isinstance(request, dict) or not isinstance(request.get("arguments", {}), dict):
            return _json(400, {"error": "invalid_request"})
        try:
            registry.authorize(request["tool_name"], request.get("arguments", {}))
            run_at = datetime.fromisoformat(request["run_at"].replace("Z", "+00:00")) if request.get("run_at") else None
            job = JobQueue().enqueue(
                request["tool_name"], request.get("arguments", {}),
                run_at=run_at, idempotency_key=request.get("idempotency_key"),
            )
        except PermissionError as exc:
            return _json(403, {"error": "connection_scope_forbidden", "message": str(exc)})
        except (KeyError, ValueError, TypeError) as exc:
            return _json(400, {"error": "invalid_job", "message": str(exc)})
        except RuntimeError:
            return _json(503, {"error": "encryption_not_configured", "message": "Configure SOCIAL_BRIDGE_MASTER_KEY before queueing jobs."})
        return _json(202, {
            "id": job.id, "tool_name": job.tool_name, "status": job.status,
            "run_at": job.run_at,
        })
    if method == "GET" and path.startswith("/api/v1/jobs/"):
        job_id = unquote(path.removeprefix("/api/v1/jobs/"))
        try:
            job = JobQueue().get(job_id, include_payload=False)
        except KeyError:
            return _json(404, {"error": "job_not_found"})
        return _json(200, {
            "id": job.id, "tool_name": job.tool_name,
            "status": job.status, "run_at": job.run_at, "attempts": job.attempts,
            "has_error": bool(job.error),
            "created_at": job.created_at, "updated_at": job.updated_at,
        })
    if method == "POST" and path.startswith("/api/v1/jobs/") and path.endswith("/retry"):
        job_id = unquote(path[len("/api/v1/jobs/"):-len("/retry")].strip("/"))
        try:
            request = json.loads(body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _json(400, {"error": "invalid_json"})
        if not isinstance(request, dict) or request.get("confirm_external_state_checked") is not True:
            return _json(400, {
                "error": "confirmation_required",
                "message": "Confirm that you checked the provider for an existing side effect before retrying.",
            })
        try:
            job = JobQueue().retry(
                job_id, confirm_external_state_checked=True,
                approval_id=request.get("approval_id"),
            )
        except KeyError:
            return _json(404, {"error": "job_not_found"})
        except (RuntimeError, ValueError) as exc:
            return _json(409, {"error": "job_not_retryable", "message": str(exc)})
        return _json(202, {"id": job.id, "status": job.status})

    if method == "POST" and path == "/api/v1/auth/begin":
        try:
            request = json.loads(body.decode("utf-8") or "{}")
            if not isinstance(request, dict):
                return _json(400, {"error": "invalid_request"})
            connector = request["connector"]
            result = OAuth2Client(OAuth2Config.from_environment(connector)).begin()
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _json(400, {"error": "invalid_json"})
        except (KeyError, ValueError) as exc:
            return _json(400, {"error": "invalid_request", "message": str(exc)})
        except RuntimeError as exc:
            return _json(503, {"error": "auth_not_configured", "message": str(exc)})
        return _json(200, result)
    if method == "POST" and path == "/api/v1/auth/complete":
        try:
            request = json.loads(body.decode("utf-8") or "{}")
            if not isinstance(request, dict):
                return _json(400, {"error": "invalid_request"})
            client = OAuth2Client(OAuth2Config.from_environment(request["connector"]))
            connection = client.complete(
                request["state"], request["code"], request.get("account_id"),
                account_label=request.get("account_label"),
            )
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _json(400, {"error": "invalid_json"})
        except (KeyError, ValueError, PermissionError) as exc:
            return _json(400, {"error": "auth_failed", "message": str(exc)})
        except RuntimeError as exc:
            return _json(502, {"error": "token_exchange_failed", "message": str(exc)})
        return _json(201, {
            "id": connection.id, "connector": connection.connector,
            "account_id": connection.account_id, "status": connection.status,
            "scopes": list(connection.scopes), "expires_at": connection.expires_at,
        })
    if method == "POST" and path == "/api/v1/auth/refresh":
        try:
            request = json.loads(body.decode("utf-8") or "{}")
            if not isinstance(request, dict):
                return _json(400, {"error": "invalid_request"})
            connection = OAuth2Client(
                OAuth2Config.from_environment(request["connector"])
            ).refresh(request["connection_id"])
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _json(400, {"error": "invalid_json"})
        except (KeyError, ValueError, PermissionError) as exc:
            return _json(400, {"error": "refresh_failed", "message": str(exc)})
        except RuntimeError as exc:
            return _json(502, {"error": "refresh_failed", "message": str(exc)})
        return _json(200, {
            "id": connection.id, "connector": connection.connector,
            "account_id": connection.account_id, "status": connection.status,
            "expires_at": connection.expires_at,
        })
    if method == "POST" and path.startswith("/api/v1/connections/") and path.endswith("/revoke"):
        connection_id = unquote(path[len("/api/v1/connections/"):-len("/revoke")].strip("/"))
        try:
            request = json.loads(body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _json(400, {"error": "invalid_json"})
        if not isinstance(request, dict) or not isinstance(request.get("approval_id"), str):
            return _json(400, {"error": "approval_required", "message": "A one-time operator approval_id is required."})
        try:
            ApprovalStore().consume(
                request["approval_id"], "social_bridge", "revoke_connection",
                {"connection_id": connection_id},
            )
            ConnectionStore().revoke(connection_id)
        except PermissionError as exc:
            return _json(403, {"error": "approval_forbidden", "message": str(exc)})
        except KeyError:
            return _json(404, {"error": "connection_not_found"})
        except RuntimeError as exc:
            return _json(503, {"error": "encryption_not_configured", "message": str(exc)})
        return _json(200, {"id": connection_id, "status": "locally_revoked"})

    if method == "POST" and path == "/api/v1/connections":
        try:
            request = json.loads(body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _json(400, {"error": "invalid_json"})
        if not isinstance(request, dict):
            return _json(400, {"error": "invalid_request"})
        connector = request.get("connector")
        account_id = request.get("account_id")
        credential = request.get("api_key")
        scopes = request.get("scopes", [])
        if (
            not isinstance(connector, str) or not connector
            or not isinstance(account_id, str) or not account_id
            or not isinstance(credential, str) or not credential
            or not isinstance(scopes, list)
            or any(not isinstance(scope, str) for scope in scopes)
            or (request.get("account_label") is not None and not isinstance(request.get("account_label"), str))
        ):
            return _json(400, {"error": "invalid_request"})
        try:
            connection = ConnectionStore().save_api_key(
                connector, account_id, credential,
                account_label=request.get("account_label"), scopes=scopes,
            )
        except RuntimeError as exc:
            return _json(503, {"error": "encryption_not_configured", "message": str(exc)})
        except ValueError as exc:
            return _json(400, {"error": "invalid_connection", "message": str(exc)})
        return _json(201, {
            "id": connection.id, "connector": connection.connector,
            "account_id": connection.account_id, "account_label": connection.account_label,
            "status": connection.status, "scopes": list(connection.scopes),
        })
    if method == "GET" and path == "/api/v1/connections":
        items = ConnectionStore().list(
            connector=(query.get("connector") or [None])[0],
            include_revoked=(query.get("include_revoked") or ["false"])[0].lower() == "true",
        )
        return _json(200, {"connections": [{
            "id": item.id, "connector": item.connector,
            "account_id": item.account_id, "account_label": item.account_label,
            "status": item.status, "scopes": list(item.scopes),
            "expires_at": item.expires_at, "created_at": item.created_at,
            "updated_at": item.updated_at,
        } for item in items]})
    if method == "GET" and path.startswith("/api/v1/tools/"):
        name = unquote(path.removeprefix("/api/v1/tools/"))
        if not name or "/" in name:
            return _json(404, {"error": "not_found"})
        try:
            manifest, tool = registry.tool(name)
        except KeyError:
            return _json(404, {"error": "unknown_tool", "message": name})
        return _json(200, {"connector": manifest.key, **tool.public_schema()})
    if method == "POST" and path.startswith("/api/v1/tools/") and path.endswith("/execute"):
        name = unquote(path[len("/api/v1/tools/"):-len("/execute")].strip("/"))
        try:
            request = json.loads(body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _json(400, {"error": "invalid_json"})
        if not isinstance(request, dict) or not isinstance(request.get("arguments", {}), dict):
            return _json(400, {"error": "invalid_request", "message": "Expected an object with an arguments object"})
        try:
            result = registry.execute(
                name, request.get("arguments", {}), actor_id=actor_id,
            )
        except KeyError:
            return _json(404, {"error": "unknown_tool", "message": name})
        except PermissionError as exc:
            return _json(403, {"error": "connection_scope_forbidden", "message": str(exc)})
        except (ValueError, TypeError) as exc:
            return _json(400, {"error": "invalid_arguments", "message": str(exc)})
        except Exception as exc:
            log.error("REST tool execution failed: %s (%s)", name, type(exc).__name__)
            return _json(502, {
                "error": "execution_failed",
                "message": "Provider execution failed; inspect local Social Bridge logs.",
                "error_type": type(exc).__name__,
            })
        return _json(200, {"tool": name, "result": result})

    if path.startswith("/api/"):
        return _json(404, {"error": "not_found"})
    return 404, "text/plain; charset=utf-8", "Not Found"


def authorize_remote_request(
    authorization: str, method: str, path: str,
    key_store: APIKeyStore | None = None,
) -> tuple[int, dict | None]:
    """Authenticate a bearer key and enforce endpoint scopes."""
    scheme, _, token = authorization.partition(" ")
    identity = (
        (key_store or APIKeyStore()).verify(token)
        if scheme.lower() == "bearer" and token else None
    )
    if identity is None:
        return 401, None
    if path.startswith("/api/v1/approvals"):
        required_scope = "admin"
    elif path.startswith("/api/v1/auth/") or path.startswith("/api/v1/connections"):
        required_scope = "connections"
    elif method == "POST" and path.startswith("/api/v1/tools/") and path.endswith("/execute"):
        required_scope = "execute"
    elif path.startswith("/api/v1/jobs"):
        required_scope = "jobs"
    else:
        required_scope = "read"
    scopes = set(identity["scopes"])
    if "admin" not in scopes and required_scope not in scopes:
        return 403, identity
    return 200, identity


class Handler(BaseHTTPRequestHandler):
    server_version = "SocialBridge/2"

    def _respond(self, method: str):
        origin = self.headers.get("Origin")
        if origin:
            from urllib.parse import urlsplit as split
            origin_host = split(origin).hostname
            if origin_host not in ("localhost", "127.0.0.1", "::1"):
                self._write(403, "application/json; charset=utf-8", {"error": "origin_forbidden"})
                return
        try:
            remote = not ipaddress.ip_address(self.client_address[0]).is_loopback
        except ValueError:
            remote = True
        if remote or getattr(self.server, "require_api_key", False):
            authorization = self.headers.get("Authorization", "")
            path = urlsplit(self.path).path
            auth_status, _identity = authorize_remote_request(authorization, method, path)
            if auth_status == 401:
                self._write(
                    401, "application/json; charset=utf-8",
                    {"error": "unauthorized"},
                    {"WWW-Authenticate": "Bearer"},
                )
                return
            if auth_status == 403:
                self._write(403, "application/json; charset=utf-8", {"error": "insufficient_scope"})
                return
        try:
            length = int(self.headers.get("Content-Length", "0") or "0")
        except ValueError:
            self._write(400, "application/json; charset=utf-8", {"error": "invalid_content_length"})
            return
        if length < 0 or length > MAX_REQUEST_BYTES:
            self._write(413, "application/json; charset=utf-8", {"error": "request_too_large"})
            return
        body = self.rfile.read(length) if length else b""
        actor_id = f"api-key:{_identity['key_id']}" if remote or getattr(self.server, "require_api_key", False) else "local-rest"
        status, content_type, payload = route_request(
            method, self.path, body, actor_id=actor_id,
        )
        self._write(status, content_type, payload)

    def _write(self, status: int, content_type: str, payload, extra_headers: dict | None = None):
        body = (
            json.dumps(payload, default=str).encode("utf-8")
            if isinstance(payload, (dict, list))
            else str(payload).encode("utf-8")
        )
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._respond("GET")

    def do_POST(self):
        self._respond("POST")

    def log_message(self, fmt, *args):
        log.info("%s - %s", self.address_string(), fmt % args)


def validate_bind_host(host: str) -> bool:
    """Validate remote deployment prerequisites; return whether API keys are mandatory."""
    try:
        loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = host == "localhost"
    remote_opt_in = os.environ.get("SOCIAL_BRIDGE_ALLOW_REMOTE", "").lower() == "true"
    if loopback and not remote_opt_in:
        return False
    if not remote_opt_in:
        raise ValueError("Remote REST binding requires SOCIAL_BRIDGE_ALLOW_REMOTE=true.")
    if os.environ.get("SOCIAL_BRIDGE_TLS_TERMINATED", "").lower() != "true":
        raise ValueError("Remote REST binding requires TLS termination by a trusted reverse proxy.")
    if not APIKeyStore().list():
        raise ValueError("Remote REST binding requires at least one active API key.")
    # A reverse proxy usually connects over loopback, so client_address alone
    # cannot distinguish local callers from remote users. Enforce bearer auth
    # whenever the operator explicitly enables remote access, even on loopback.
    return True


def main(host: str = "127.0.0.1", port: int = 8787):
    """Run the local API. Non-loopback binding is intentionally prohibited."""
    require_api_key = validate_bind_host(host)
    server = ThreadingHTTPServer((host, port), Handler)
    server.require_api_key = require_api_key
    log.info("Social Bridge API listening on http://%s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()

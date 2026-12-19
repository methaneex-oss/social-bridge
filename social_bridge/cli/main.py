"""Social Bridge general integration CLI."""
from __future__ import annotations

import argparse
import json
import os
import signal
import threading
import sys
from datetime import datetime

from social_bridge.integrations import get_default_registry
from social_bridge.connections import ConnectionStore
from social_bridge.security.secrets import SecretCipher
from social_bridge.security.rotation import rotate_master_key
from social_bridge.security.api_keys import APIKeyStore
from social_bridge.jobs import JobQueue
from social_bridge.auth import OAuth2Client, OAuth2Config
from social_bridge.audit import ExecutionAuditStore
from social_bridge.approvals import ApprovalStore


def _connectors_list(args) -> int:
    registry = get_default_registry()
    for connector in registry.connectors(query=args.query):
        print(f"{connector.key}\t{connector.display_name}\t{len(connector.tools)} tools")
        print(f"  {connector.description}")
        print(f"  Auth: {', '.join(connector.auth_methods) or 'not declared'}")
    print("\nCatalog entries describe adapters in source; they do not prove that a provider account is connected or live API permissions are available.")
    return 0


def _tools_search(args) -> int:
    registry = get_default_registry()
    matches = registry.tools(query=args.query, connector=args.connector)
    for manifest, tool in matches:
        print(f"{tool.name}\t[{manifest.key}] {tool.description}")
    if not matches:
        print("No matching tools.")
    return 0


def _tools_schema(args) -> int:
    registry = get_default_registry()
    _, tool = registry.tool(args.name)
    print(json.dumps(tool.public_schema(), indent=2))
    return 0


def _tools_call(args) -> int:
    try:
        payload = json.loads(args.arguments_json)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON arguments: {exc}")
    if not isinstance(payload, dict):
        raise SystemExit("Tool arguments must be a JSON object.")
    registry = get_default_registry()
    result = registry.execute(args.name, payload, actor_id="cli")
    print(json.dumps(result, indent=2, default=str))
    return 0



def _auth_begin(args) -> int:
    client = OAuth2Client(OAuth2Config.from_environment(args.connector))
    result = client.begin()
    print(json.dumps(result, indent=2))
    print("Open authorization_url, approve the requested scopes, then use the returned state and callback code with: social-bridge auth complete", file=sys.stderr)
    return 0


def _auth_complete(args) -> int:
    client = OAuth2Client(OAuth2Config.from_environment(args.connector))
    connection = client.complete(
        args.state, args.code, args.account_id,
        account_label=args.account_label,
    )
    print(json.dumps({
        "id": connection.id, "connector": connection.connector,
        "account_id": connection.account_id, "status": connection.status,
        "scopes": list(connection.scopes), "expires_at": connection.expires_at,
    }, indent=2))
    return 0


def _auth_refresh(args) -> int:
    client = OAuth2Client(OAuth2Config.from_environment(args.connector))
    connection = client.refresh(args.connection_id)
    print(f"Refreshed connection {connection.id} for {connection.connector}.")
    return 0


def _connections_list(args) -> int:
    store = ConnectionStore()
    connections = store.list(connector=args.connector, include_revoked=args.include_revoked)
    if not connections:
        print("No stored connections.")
        return 0
    for item in connections:
        label = f" ({item.account_label})" if item.account_label else ""
        print(f"{item.id}\t{item.connector}\t{item.account_id}{label}\t{item.status}")
        print(f"  Scopes: {', '.join(item.scopes) or 'not recorded'}")
        if item.expires_at:
            print(f"  Expires: {item.expires_at}")
    return 0


def _connections_add_api_key(args) -> int:
    credential = os.environ.get(args.credential_env)
    if not credential:
        raise ValueError(f"Credential environment variable {args.credential_env} is missing or empty")
    scopes = [scope.strip() for scope in args.scopes.split(",") if scope.strip()]
    connection = ConnectionStore().save_api_key(
        args.connector, args.account_id, credential,
        account_label=args.account_label, scopes=scopes,
    )
    print(json.dumps({
        "id": connection.id, "connector": connection.connector,
        "account_id": connection.account_id, "account_label": connection.account_label,
        "status": connection.status, "scopes": list(connection.scopes),
    }, indent=2))
    return 0


def _connections_revoke(args) -> int:
    ConnectionStore().revoke(args.connection_id)
    print(f"Revoked connection {args.connection_id}.")
    return 0


def _create_api_key(args) -> int:
    scopes = [scope.strip() for scope in args.scopes.split(",") if scope.strip()]
    token, metadata = APIKeyStore().create(
        args.label, scopes, expires_at=args.expires_at,
    )
    print(json.dumps({"api_key": token, **metadata}, indent=2))
    print("Copy this key now. It cannot be retrieved later.", file=sys.stderr)
    return 0


def _list_api_keys(args) -> int:
    print(json.dumps(APIKeyStore().list(include_revoked=args.include_revoked), indent=2))
    return 0


def _revoke_api_key(args) -> int:
    APIKeyStore().revoke(args.key_id)
    print(f"Revoked API key {args.key_id}.")
    return 0


def _generate_master_key(_args) -> int:
    print(SecretCipher.generate_key())
    print("Store this key in a trusted secret manager or environment variable named SOCIAL_BRIDGE_MASTER_KEY.", file=sys.stderr)
    print("Anyone with this key can decrypt stored connection credentials.", file=sys.stderr)
    return 0

def _rotate_master_key(args) -> int:
    new_key = os.environ.get(args.new_key_env)
    if not new_key:
        raise ValueError(f"New master key environment variable {args.new_key_env} is missing or empty")
    counts = rotate_master_key(new_key)
    print(json.dumps({"rotated_records": counts}, indent=2))
    print(
        "Rotation committed. Restart every Social Bridge process with the new "
        "SOCIAL_BRIDGE_MASTER_KEY. Retain the old key only as long as needed to "
        "decrypt backups created before rotation.",
        file=sys.stderr,
    )
    return 0

def _jobs_enqueue(args) -> int:
    try:
        arguments = json.loads(args.arguments_json)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON arguments: {exc}")
    if not isinstance(arguments, dict):
        raise SystemExit("Job arguments must be a JSON object.")
    run_at = datetime.fromisoformat(args.run_at.replace("Z", "+00:00")) if args.run_at else None
    registry = get_default_registry()
    registry.authorize(args.tool_name, arguments)
    job = JobQueue().enqueue(
        args.tool_name, arguments, run_at=run_at,
        idempotency_key=args.idempotency_key,
    )
    print(json.dumps({
        "id": job.id, "tool_name": job.tool_name, "status": job.status,
        "run_at": job.run_at,
    }, indent=2))
    return 0


def _jobs_list(args) -> int:
    jobs = JobQueue().list(status=args.status, limit=args.limit)
    for job in jobs:
        print(f"{job.id}\t{job.status}\t{job.tool_name}\tattempts={job.attempts}")
        if job.error:
            print(f"  {job.error}")
    if not jobs:
        print("No jobs.")
    return 0


def _redact_sensitive(value):
    if isinstance(value, dict):
        redacted = {}
        for key, item in value.items():
            normalized = str(key).lower()
            compact = normalized.replace("_", "").replace("-", "")
            if any(part in compact for part in (
                "approvalid", "apikey", "accesstoken", "refreshtoken",
                "clientsecret", "password", "credential", "secret",
            )):
                redacted[key] = "[REDACTED]"
            else:
                redacted[key] = _redact_sensitive(item)
        return redacted
    if isinstance(value, list):
        return [_redact_sensitive(item) for item in value]
    return value


def _jobs_get(args) -> int:
    job = JobQueue().get(args.job_id)
    payload = dict(job.__dict__)
    payload["arguments"] = _redact_sensitive(payload.get("arguments"))
    payload["result"] = _redact_sensitive(payload.get("result"))
    print(json.dumps(payload, indent=2, default=str))
    return 0


def _jobs_retry(args) -> int:
    job = JobQueue().retry(args.job_id, confirm_external_state_checked=args.confirm_external_state_checked, approval_id=args.approval_id)
    print(f"Requeued {job.id}. Inspecting before retry is mandatory for interrupted side-effecting jobs.")
    return 0


def _approval_create(args) -> int:
    arguments = json.loads(args.arguments_json)
    if not isinstance(arguments, dict):
        raise ValueError("arguments-json must contain an object")
    if args.tool_name == "revoke_connection":
        if set(arguments) != {"connection_id"}:
            raise ValueError("revoke_connection approval requires exactly one connection_id")
        ConnectionStore().get_metadata(arguments["connection_id"])
        approval_id = ApprovalStore().create(
            "social_bridge", "revoke_connection", arguments,
            ttl_seconds=args.ttl_seconds,
        )
    else:
        registry = get_default_registry()
        manifest, tool = registry.tool(args.tool_name)
        if not tool.requires_approval:
            raise ValueError(f"{args.tool_name} does not require an approval token")
        registry.authorize(args.tool_name, {**arguments, "approval_id": "pending-validation"})
        approval_id = ApprovalStore().create(
            manifest.key, args.tool_name, arguments, ttl_seconds=args.ttl_seconds,
        )
    print(json.dumps({
        "tool_name": args.tool_name,
        "approval_id": approval_id,
        "expires_in_seconds": args.ttl_seconds,
        "note": "One-time approval. Use it only with the exact approved arguments.",
    }, indent=2))
    return 0


def _audit_list(args) -> int:
    events = ExecutionAuditStore().list(
        connector=args.connector, tool_name=args.tool_name,
        status=args.status, limit=args.limit,
    )
    print(json.dumps(events, indent=2))
    return 0


def _worker_run(args) -> int:
    from social_bridge.jobs.worker import Worker
    worker = Worker()
    if args.once:
        print("Processed one job." if worker.run_once() else "No due jobs.")
        return 0

    stop_event = threading.Event()
    previous_handlers = {}

    def request_stop(_signum, _frame):
        stop_event.set()

    try:
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous_handlers[signum] = signal.getsignal(signum)
            signal.signal(signum, request_stop)
        worker.run_forever(
            poll_interval=args.poll_interval, stop_event=stop_event,
        )
    finally:
        for signum, handler in previous_handlers.items():
            signal.signal(signum, handler)
    return 0


def _run_mcp(_args) -> int:
    from social_bridge.mcp.server import main as mcp_main
    mcp_main()
    return 0


def _run_web(args) -> int:
    from social_bridge.web.server import main as web_main
    web_main(host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="social-bridge",
        description="Open integration and tool-execution platform.",
    )
    parser.add_argument("--version", action="version", version="social-bridge 2.0.0")
    commands = parser.add_subparsers(dest="command", required=True)

    connectors = commands.add_parser("connectors", help="Inspect available connector adapters")
    connector_commands = connectors.add_subparsers(dest="subcommand", required=True)
    listing = connector_commands.add_parser("list", help="List connector adapters")
    listing.add_argument("--query")
    listing.set_defaults(handler=_connectors_list)

    tools = commands.add_parser("tools", help="Discover and execute integration tools")
    tool_commands = tools.add_subparsers(dest="subcommand", required=True)
    search = tool_commands.add_parser("search", help="Search registered tools")
    search.add_argument("query", nargs="?")
    search.add_argument("--connector")
    search.set_defaults(handler=_tools_search)
    schema = tool_commands.add_parser("schema", help="Print a tool's input schema")
    schema.add_argument("name")
    schema.set_defaults(handler=_tools_schema)
    call = tool_commands.add_parser("call", help="Execute a tool with JSON arguments")
    call.add_argument("name")
    call.add_argument("--arguments-json", default="{}")
    call.set_defaults(handler=_tools_call)

    auth = commands.add_parser("auth", help="Manage generic OAuth 2.0 connections")
    auth_commands = auth.add_subparsers(dest="subcommand", required=True)
    auth_begin = auth_commands.add_parser("begin", help="Start OAuth authorization with PKCE")
    auth_begin.add_argument("connector")
    auth_begin.set_defaults(handler=_auth_begin)
    auth_complete = auth_commands.add_parser("complete", help="Exchange OAuth callback code and store encrypted tokens")
    auth_complete.add_argument("connector")
    auth_complete.add_argument("--state", required=True)
    auth_complete.add_argument("--code", required=True)
    auth_complete.add_argument("--account-id", help="Optional provider account ID when automatic identity discovery is not configured")
    auth_complete.add_argument("--account-label")
    auth_complete.set_defaults(handler=_auth_complete)
    auth_refresh = auth_commands.add_parser("refresh", help="Refresh an OAuth connection")
    auth_refresh.add_argument("connector")
    auth_refresh.add_argument("connection_id")
    auth_refresh.set_defaults(handler=_auth_refresh)

    connections = commands.add_parser("connections", help="Inspect and revoke saved connections")
    connection_commands = connections.add_subparsers(dest="subcommand", required=True)
    connection_list = connection_commands.add_parser("list", help="List connection metadata without exposing credentials")
    connection_list.add_argument("--connector")
    connection_list.add_argument("--include-revoked", action="store_true")
    connection_list.set_defaults(handler=_connections_list)
    connection_add = connection_commands.add_parser(
        "add-api-key", help="Store an API-key connection from an environment variable",
    )
    connection_add.add_argument("connector")
    connection_add.add_argument("--account-id", required=True)
    connection_add.add_argument("--credential-env", required=True, help="Environment variable containing the API key; secret is never read from argv")
    connection_add.add_argument("--account-label")
    connection_add.add_argument("--scopes", default="")
    connection_add.set_defaults(handler=_connections_add_api_key)
    connection_revoke = connection_commands.add_parser("revoke", help="Revoke a saved connection")
    connection_revoke.add_argument("connection_id")
    connection_revoke.set_defaults(handler=_connections_revoke)

    security = commands.add_parser("security", help="Security and credential configuration")
    security_commands = security.add_subparsers(dest="subcommand", required=True)
    key = security_commands.add_parser("generate-key", help="Generate a Fernet master key")
    key.set_defaults(handler=_generate_master_key)

    rotate_key = security_commands.add_parser(
        "rotate-master-key", help="Atomically re-encrypt stored data with a new Fernet key",
    )
    rotate_key.add_argument(
        "--new-key-env", default="SOCIAL_BRIDGE_NEW_MASTER_KEY",
        help="Environment variable containing the new Fernet key; the key is never accepted on argv",
    )
    rotate_key.set_defaults(handler=_rotate_master_key)

    create_key = security_commands.add_parser("create-api-key", help="Create a remote REST API key")
    create_key.add_argument("--label", required=True)
    create_key.add_argument("--scopes", default="read,execute")
    create_key.add_argument("--expires-at", help="Optional timezone-aware ISO-8601 expiry")
    create_key.set_defaults(handler=_create_api_key)
    list_keys = security_commands.add_parser("list-api-keys", help="List API key metadata")
    list_keys.add_argument("--include-revoked", action="store_true")
    list_keys.set_defaults(handler=_list_api_keys)
    revoke_key = security_commands.add_parser("revoke-api-key", help="Revoke an API key")
    revoke_key.add_argument("key_id")
    revoke_key.set_defaults(handler=_revoke_api_key)

    jobs = commands.add_parser("jobs", help="Queue and inspect background tool executions")
    job_commands = jobs.add_subparsers(dest="subcommand", required=True)
    enqueue = job_commands.add_parser("enqueue", help="Queue a registered tool")
    enqueue.add_argument("tool_name")
    enqueue.add_argument("--arguments-json", default="{}")
    enqueue.add_argument("--run-at", help="Timezone-aware ISO-8601 timestamp")
    enqueue.add_argument("--idempotency-key")
    enqueue.set_defaults(handler=_jobs_enqueue)
    job_list = job_commands.add_parser("list", help="List background jobs")
    job_list.add_argument("--status", choices=["queued", "running", "succeeded", "failed", "interrupted"])
    job_list.add_argument("--limit", type=int, default=100)
    job_list.set_defaults(handler=_jobs_list)
    job_get = job_commands.add_parser("get", help="Inspect one background job")
    job_get.add_argument("job_id")
    job_get.set_defaults(handler=_jobs_get)
    job_retry = job_commands.add_parser("retry", help="Manually retry a failed/interrupted job")
    job_retry.add_argument("job_id")
    job_retry.add_argument(
        "--confirm-external-state-checked", action="store_true", required=True,
        help="Confirm you checked the provider to prevent duplicate side effects.",
    )
    job_retry.add_argument("--approval-id", help="Fresh one-time approval token for a write job")
    job_retry.set_defaults(handler=_jobs_retry)

    approvals = commands.add_parser("approvals", help="Create one-time approvals for side-effecting tools")
    approval_commands = approvals.add_subparsers(dest="subcommand", required=True)
    approval_create = approval_commands.add_parser("create", help="Approve an exact tool call")
    approval_create.add_argument("tool_name")
    approval_create.add_argument("--arguments-json", required=True)
    approval_create.add_argument("--ttl-seconds", type=int, default=300)
    approval_create.add_argument("--confirm", action="store_true", required=True, help="Confirm that you authorize this exact operation")
    approval_create.set_defaults(handler=_approval_create)

    audit = commands.add_parser("audit", help="Inspect redacted tool execution history")
    audit_commands = audit.add_subparsers(dest="subcommand", required=True)
    audit_list = audit_commands.add_parser("list", help="List execution audit events")
    audit_list.add_argument("--connector")
    audit_list.add_argument("--tool-name")
    audit_list.add_argument("--status", choices=["running", "succeeded", "failed"])
    audit_list.add_argument("--limit", type=int, default=100)
    audit_list.set_defaults(handler=_audit_list)

    worker_parser = commands.add_parser("worker", help="Run background job worker")
    worker_commands = worker_parser.add_subparsers(dest="subcommand", required=True)
    worker_run = worker_commands.add_parser("run", help="Process due jobs")
    worker_run.add_argument("--once", action="store_true")
    worker_run.add_argument("--poll-interval", type=float, default=2.0)
    worker_run.set_defaults(handler=_worker_run)

    mcp = commands.add_parser("mcp", help="Run the MCP stdio server")
    mcp.set_defaults(handler=_run_mcp)

    web = commands.add_parser("web", help="Run the local HTTP service")
    web.add_argument("--host", default="127.0.0.1")
    web.add_argument("--port", type=int, default=8787)
    web.set_defaults(handler=_run_web)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.handler(args))
    except (KeyError, ValueError, TypeError, RuntimeError, PermissionError) as exc:
        print(f"Social Bridge error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

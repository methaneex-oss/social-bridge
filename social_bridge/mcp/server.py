"""MCP stdio adapter over the shared integration registry."""
import base64
import json
import logging
import sys
from typing import Any

from social_bridge.integrations import get_default_registry
from social_bridge.mcp.schemas import META_SCHEMAS, SCHEMAS
from social_bridge.integrations.registry import validate_arguments
from social_bridge.jobs import JobQueue
from social_bridge.auth import OAuth2Client, OAuth2Config
from social_bridge.connections import ConnectionStore
from social_bridge.audit import ExecutionAuditStore
from social_bridge.approvals import ApprovalStore

log = logging.getLogger(__name__)
SUPPORTED_PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
TOOLS_PAGE_SIZE = 50


def make_result(msg_id: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def make_error(msg_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def handle_initialize(params: dict | None, msg_id: Any = None) -> dict:
    if params is None:
        params = {}
    if not isinstance(params, dict):
        return make_error(msg_id, -32602, "initialize params must be an object")
    requested = params.get("protocolVersion")
    capabilities = params.get("capabilities")
    client_info = params.get("clientInfo")
    if (
        not isinstance(requested, str) or not requested
        or not isinstance(capabilities, dict)
        or not isinstance(client_info, dict)
        or not isinstance(client_info.get("name"), str) or not client_info["name"].strip()
        or not isinstance(client_info.get("version"), str) or not client_info["version"].strip()
    ):
        return make_error(
            msg_id, -32602,
            "initialize requires protocolVersion, capabilities object, and clientInfo name/version.",
        )
    negotiated = requested if requested in SUPPORTED_PROTOCOL_VERSIONS else SUPPORTED_PROTOCOL_VERSIONS[0]
    return make_result(msg_id, {
        "protocolVersion": negotiated,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": {"name": "social-bridge", "version": "2.0.0"},
    })


def handle_ping(params: dict | None = None, msg_id: Any = None) -> dict:
    if params is not None and not isinstance(params, dict):
        return make_error(msg_id, -32602, "ping params must be an object")
    return make_result(msg_id, {})


def _schema_catalog() -> dict[str, dict]:
    """Build the MCP catalog from the live registry, including installed plugins."""
    catalog = dict(META_SCHEMAS)
    for _manifest, tool in get_default_registry().tools():
        catalog[tool.name] = tool.public_schema()
    return dict(sorted(catalog.items()))


def handle_tools_list(params: dict | None = None, msg_id: Any = None) -> dict:
    if params is None:
        params = {}
    if not isinstance(params, dict):
        return make_error(msg_id, -32602, "tools/list params must be an object")
    cursor = params.get("cursor")
    if cursor is not None and not isinstance(cursor, str):
        return make_error(msg_id, -32602, "Invalid tools/list cursor")
    try:
        offset = int(base64.urlsafe_b64decode(cursor.encode("ascii")).decode("ascii")) if cursor else 0
    except (ValueError, UnicodeError, AttributeError, TypeError):
        return make_error(msg_id, -32602, "Invalid tools/list cursor")
    tools = list(_schema_catalog().values())
    if offset < 0 or offset > len(tools):
        return make_error(msg_id, -32602, "Invalid tools/list cursor")
    page = tools[offset:offset + TOOLS_PAGE_SIZE]
    result = {"tools": page}
    next_offset = offset + len(page)
    if next_offset < len(tools):
        result["nextCursor"] = base64.urlsafe_b64encode(str(next_offset).encode("ascii")).decode("ascii")
    return make_result(msg_id, result)


def _meta_tool(name: str, arguments: dict) -> dict:
    registry = get_default_registry()
    if name == "list_connectors":
        return {
            "connectors": [{
                "key": item.key,
                "display_name": item.display_name,
                "description": item.description,
                "categories": list(item.categories),
                "auth_methods": list(item.auth_methods),
                "tool_count": len(item.tools),
            } for item in registry.connectors()]
        }
    if name == "search_tools":
        matches = registry.tools(
            query=arguments.get("query"),
            connector=arguments.get("connector"),
        )
        return {"tools": [{
            "name": tool.name,
            "connector": manifest.key,
            "description": tool.description,
        } for manifest, tool in matches]}
    if name == "get_tool_schema":
        requested_name = arguments["name"]
        if requested_name in META_SCHEMAS:
            return META_SCHEMAS[requested_name]
        _, tool = registry.tool(requested_name)
        return tool.public_schema()
    if name == "execute_tool":
        return registry.execute(arguments["name"], arguments["arguments"], actor_id="mcp")
    if name == "enqueue_tool":
        registry.authorize(arguments["name"], arguments["arguments"])
        job = JobQueue().enqueue(
            arguments["name"], arguments["arguments"],
            idempotency_key=arguments.get("idempotency_key"),
        )
        return {"id": job.id, "tool_name": job.tool_name, "status": job.status, "run_at": job.run_at}
    if name == "list_jobs":
        jobs = JobQueue().list(
            status=arguments.get("status"), limit=arguments.get("limit", 100),
        )
        return {"jobs": [{
            "id": job.id, "tool_name": job.tool_name, "status": job.status,
            "run_at": job.run_at, "attempts": job.attempts, "has_error": bool(job.error),
        } for job in jobs]}
    if name == "get_job":
        job = JobQueue().get(arguments["job_id"], include_payload=False)
        return {
            "id": job.id, "tool_name": job.tool_name,
            "status": job.status, "run_at": job.run_at, "attempts": job.attempts,
            "has_error": bool(job.error),
        }
    if name == "retry_job":
        job = JobQueue().retry(
            arguments["job_id"],
            confirm_external_state_checked=arguments["confirm_external_state_checked"],
            approval_id=arguments.get("approval_id"),
        )
        return {"id": job.id, "status": job.status}
    if name == "begin_auth":
        client = OAuth2Client(OAuth2Config.from_environment(arguments["connector"]))
        return client.begin()
    if name == "complete_auth":
        client = OAuth2Client(OAuth2Config.from_environment(arguments["connector"]))
        connection = client.complete(
            arguments["state"], arguments["code"], arguments.get("account_id"),
            account_label=arguments.get("account_label"),
        )
        return {
            "id": connection.id, "connector": connection.connector,
            "account_id": connection.account_id, "status": connection.status,
            "scopes": list(connection.scopes), "expires_at": connection.expires_at,
        }
    if name == "refresh_connection":
        client = OAuth2Client(OAuth2Config.from_environment(arguments["connector"]))
        connection = client.refresh(arguments["connection_id"])
        return {
            "id": connection.id, "connector": connection.connector,
            "account_id": connection.account_id, "status": connection.status,
            "expires_at": connection.expires_at,
        }
    if name == "list_execution_events":
        events = ExecutionAuditStore().list(
            connector=arguments.get("connector"),
            tool_name=arguments.get("tool_name"),
            status=arguments.get("status"),
            limit=arguments.get("limit", 100),
        )
        return {"events": events}
    if name == "list_connections":
        connections = ConnectionStore().list(
            connector=arguments.get("connector"),
            include_revoked=arguments.get("include_revoked", False),
        )
        return {"connections": [{
            "id": item.id, "connector": item.connector,
            "account_id": item.account_id, "account_label": item.account_label,
            "status": item.status, "scopes": list(item.scopes),
            "expires_at": item.expires_at,
        } for item in connections]}
    if name == "revoke_connection":
        connection_id = arguments["connection_id"]
        ApprovalStore().consume(
            arguments["approval_id"], "social_bridge", "revoke_connection",
            {"connection_id": connection_id},
        )
        ConnectionStore().revoke(connection_id)
        return {"id": connection_id, "status": "locally_revoked"}
    raise ValueError(f"Unknown meta tool: {name}")


def dispatch_tool(name: str, arguments: dict | None = None) -> dict:
    args = arguments or {}
    if not isinstance(args, dict):
        raise TypeError("Tool arguments must be an object")
    if name in META_SCHEMAS:
        validate_arguments(META_SCHEMAS[name]["inputSchema"], args)
        return _meta_tool(name, args)
    registry = get_default_registry()
    try:
        return registry.execute(name, args, actor_id="mcp")
    except KeyError as exc:
        raise ValueError(f"Unknown tool: {name}") from exc


def handle_tools_call(msg: dict) -> dict:
    msg_id = msg.get("id")
    params = msg.get("params")
    if params is None:
        params = {}
    if not isinstance(params, dict):
        return make_error(msg_id, -32602, "tools/call params must be an object")
    name = params.get("name")
    arguments = params.get("arguments", {})
    if not isinstance(name, str) or not name or not isinstance(arguments, dict):
        return make_error(msg_id, -32602, "tools/call requires a tool name and an arguments object")
    try:
        result = dispatch_tool(name, arguments)
        return make_result(msg_id, {
            "content": [{"type": "text", "text": json.dumps(result, default=str)}],
        })
    except Exception as exc:
        log.error("MCP tool execution failed: %s (%s)", name, type(exc).__name__)
        if isinstance(exc, (KeyError, ValueError, TypeError, PermissionError)):
            message = f"{type(exc).__name__}: {exc}"
        else:
            message = f"{type(exc).__name__}: provider execution failed; inspect local Social Bridge logs."
        return make_result(msg_id, {
            "isError": True,
            "content": [{"type": "text", "text": message}],
        })


def process_message(msg: dict) -> dict | None:
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return make_error(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid Request")
    method = msg.get("method")
    msg_id = msg.get("id")
    is_notification = "id" not in msg
    if not isinstance(method, str) or not method:
        return None if is_notification else make_error(msg_id, -32600, "Invalid Request: method must be a non-empty string")
    if method and method.startswith("notifications/"):
        if not is_notification:
            return make_error(msg_id, -32600, "Notifications must not include an id")
        return None
    if method == "initialize":
        response = handle_initialize(msg.get("params"), msg_id)
    elif method == "ping":
        response = handle_ping(msg.get("params"), msg_id)
    elif method == "tools/list":
        response = handle_tools_list(msg.get("params"), msg_id)
    elif method == "tools/call":
        response = handle_tools_call(msg)
    elif method:
        response = make_error(msg_id, -32601, f"Method not found: {method}")
    else:
        response = make_error(msg_id, -32600, "Invalid Request")
    return None if is_notification else response


def main() -> None:
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            log.warning("Invalid JSON input: %s", exc)
            sys.stdout.write(json.dumps(make_error(None, -32700, "Parse error")) + "\n")
            sys.stdout.flush()
            continue
        response = process_message(message)
        if response is not None:
            sys.stdout.write(json.dumps(response, default=str) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()

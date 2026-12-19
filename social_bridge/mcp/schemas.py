"""MCP schemas generated from the shared integration registry."""
from social_bridge.integrations import get_default_registry

META_SCHEMAS = {
    "list_connectors": {
        "name": "list_connectors",
        "description": "List available integration connectors and their authentication methods.",
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
    "search_tools": {
        "name": "search_tools",
        "description": "Search available integration tools by name or description; optionally filter by connector.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "connector": {"type": "string"},
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    "get_tool_schema": {
        "name": "get_tool_schema",
        "description": "Retrieve the exact input schema for an integration tool before executing it.",
        "inputSchema": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
            "additionalProperties": False,
        },
    },
    "enqueue_tool": {
        "name": "enqueue_tool",
        "description": "Queue a discovered tool for durable background execution. Side-effecting jobs are never automatically retried.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "arguments": {"type": "object"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["name", "arguments"],
            "additionalProperties": False,
        },
    },
    "list_jobs": {
        "name": "list_jobs",
        "description": "List background execution jobs and their statuses.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["queued", "running", "succeeded", "failed", "interrupted"]},
                "limit": {"type": "integer"},
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    "get_job": {
        "name": "get_job",
        "description": "Inspect one background execution job.",
        "inputSchema": {
            "type": "object",
            "properties": {"job_id": {"type": "string"}},
            "required": ["job_id"],
            "additionalProperties": False,
        },
    },
    "retry_job": {
        "name": "retry_job",
        "description": "Manually retry a failed or interrupted job after checking whether its external side effect already occurred.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "job_id": {"type": "string"},
                "confirm_external_state_checked": {"type": "boolean"},
                "approval_id": {"type": "string"},
            },
            "required": ["job_id", "confirm_external_state_checked"],
            "additionalProperties": False,
        },
    },
    "list_execution_events": {
        "name": "list_execution_events",
        "description": "List redacted execution audit metadata without raw tool arguments, results, or credentials.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "connector": {"type": "string"},
                "tool_name": {"type": "string"},
                "status": {"type": "string", "enum": ["running", "succeeded", "failed"]},
                "limit": {"type": "integer"},
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    "begin_auth": {
        "name": "begin_auth",
        "description": "Start an OAuth 2.0 Authorization Code + PKCE flow for a configured connector. Returns the authorization URL and one-time state.",
        "inputSchema": {
            "type": "object",
            "properties": {"connector": {"type": "string"}},
            "required": ["connector"],
            "additionalProperties": False,
        },
    },
    "complete_auth": {
        "name": "complete_auth",
        "description": "Complete a pending OAuth authorization using the callback code and state, then store tokens encrypted.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "connector": {"type": "string"},
                "state": {"type": "string"},
                "code": {"type": "string"},
                "account_id": {"type": "string"},
                "account_label": {"type": "string"},
            },
            "required": ["connector", "state", "code"],
            "additionalProperties": False,
        },
    },
    "refresh_connection": {
        "name": "refresh_connection",
        "description": "Refresh an active OAuth connection for the specified connector.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "connector": {"type": "string"},
                "connection_id": {"type": "string"},
            },
            "required": ["connector", "connection_id"],
            "additionalProperties": False,
        },
    },
    "list_connections": {
        "name": "list_connections",
        "description": "List connection metadata without returning credential values.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "connector": {"type": "string"},
                "include_revoked": {"type": "boolean"},
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    "revoke_connection": {
        "name": "revoke_connection",
        "description": "Disable a connection inside Social Bridge and erase its locally stored credential. This does not guarantee revocation at the upstream provider.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "connection_id": {"type": "string"},
                "approval_id": {"type": "string"},
            },
            "required": ["connection_id", "approval_id"],
            "additionalProperties": False,
        },
    },
    "execute_tool": {
        "name": "execute_tool",
        "description": "Execute a discovered integration tool using its declared arguments.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "arguments": {"type": "object"},
            },
            "required": ["name", "arguments"],
            "additionalProperties": False,
        },
    },
}


def build_schemas():
    registry = get_default_registry()
    generated = {
        tool.name: tool.public_schema()
        for _, tool in registry.tools()
    }
    return {**META_SCHEMAS, **generated}


SCHEMAS = build_schemas()

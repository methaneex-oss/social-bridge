"""Provider-neutral connector and tool registry."""
from __future__ import annotations

from dataclasses import dataclass, field
from importlib.metadata import entry_points
import re
from datetime import datetime, timezone
import logging
import time
from typing import Any, Callable, Mapping

from jsonschema import Draft202012Validator, SchemaError


Executor = Callable[[dict[str, Any]], Any]
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ToolDefinition:
    """A callable capability exposed by a connector."""

    name: str
    description: str
    input_schema: Mapping[str, Any]
    executor: Executor = field(repr=False, compare=False)
    risk_level: str = "read"
    requires_approval: bool = False
    idempotent: bool = True
    required_scopes: tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", self.name):
            raise ValueError("Tool name must be a non-empty identifier using letters, numbers, underscores, or hyphens")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError(f"Tool {self.name} requires a non-empty description")
        if not isinstance(self.input_schema, Mapping):
            raise TypeError(f"Input schema for {self.name} must be a mapping")
        if not callable(self.executor):
            raise TypeError(f"Executor for {self.name} must be callable")
        if not isinstance(self.risk_level, str) or self.risk_level not in ("read", "write", "destructive"):
            raise ValueError("risk_level must be read, write, or destructive")
        if not isinstance(self.requires_approval, bool) or not isinstance(self.idempotent, bool):
            raise ValueError("requires_approval and idempotent must be booleans")
        if self.risk_level == "read" and self.requires_approval:
            raise ValueError("Read-only tools cannot require write approval")
        if self.risk_level in ("write", "destructive") and not self.requires_approval:
            raise ValueError("Write and destructive tools must require operator approval")
        if not isinstance(self.required_scopes, tuple) or any(
            not isinstance(scope, str) or not scope for scope in self.required_scopes
        ):
            raise ValueError("required_scopes must be a tuple of non-empty strings")
        if self.requires_approval:
            properties = self.input_schema.get("properties", {})
            required = self.input_schema.get("required", [])
            if properties.get("approval_id", {}).get("type") != "string" or "approval_id" not in required:
                raise ValueError("Approval-required tools must declare required string approval_id input")
        if self.required_scopes:
            properties = self.input_schema.get("properties", {})
            required = self.input_schema.get("required", [])
            if properties.get("connection_id", {}).get("type") != "string" or "connection_id" not in required:
                raise ValueError("Scoped tools must declare required string connection_id input")

    def public_schema(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": dict(self.input_schema),
            "annotations": {
                "readOnlyHint": self.risk_level == "read",
                "destructiveHint": self.risk_level == "destructive",
                "idempotentHint": self.idempotent,
            },
            "x-social-bridge-risk": self.risk_level,
            "x-social-bridge-requires-approval": self.requires_approval,
            "x-social-bridge-required-scopes": list(self.required_scopes),
        }


@dataclass(frozen=True)
class ConnectorManifest:
    """Stable identity and descriptive metadata for an integration."""

    key: str
    display_name: str
    description: str
    categories: tuple[str, ...] = ()
    auth_methods: tuple[str, ...] = ()
    docs_url: str | None = None
    tools: tuple[ToolDefinition, ...] = ()

    def __post_init__(self):
        if not isinstance(self.key, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", self.key):
            raise ValueError("Connector key must be a normalized lowercase identifier")
        if not isinstance(self.display_name, str) or not self.display_name.strip():
            raise ValueError("Connector display_name is required")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("Connector description is required")
        if not isinstance(self.categories, tuple) or any(
            not isinstance(item, str) or not item for item in self.categories
        ):
            raise ValueError("Connector categories must be a tuple of non-empty strings")
        if not isinstance(self.auth_methods, tuple) or any(
            not isinstance(item, str) or not item for item in self.auth_methods
        ):
            raise ValueError("Connector auth_methods must be a tuple of non-empty strings")
        if not isinstance(self.tools, tuple) or any(
            not isinstance(tool, ToolDefinition) for tool in self.tools
        ):
            raise TypeError("Connector tools must be a tuple of ToolDefinition values")
        if self.docs_url is not None and not isinstance(self.docs_url, str):
            raise ValueError("Connector docs_url must be a string when supplied")
        names = [tool.name for tool in self.tools]
        if len(names) != len(set(names)):
            raise ValueError(f"Duplicate tool names in connector {self.key}")


def validate_arguments(schema: Mapping[str, Any], value: dict[str, Any], path: str = "arguments") -> None:
    """Validate arguments against JSON Schema Draft 2020-12."""
    if not isinstance(value, dict):
        raise TypeError(f"{path} must be an object")
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        raise ValueError(f"Invalid JSON Schema: {exc.message}") from exc

    validator = Draft202012Validator(schema)
    errors = sorted(
        validator.iter_errors(value),
        key=lambda error: (
            tuple(str(part) for part in error.absolute_path),
            {"type": 0, "required": 1, "additionalProperties": 2, "enum": 3}.get(error.validator, 4),
            str(error.validator),
        ),
    )
    if not errors:
        return

    error = errors[0]
    location = path
    if error.absolute_path:
        location += "." + ".".join(str(part) for part in error.absolute_path)

    if error.validator == "required" and isinstance(error.instance, dict):
        missing = sorted(set(error.validator_value) - set(error.instance))
        if missing:
            raise ValueError(f"{location}.{missing[0]} is required")
    if error.validator == "additionalProperties" and isinstance(error.instance, dict):
        allowed = set(error.schema.get("properties", {}))
        patterns = tuple(error.schema.get("patternProperties", {}))
        extras = sorted(
            key for key in set(error.instance) - allowed
            if not any(re.search(pattern, key) for pattern in patterns)
        )
        if extras:
            raise ValueError(
                f"{location} contains unsupported properties: {', '.join(extras)}"
            )
    if error.validator == "type":
        expected = error.validator_value
        if isinstance(expected, list):
            expected = " or ".join(expected)
        article = "an" if expected in ("integer", "object", "array") else "a"
        raise ValueError(f"{location} must be {article} {expected}")
    if error.validator == "enum":
        raise ValueError(
            f"{location} must be one of: {', '.join(map(str, error.validator_value))}"
        )
    raise ValueError(f"{location}: {error.message}")


class IntegrationRegistry:
    """In-memory registry with duplicate protection and deterministic lookup."""

    def __init__(self, audit_store=None, approval_store=None, connection_store=None):
        self._connectors: dict[str, ConnectorManifest] = {}
        self._tools: dict[str, tuple[str, ToolDefinition]] = {}
        self._audit_store = audit_store
        self._approval_store = approval_store
        self._connection_store = connection_store

    def _begin_execution(self, connector, tool_name, arguments, started_at, actor_id):
        if self._audit_store is None:
            return None
        connection_id = arguments.get("connection_id") if isinstance(arguments, dict) else None
        if not isinstance(connection_id, str):
            connection_id = None
        return self._audit_store.begin(
            connector=connector, tool_name=tool_name,
            connection_id=connection_id, actor_id=actor_id,
            started_at=started_at,
        )

    def _finish_execution(self, event_id, tool_name, duration_ms, status, error_type=None):
        if event_id is None:
            return
        try:
            self._audit_store.finish(
                event_id, status=status, duration_ms=duration_ms,
                error_type=error_type,
            )
        except Exception:
            log.exception("Unable to finalize execution audit event for %s", tool_name)

    def load_entry_points(self, group: str = "social_bridge.connectors") -> list[str]:
        """Load explicitly installed connector plugins from Python entry points.

        Entry points execute trusted installed Python code. Only install plugins
        from sources the operator trusts.
        """
        loaded = []
        discovered = entry_points()
        if hasattr(discovered, "select"):
            selected = discovered.select(group=group)
        elif isinstance(discovered, dict):
            selected = discovered.get(group, [])
        else:
            selected = [item for item in discovered if getattr(item, "group", None) == group]
        for entry in sorted(selected, key=lambda item: item.name):
            factory = entry.load()
            manifest = factory() if callable(factory) else factory
            if not isinstance(manifest, ConnectorManifest):
                raise TypeError(
                    f"Connector entry point {entry.name} must return ConnectorManifest"
                )
            self.register(manifest)
            loaded.append(manifest.key)
        return loaded

    def register(self, manifest: ConnectorManifest) -> None:
        if manifest.key in self._connectors:
            raise ValueError(f"Connector already registered: {manifest.key}")
        collisions = [tool.name for tool in manifest.tools if tool.name in self._tools]
        if collisions:
            raise ValueError("Tool names already registered: " + ", ".join(collisions))
        for tool in manifest.tools:
            if not tool.name or tool.name.strip() != tool.name:
                raise ValueError("Tool name must be a non-empty normalized string")
            if not isinstance(tool.input_schema, Mapping):
                raise TypeError(f"Input schema for {tool.name} must be a mapping")
            try:
                Draft202012Validator.check_schema(tool.input_schema)
            except SchemaError as exc:
                raise ValueError(
                    f"Invalid JSON Schema for tool {tool.name}: {exc.message}"
                ) from exc
        self._connectors[manifest.key] = manifest
        for tool in manifest.tools:
            self._tools[tool.name] = (manifest.key, tool)

    def connector(self, key: str) -> ConnectorManifest:
        try:
            return self._connectors[key]
        except KeyError as exc:
            raise KeyError(f"Unknown connector: {key}") from exc

    def tool(self, name: str) -> tuple[ConnectorManifest, ToolDefinition]:
        try:
            connector_key, tool = self._tools[name]
        except KeyError as exc:
            raise KeyError(f"Unknown tool: {name}") from exc
        return self._connectors[connector_key], tool

    def connectors(self, query: str | None = None) -> list[ConnectorManifest]:
        values = self._connectors.values()
        if query:
            needle = query.casefold()
            values = (
                item for item in values
                if needle in item.key.casefold()
                or needle in item.display_name.casefold()
                or needle in item.description.casefold()
                or any(needle in category.casefold() for category in item.categories)
            )
        return sorted(values, key=lambda item: item.key)

    def tools(self, query: str | None = None, connector: str | None = None) -> list[tuple[ConnectorManifest, ToolDefinition]]:
        if connector is not None:
            self.connector(connector)
        needle = query.casefold() if query else None
        results = []
        for name in sorted(self._tools):
            owner, tool = self._tools[name]
            manifest = self._connectors[owner]
            if connector is not None and owner != connector:
                continue
            if needle and needle not in name.casefold() and needle not in tool.description.casefold():
                continue
            results.append((manifest, tool))
        return results

    def validate(self, name: str, arguments: dict[str, Any] | None = None) -> None:
        _, tool = self.tool(name)
        args = {} if arguments is None else arguments
        if not isinstance(args, dict):
            raise TypeError("Tool arguments must be an object")
        validate_arguments(tool.input_schema, args)

    def authorize(self, name: str, arguments: dict[str, Any] | None = None) -> None:
        manifest, tool = self.tool(name)
        args = {} if arguments is None else arguments
        if not isinstance(args, dict):
            raise TypeError("Tool arguments must be an object")
        validate_arguments(tool.input_schema, args)
        if tool.required_scopes:
            connection_id = args.get("connection_id")
            if not isinstance(connection_id, str) or not connection_id:
                raise PermissionError(
                    f"{name} requires an explicit connection_id with scopes: "
                    + ", ".join(tool.required_scopes)
                )
            from social_bridge.connections import ConnectionStore
            store = self._connection_store or ConnectionStore()
            connection = store.get_metadata(connection_id)
            if connection.connector != manifest.key:
                raise PermissionError("Selected connection belongs to a different connector")
            missing = sorted(set(tool.required_scopes) - set(connection.scopes))
            if missing:
                raise PermissionError(
                    "Connected account is missing required scopes: " + ", ".join(missing)
                )

    def execute(
        self, name: str, arguments: dict[str, Any] | None = None, *,
        actor_id: str = "local",
    ) -> Any:
        manifest, tool = self.tool(name)
        args = {} if arguments is None else arguments
        started_at = datetime.now(timezone.utc).isoformat()
        started_clock = time.monotonic()
        if not isinstance(actor_id, str) or not actor_id or len(actor_id) > 128:
            raise ValueError("actor_id must be a non-empty string of at most 128 characters")
        event_id = self._begin_execution(manifest.key, name, args, started_at, actor_id)
        try:
            if not isinstance(args, dict):
                raise TypeError("Tool arguments must be an object")
            self.authorize(name, args)
            execution_args = dict(args)
            if tool.requires_approval:
                approval_id = execution_args.pop("approval_id", None)
                if self._approval_store is None:
                    raise PermissionError("Approval service is not configured for this registry")
                self._approval_store.consume(
                    approval_id, manifest.key, name, args,
                )
            else:
                execution_args.pop("approval_id", None)
            result = tool.executor(execution_args)
        except Exception as exc:
            duration_ms = int((time.monotonic() - started_clock) * 1000)
            self._finish_execution(
                event_id, name, duration_ms, "failed", type(exc).__name__,
            )
            raise
        duration_ms = int((time.monotonic() - started_clock) * 1000)
        self._finish_execution(event_id, name, duration_ms, "succeeded")
        return result


def get_default_registry() -> IntegrationRegistry:
    """Build the current verified-in-code connector catalog.

    The social adapters are marked experimental until provider-backed tests
    establish their auth scopes and live operation behavior.
    """
    from social_bridge.integrations.social_connectors import register_social_connectors
    from social_bridge.integrations.github_connector import register_github_connector
    from social_bridge.audit import ExecutionAuditStore
    from social_bridge.approvals import ApprovalStore

    registry = IntegrationRegistry(
        audit_store=ExecutionAuditStore(), approval_store=ApprovalStore(),
    )
    register_social_connectors(registry)
    register_github_connector(registry)
    registry.load_entry_points()
    return registry

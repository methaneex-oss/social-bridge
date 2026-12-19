"""Integration registry schema validation tests."""
import tempfile
import unittest
from pathlib import Path

from social_bridge.approvals import ApprovalStore
from social_bridge.connections import ConnectionStore
from social_bridge.security.secrets import SecretCipher

from social_bridge.integrations.social_connectors import _status
from social_bridge.integrations.registry import (
    ConnectorManifest, IntegrationRegistry, ToolDefinition,
)


class ToolSchemaValidationTests(unittest.TestCase):
    def setUp(self):
        self.registry = IntegrationRegistry()
        self.registry.register(ConnectorManifest(
            "sample", "Sample", "Example",
            tools=(ToolDefinition(
                "sample_create", "Create example",
                {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "count": {"type": "integer", "enum": [1, 2]},
                    },
                    "required": ["name"],
                    "additionalProperties": False,
                },
                lambda args: args,
            ),),
        ))

    def test_valid_arguments_execute(self):
        self.assertEqual(
            self.registry.execute("sample_create", {"name": "ok", "count": 2}),
            {"name": "ok", "count": 2},
        )

    def test_required_arguments_are_enforced(self):
        with self.assertRaisesRegex(ValueError, "name is required"):
            self.registry.execute("sample_create", {})

    def test_unknown_arguments_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsupported properties"):
            self.registry.execute("sample_create", {"name": "ok", "surprise": True})

    def test_write_tool_requires_one_time_approval_and_hides_token_from_executor(self):
        with tempfile.TemporaryDirectory() as temp:
            approvals = ApprovalStore(Path(temp) / "approvals.sqlite3")
            registry = IntegrationRegistry(approval_store=approvals)
            seen = []
            tool = ToolDefinition(
                "sample_write", "Write example",
                {
                    "type": "object",
                    "properties": {
                        "connection_id": {"type": "string"},
                        "text": {"type": "string"},
                        "approval_id": {"type": "string"},
                    },
                    "required": ["connection_id", "text", "approval_id"],
                    "additionalProperties": False,
                },
                lambda args: seen.append(args) or {"ok": True},
                risk_level="write", requires_approval=True, idempotent=False,
            )
            registry.register(ConnectorManifest(
                "sample", "Sample", "Example", tools=(tool,),
            ))
            approved_arguments = {"connection_id": "conn-1", "text": "approved"}
            token = approvals.create("sample", "sample_write", approved_arguments)
            result = registry.execute(
                "sample_write", {**approved_arguments, "approval_id": token},
            )
            self.assertEqual(result, {"ok": True})
            self.assertEqual(seen, [approved_arguments])
            self.assertFalse(tool.public_schema()["annotations"]["readOnlyHint"])
            with self.assertRaises(PermissionError):
                registry.execute("sample_write", {
                    **approved_arguments, "approval_id": token,
                })

    def test_write_tool_must_declare_approval_id_in_schema(self):
        with self.assertRaisesRegex(ValueError, "required string approval_id"):
            ToolDefinition(
                "unsafe_write", "Unsafe",
                {"type": "object", "properties": {}, "required": []},
                lambda args: None, risk_level="write", requires_approval=True,
            )

    def test_write_tool_without_approval_is_blocked_before_executor(self):
        called = []
        tool = ToolDefinition(
            "sample_write", "Write example",
            {
                "type": "object",
                "properties": {"approval_id": {"type": "string"}},
                "required": ["approval_id"],
            },
            lambda args: called.append(True),
            risk_level="write", requires_approval=True,
        )
        registry = IntegrationRegistry()
        registry.register(ConnectorManifest("sample", "Sample", "Example", tools=(tool,)))
        with self.assertRaises(PermissionError):
            registry.execute("sample_write", {"approval_id": "unverified"})
        self.assertEqual(called, [])

    def test_required_scopes_are_enforced_for_selected_connection(self):
        with tempfile.TemporaryDirectory() as temp:
            store = ConnectionStore(
                Path(temp) / "connections.sqlite3",
                SecretCipher(SecretCipher.generate_key()),
            )
            connection = store.save(
                "sample", "acct-1", '{"access_token":"secret"}',
                scopes=["profile.read", "posts.write"],
            )
            registry = IntegrationRegistry(connection_store=store)
            registry.register(ConnectorManifest(
                "sample", "Sample", "Scoped connector",
                tools=(ToolDefinition(
                    "sample_scoped", "Scoped read",
                    {
                        "type": "object",
                        "properties": {"connection_id": {"type": "string"}},
                        "required": ["connection_id"],
                    },
                    lambda args: {"ok": True},
                    required_scopes=("profile.read",),
                ),),
            ))
            self.assertEqual(
                registry.execute("sample_scoped", {"connection_id": connection.id}),
                {"ok": True},
            )
            with self.assertRaisesRegex(PermissionError, "missing required scopes"):
                registry.execute("sample_scoped", {"connection_id": store.save(
                    "sample", "acct-2", "{}", scopes=["posts.write"],
                ).id})
            other = store.save("other", "acct-3", "{}", scopes=["profile.read"])
            with self.assertRaisesRegex(PermissionError, "different connector"):
                registry.execute("sample_scoped", {"connection_id": other.id})
            store.revoke(connection.id)
            with self.assertRaises(PermissionError):
                registry.execute("sample_scoped", {"connection_id": connection.id})

    def test_execution_audit_records_caller_identity(self):
        events = []
        class AuditStore:
            def begin(self, **kwargs):
                events.append(kwargs)
                return "event-1"
            def finish(self, *args, **kwargs):
                pass
        registry = IntegrationRegistry(audit_store=AuditStore())
        registry.register(ConnectorManifest(
            "sample", "Sample", "Audit test",
            tools=(ToolDefinition(
                "sample_read", "Read",
                {"type": "object", "properties": {}, "additionalProperties": False},
                lambda arguments: {"ok": True},
            ),),
        ))
        registry.execute("sample_read", {}, actor_id="api-key:abc123")
        self.assertEqual(events[0]["actor_id"], "api-key:abc123")

    def test_status_adapter_calls_provider_method_without_assumed_arguments(self):
        calls = []
        class Provider:
            def __init__(self, connection_id=None):
                calls.append(("init", connection_id))
            def bridge_status(self):
                calls.append(("status",))
                return {"connected": True}
        result = _status(Provider)({"connection_id": "connection-1"})
        self.assertEqual(result, {"connected": True})
        self.assertEqual(calls, [("init", "connection-1"), ("status",)])

    def test_nested_json_schema_constraints_are_enforced(self):
        registry = IntegrationRegistry()
        registry.register(ConnectorManifest(
            "advanced", "Advanced", "Nested JSON Schema example",
            tools=(ToolDefinition(
                "advanced_create", "Validate nested values",
                {
                    "type": "object",
                    "properties": {
                        "profile": {
                            "type": "object",
                            "properties": {
                                "handle": {"type": "string", "minLength": 3, "pattern": "^[a-z0-9_]+$"},
                            },
                            "required": ["handle"],
                            "additionalProperties": False,
                        },
                        "tags": {
                            "type": "array",
                            "items": {"type": "string", "minLength": 1},
                            "minItems": 1,
                        },
                    },
                    "required": ["profile", "tags"],
                    "additionalProperties": False,
                },
                lambda args: {"ok": True},
            ),),
        ))
        self.assertEqual(
            registry.execute("advanced_create", {
                "profile": {"handle": "creator_1"}, "tags": ["video"],
            }),
            {"ok": True},
        )
        with self.assertRaisesRegex(ValueError, "profile.handle"):
            registry.execute("advanced_create", {
                "profile": {"handle": "NO SPACE"}, "tags": ["video"],
            })
        with self.assertRaisesRegex(ValueError, "tags.0"):
            registry.execute("advanced_create", {
                "profile": {"handle": "creator_1"}, "tags": [""],
            })

    def test_invalid_plugin_json_schema_is_rejected_at_registration(self):
        registry = IntegrationRegistry()
        with self.assertRaisesRegex(ValueError, "Invalid JSON Schema"):
            registry.register(ConnectorManifest(
                "bad_schema", "Bad Schema", "Invalid schema",
                tools=(ToolDefinition(
                    "bad_schema_tool", "Bad schema",
                    {"type": "object", "properties": {"x": {"type": "not-a-json-type"}}},
                    lambda args: None,
                ),),
            ))

    def test_types_and_enum_are_enforced(self):
        with self.assertRaisesRegex(ValueError, "must be an integer"):
            self.registry.execute("sample_create", {"name": "ok", "count": True})
        with self.assertRaisesRegex(ValueError, "must be one of"):
            self.registry.execute("sample_create", {"name": "ok", "count": 3})


if __name__ == "__main__":
    unittest.main()

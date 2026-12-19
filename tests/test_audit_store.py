"""Execution audit persistence and redaction tests."""
import tempfile
import unittest
from pathlib import Path

from social_bridge.audit import ExecutionAuditStore
from social_bridge.integrations.registry import ConnectorManifest, IntegrationRegistry, ToolDefinition


class ExecutionAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = ExecutionAuditStore(Path(self.temp.name) / "audit.sqlite3")

    def tearDown(self):
        self.temp.cleanup()

    def test_registry_records_success_without_raw_arguments_or_results(self):
        registry = IntegrationRegistry(audit_store=self.store)
        registry.register(ConnectorManifest(
            "sample", "Sample", "Audit test",
            tools=(ToolDefinition(
                "sample_echo",
                "Echo",
                {"type": "object", "properties": {
                    "connection_id": {"type": "string"},
                    "api_token": {"type": "string"},
                }, "required": [], "additionalProperties": False},
                lambda args: {"secret_result": "do-not-store"},
            ),),
        ))
        result = registry.execute("sample_echo", {
            "connection_id": "conn-1", "api_token": "super-secret",
        })
        self.assertEqual(result["secret_result"], "do-not-store")
        events = self.store.list()
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertEqual(event["status"], "succeeded")
        self.assertEqual(event["connection_id"], "conn-1")
        self.assertNotIn("api_token", event)
        self.assertNotIn("super-secret", repr(event))
        self.assertNotIn("do-not-store", repr(event))

    def test_registry_records_failure_type_without_exception_text(self):
        registry = IntegrationRegistry(audit_store=self.store)
        registry.register(ConnectorManifest(
            "sample", "Sample", "Audit test",
            tools=(ToolDefinition(
                "sample_fail", "Fail",
                {"type": "object", "properties": {}, "required": []},
                lambda args: (_ for _ in ()).throw(RuntimeError("token=secret-value")),
            ),),
        ))
        with self.assertRaisesRegex(RuntimeError, "token=secret-value"):
            registry.execute("sample_fail", {})
        event = self.store.list(status="failed")[0]
        self.assertEqual(event["error_type"], "RuntimeError")
        self.assertNotIn("secret-value", repr(event))

    def test_unfinished_execution_remains_visible_as_running(self):
        event_id = self.store.begin(
            connector="sample", tool_name="sample_write",
            connection_id=None, started_at="2026-12-19T00:00:00+00:00",
        )
        event = self.store.list(status="running")[0]
        self.assertEqual(event["id"], event_id)
        self.assertIsNone(event["finished_at"])

    def test_audit_filters_and_limits_are_validated(self):
        self.store.record(
            connector="youtube", tool_name="youtube_status", connection_id=None,
            status="succeeded", started_at="2026-12-19T00:00:00+00:00",
            duration_ms=2,
        )
        self.assertEqual(len(self.store.list(connector="youtube")), 1)
        with self.assertRaises(ValueError):
            self.store.list(limit=0)


if __name__ == "__main__":
    unittest.main()

"""CLI parser and command contract tests."""
import unittest
import json
import os
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO


from social_bridge.cli import main as cli
from social_bridge.cli.main import build_parser


class CLIContractTests(unittest.TestCase):
    def test_general_integration_commands_parse(self):
        parser = build_parser()
        self.assertEqual(parser.parse_args(["connectors", "list"]).subcommand, "list")
        args = parser.parse_args(["tools", "search", "calendar", "--connector", "sample"])
        self.assertEqual(args.query, "calendar")
        self.assertEqual(args.connector, "sample")
        self.assertEqual(parser.parse_args(["tools", "schema", "some_tool"]).name, "some_tool")
        self.assertEqual(
            parser.parse_args(["tools", "call", "some_tool", "--arguments-json", '{"x":1}']).arguments_json,
            '{"x":1}',
        )

    def test_connection_and_security_commands_parse(self):
        parser = build_parser()
        self.assertEqual(parser.parse_args(["connections", "list"]).command, "connections")
        self.assertEqual(parser.parse_args(["connections", "revoke", "id"]).connection_id, "id")
        add_key = parser.parse_args([
            "connections", "add-api-key", "notion", "--account-id", "workspace-1",
            "--credential-env", "NOTION_TOKEN", "--scopes", "read,write",
        ])
        self.assertEqual(add_key.connector, "notion")
        self.assertEqual(add_key.credential_env, "NOTION_TOKEN")
        self.assertEqual(parser.parse_args(["security", "generate-key"]).subcommand, "generate-key")

    def test_oauth_commands_parse(self):
        parser = build_parser()
        begin = parser.parse_args(["auth", "begin", "youtube"])
        self.assertEqual(begin.connector, "youtube")
        complete = parser.parse_args([
            "auth", "complete", "youtube", "--state", "state",
            "--code", "code", "--account-id", "channel-1",
        ])
        self.assertEqual(complete.account_id, "channel-1")
        discover = parser.parse_args([
            "auth", "complete", "youtube", "--state", "state", "--code", "code",
        ])
        self.assertIsNone(discover.account_id)
        refresh = parser.parse_args(["auth", "refresh", "youtube", "connection-1"])
        self.assertEqual(refresh.connection_id, "connection-1")

    def test_jobs_and_worker_commands_parse(self):
        parser = build_parser()
        job = parser.parse_args(["jobs", "enqueue", "youtube_status", "--arguments-json", "{}"])
        self.assertEqual(job.tool_name, "youtube_status")
        self.assertEqual(parser.parse_args(["jobs", "list", "--status", "queued"]).status, "queued")
        self.assertEqual(parser.parse_args(["jobs", "retry", "job-id", "--confirm-external-state-checked"]).job_id, "job-id")
        with self.assertRaises(SystemExit):
            parser.parse_args(["jobs", "retry", "job-id"])
        retry_write = parser.parse_args([
            "jobs", "retry", "job-id", "--confirm-external-state-checked",
            "--approval-id", "fresh-token",
        ])
        self.assertEqual(retry_write.approval_id, "fresh-token")
        worker = parser.parse_args(["worker", "run", "--once"])
        self.assertTrue(worker.once)

    def test_jobs_enqueue_executes_with_timezone_aware_run_at(self):
        registry = SimpleNamespace(authorize=lambda name, arguments: None)
        job = SimpleNamespace(id="job-1", tool_name="sample_tool", status="queued", run_at="2026-12-20T10:00:00+00:00")
        queue = SimpleNamespace(enqueue=lambda *args, **kwargs: job)
        args = SimpleNamespace(
            arguments_json='{"text":"hello"}', run_at="2026-12-20T10:00:00Z",
            tool_name="sample_tool", idempotency_key="cli-test",
        )
        output = StringIO()
        with patch.object(cli, "get_default_registry", return_value=registry), \
             patch.object(cli, "JobQueue", return_value=queue), \
             redirect_stdout(output):
            self.assertEqual(cli._jobs_enqueue(args), 0)
        self.assertIn('"status": "queued"', output.getvalue())

    def test_master_key_rotation_command_uses_environment_variable(self):
        args = build_parser().parse_args([
            "security", "rotate-master-key", "--new-key-env", "NEXT_KEY",
        ])
        self.assertEqual(args.new_key_env, "NEXT_KEY")

    def test_api_key_security_commands_parse(self):
        parser = build_parser()
        create = parser.parse_args([
            "security", "create-api-key", "--label", "agent",
            "--scopes", "read,execute",
        ])
        self.assertEqual(create.scopes, "read,execute")
        listing = parser.parse_args(["security", "list-api-keys", "--include-revoked"])
        self.assertTrue(listing.include_revoked)
        revoke = parser.parse_args(["security", "revoke-api-key", "key-id"])
        self.assertEqual(revoke.key_id, "key-id")

    def test_job_inspection_redacts_approval_and_credential_fields(self):
        value = cli._redact_sensitive({
            "approval_id": "one-time-token",
            "nested": {"api_key": "provider-secret", "accessToken": "camel-secret", "caption": "safe"},
        })
        self.assertEqual(value["approval_id"], "[REDACTED]")
        self.assertEqual(value["nested"]["api_key"], "[REDACTED]")
        self.assertEqual(value["nested"]["accessToken"], "[REDACTED]")
        self.assertEqual(value["nested"]["caption"], "safe")

    def test_approval_command_requires_explicit_confirmation(self):
        parser = build_parser()
        approved = parser.parse_args([
            "approvals", "create", "youtube_upload",
            "--arguments-json", '{"connection_id":"c","file_path":"x","title":"t"}',
            "--confirm",
        ])
        self.assertTrue(approved.confirm)
        with self.assertRaises(SystemExit):
            parser.parse_args([
                "approvals", "create", "youtube_upload",
                "--arguments-json", "{}",
            ])

    def test_operator_can_create_approval_for_connection_revocation(self):
        from social_bridge.connections import ConnectionStore
        from social_bridge.security.secrets import SecretCipher
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_DATABASE": temp + "/cli-revoke.sqlite3",
                "SOCIAL_BRIDGE_MASTER_KEY": SecretCipher.generate_key(),
            }):
                connection = ConnectionStore().save("sample", "account-1", "credential")
                args = SimpleNamespace(
                    tool_name="revoke_connection",
                    arguments_json=json.dumps({"connection_id": connection.id}),
                    ttl_seconds=300,
                )
                output = StringIO()
                with redirect_stdout(output):
                    self.assertEqual(cli._approval_create(args), 0)
                payload = json.loads(output.getvalue())
                self.assertEqual(payload["tool_name"], "revoke_connection")
                self.assertTrue(payload["approval_id"])

    def test_audit_command_parses_filters(self):
        args = build_parser().parse_args([
            "audit", "list", "--connector", "youtube",
            "--tool-name", "youtube_status", "--status", "succeeded",
        ])
        self.assertEqual(args.connector, "youtube")
        self.assertEqual(args.tool_name, "youtube_status")
        self.assertEqual(args.status, "succeeded")

    def test_mcp_and_web_commands_parse(self):
        parser = build_parser()
        self.assertEqual(parser.parse_args(["mcp"]).command, "mcp")
        web = parser.parse_args(["web", "--host", "127.0.0.1", "--port", "9000"])
        self.assertEqual(web.port, 9000)


if __name__ == "__main__":
    unittest.main()

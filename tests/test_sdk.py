"""Public Python SDK contract tests."""
import tempfile
import os
from unittest.mock import patch
import unittest
from pathlib import Path

from social_bridge.connections import ConnectionStore
from social_bridge.integrations.registry import ConnectorManifest, IntegrationRegistry, ToolDefinition
from social_bridge.jobs import JobQueue
from social_bridge.sdk import SocialBridgeClient, RemoteSocialBridgeClient
from social_bridge.security.secrets import SecretCipher


class SDKTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        path = Path(self.temp.name) / "sdk.sqlite3"
        registry = IntegrationRegistry()
        registry.register(ConnectorManifest(
            "sample", "Sample", "Test connector",
            tools=(ToolDefinition(
                "sample_echo", "Echo",
                {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
                lambda args: {"echo": args["text"]},
            ),),
        ))
        self.client_cipher = SecretCipher(SecretCipher.generate_key())
        self.client = SocialBridgeClient(
            registry=registry,
            connections=ConnectionStore(path, self.client_cipher),
            jobs=JobQueue(path, self.client_cipher),
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_remote_sdk_requires_https_outside_loopback(self):
        with self.assertRaisesRegex(ValueError, "must use HTTPS"):
            RemoteSocialBridgeClient("http://api.example.com", api_key="secret")
        self.assertIsNotNone(RemoteSocialBridgeClient("http://127.0.0.1:8787"))
        self.assertIsNotNone(RemoteSocialBridgeClient("https://api.example.com", api_key="secret"))
        with self.assertRaisesRegex(ValueError, "must not contain credentials"):
            RemoteSocialBridgeClient("https://user:pass@api.example.com")

    def test_remote_sdk_does_not_follow_authenticated_redirects(self):
        import urllib.error
        from unittest.mock import patch
        client = RemoteSocialBridgeClient("https://api.example.com", api_key="sensitive-key")
        redirect = urllib.error.HTTPError(
            "https://api.example.com/api/v1/connectors", 302, "Found", {}, None,
        )
        with patch("social_bridge.sdk.http_client._NO_REDIRECT_OPENER.open", side_effect=redirect) as opener:
            with self.assertRaises(Exception):
                client.connectors()
        opener.assert_called_once()

    def test_discover_and_execute(self):
        self.assertEqual(self.client.connectors()[0]["key"], "sample")
        self.assertEqual(self.client.search_tools("echo")[0]["name"], "sample_echo")
        self.assertEqual(self.client.tool_schema("sample_echo")["connector"], "sample")
        self.assertEqual(self.client.execute("sample_echo", {"text": "hi"}), {"echo": "hi"})

    def test_sdk_can_store_encrypted_api_key_connection(self):
        connection = self.client.add_api_key_connection(
            "sample", "api-workspace", "sdk-api-secret", scopes=("read",),
        )
        self.assertEqual(self.client.connections.get_api_key(connection.id), "sdk-api-secret")

    def test_sdk_connection_revocation_requires_operator_approval(self):
        connection = self.client.connections.save(
            "sample", "revocable-account", "private-credential",
        )
        approval_id = self.client.create_approval(
            "revoke_connection", {"connection_id": connection.id}, confirm=True,
        )
        self.client.revoke_connection(connection.id, approval_id=approval_id)
        with self.assertRaises(PermissionError):
            self.client.connections.get_credential(connection.id)

    def test_remote_sdk_sends_approval_id_when_revoking_connection(self):
        client = RemoteSocialBridgeClient("http://127.0.0.1:8787")
        with patch.object(client, "_request", return_value={"status": "locally_revoked"}) as request:
            result = client.revoke_connection("connection-1", approval_id="one-time-token")
        self.assertEqual(result["status"], "locally_revoked")
        self.assertEqual(
            request.call_args.args,
            ("POST", "/api/v1/connections/connection-1/revoke", {"approval_id": "one-time-token"}),
        )
        with self.assertRaisesRegex(ValueError, "approval_id is required"):
            client.revoke_connection("connection-1", approval_id="")

    def test_retry_requires_external_state_confirmation(self):
        job = self.client.enqueue("sample_echo", {"text": "retry"})
        self.client.jobs.claim_next("sdk-worker")
        self.client.jobs.fail(job.id, "sdk-worker", "temporary failure")
        with self.assertRaisesRegex(ValueError, "Explicitly confirm"):
            self.client.retry_job(job.id, confirm_external_state_checked=False)
        retried = self.client.retry_job(job.id, confirm_external_state_checked=True)
        self.assertEqual(retried.status, "queued")

    def test_enqueue_validates_before_persisting(self):
        job = self.client.enqueue("sample_echo", {"text": "queued"})
        self.assertEqual(self.client.get_job(job.id).status, "queued")
        with self.assertRaises(ValueError):
            self.client.enqueue("sample_echo", {})


if __name__ == "__main__":
    unittest.main()

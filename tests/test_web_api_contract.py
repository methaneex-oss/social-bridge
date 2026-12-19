"""Tests for the registry-backed local REST API."""
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from social_bridge.web.server import route_request
from social_bridge.security.secrets import SecretCipher
from social_bridge.connections import ConnectionStore


class WebAPIContractTests(unittest.TestCase):
    def test_health_and_status_are_explicit(self):
        status, _, payload = route_request("GET", "/api/v1/health")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        status, _, payload = route_request("GET", "/api/status")
        self.assertEqual(status, 200)
        self.assertEqual(payload["provider_live_verification"], "pending")

    def test_connector_and_tool_discovery(self):
        status, _, connectors = route_request("GET", "/api/v1/connectors")
        self.assertEqual(status, 200)
        self.assertIn("youtube", {item["key"] for item in connectors["connectors"]})
        self.assertIn("github", {item["key"] for item in connectors["connectors"]})
        status, _, tools = route_request("GET", "/api/v1/tools?q=upload&connector=youtube")
        self.assertEqual(status, 200)
        self.assertIn("youtube_upload", {item["name"] for item in tools["tools"]})

    def test_tool_schema_is_retrievable(self):
        status, _, payload = route_request("GET", "/api/v1/tools/youtube_upload")
        self.assertEqual(status, 200)
        self.assertEqual(payload["name"], "youtube_upload")
        self.assertIn("inputSchema", payload)

    def test_unknown_tool_is_not_found(self):
        status, _, payload = route_request("GET", "/api/v1/tools/no_such_tool")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"], "unknown_tool")

    def test_execute_validates_arguments_before_provider_call(self):
        status, _, payload = route_request(
            "POST", "/api/v1/tools/youtube_upload/execute",
            json.dumps({"arguments": {"unexpected": True}}).encode(),
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"], "invalid_arguments")

    def test_execute_does_not_return_raw_provider_exception_details(self):
        registry = SimpleNamespace(
            execute=lambda *args, **kwargs: (_ for _ in ()).throw(
                RuntimeError("provider echoed a private bearer token")
            )
        )
        with patch("social_bridge.web.server.get_default_registry", return_value=registry):
            status, _, payload = route_request(
                "POST", "/api/v1/tools/sample_tool/execute",
                json.dumps({"arguments": {}}).encode(),
            )
        self.assertEqual(status, 502)
        self.assertNotIn("private bearer token", json.dumps(payload))
        self.assertEqual(payload["error"], "execution_failed")

    def test_rest_execution_audit_uses_supplied_actor_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_DATABASE": temp + "/actor.sqlite3",
            }):
                registry = SimpleNamespace(execute=lambda *args, **kwargs: {"ok": True})
                with patch("social_bridge.web.server.get_default_registry", return_value=registry):
                    status, _, _ = route_request(
                        "POST", "/api/v1/tools/sample_tool/execute",
                        json.dumps({"arguments": {}}).encode(),
                        actor_id="api-key:agent-123",
                    )
                from social_bridge.audit import ExecutionAuditStore
                # The mocked registry intentionally has no audit store; test the forwarding contract directly.
                self.assertEqual(status, 200)
                self.assertEqual(registry.execute.call_args.kwargs["actor_id"], "api-key:agent-123")

    def test_execute_rejects_invalid_json(self):
        status, _, payload = route_request(
            "POST", "/api/v1/tools/youtube_upload/execute", b"{broken",
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"], "invalid_json")

    def test_job_queue_endpoints(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_DATABASE": temp + "/test.sqlite3",
                "SOCIAL_BRIDGE_MASTER_KEY": SecretCipher.generate_key(),
            }):
                connection = ConnectionStore().save(
                    "youtube", "channel-1", '{"access_token":"test"}',
                    scopes=["https://www.googleapis.com/auth/youtube.readonly"],
                )
                status, _, created = route_request(
                    "POST", "/api/v1/jobs",
                    json.dumps({
                        "tool_name": "youtube_status",
                        "arguments": {"connection_id": connection.id},
                        "idempotency_key": "rest-test-1",
                    }).encode(),
                )
                self.assertEqual(status, 202)
                self.assertEqual(created["status"], "queued")
                status, _, listed = route_request("GET", "/api/v1/jobs")
                self.assertEqual(status, 200)
                self.assertIn(created["id"], {job["id"] for job in listed["jobs"]})
                status, _, detail = route_request("GET", "/api/v1/jobs/" + created["id"])
                self.assertEqual(status, 200)
                self.assertEqual(detail["tool_name"], "youtube_status")

    def test_connection_metadata_and_local_revocation(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_DATABASE": temp + "/connections.sqlite3",
                "SOCIAL_BRIDGE_MASTER_KEY": SecretCipher.generate_key(),
            }):
                connection = ConnectionStore().save(
                    "sample", "account-1", "do-not-return-this-token",
                    account_label="Sample Account",
                )
                status, _, response = route_request("GET", "/api/v1/connections")
                self.assertEqual(status, 200)
                self.assertEqual(response["connections"][0]["id"], connection.id)
                self.assertNotIn("credential", json.dumps(response))
                status, _, rejected = route_request(
                    "POST", f"/api/v1/connections/{connection.id}/revoke",
                )
                self.assertEqual(status, 400)
                self.assertEqual(rejected["error"], "approval_required")
                status, _, approval = route_request(
                    "POST", "/api/v1/approvals",
                    json.dumps({
                        "tool_name": "revoke_connection",
                        "arguments": {"connection_id": connection.id},
                        "confirm": True,
                    }).encode(),
                )
                self.assertEqual(status, 201)
                status, _, revoked = route_request(
                    "POST", f"/api/v1/connections/{connection.id}/revoke",
                    json.dumps({"approval_id": approval["approval_id"]}).encode(),
                )
                self.assertEqual(status, 200)
                self.assertEqual(revoked["status"], "locally_revoked")
                status, _, response = route_request("GET", "/api/v1/connections")
                self.assertEqual(response["connections"], [])

    def test_write_job_retry_requires_fresh_approval_id(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_DATABASE": temp + "/retry-write.sqlite3",
                "SOCIAL_BRIDGE_MASTER_KEY": SecretCipher.generate_key(),
            }):
                from social_bridge.jobs import JobQueue
                queue = JobQueue()
                job = queue.enqueue("sample_write", {
                    "value": "approved", "approval_id": "used-token",
                })
                queue.claim_next("worker-test")
                queue.fail(job.id, "worker-test", "provider error")
                status, _, payload = route_request(
                    "POST", f"/api/v1/jobs/{job.id}/retry",
                    json.dumps({
                        "confirm_external_state_checked": True,
                    }).encode(),
                )
                self.assertEqual(status, 409)
                self.assertIn("fresh approval_id", payload["message"])
                status, _, payload = route_request(
                    "POST", f"/api/v1/jobs/{job.id}/retry",
                    json.dumps({
                        "confirm_external_state_checked": True,
                        "approval_id": "fresh-token",
                    }).encode(),
                )
                self.assertEqual(status, 202)
                self.assertEqual(JobQueue().get(job.id).arguments["approval_id"], "fresh-token")

    def test_job_retry_requires_provider_state_confirmation(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_DATABASE": temp + "/retry.sqlite3",
                "SOCIAL_BRIDGE_MASTER_KEY": SecretCipher.generate_key(),
            }):
                from social_bridge.jobs import JobQueue
                queue = JobQueue()
                job = queue.enqueue("youtube_status", {})
                queue.claim_next("worker-test")
                queue.fail(job.id, "worker-test", "temporary provider error")
                status, _, payload = route_request(
                    "POST", f"/api/v1/jobs/{job.id}/retry", b"{}",
                )
                self.assertEqual(status, 400)
                self.assertEqual(payload["error"], "confirmation_required")
                status, _, payload = route_request(
                    "POST", f"/api/v1/jobs/{job.id}/retry",
                    json.dumps({"confirm_external_state_checked": True}).encode(),
                )
                self.assertEqual(status, 202)
                self.assertEqual(payload["status"], "queued")

    def test_job_enqueue_rejects_connection_missing_required_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_DATABASE": temp + "/scope.sqlite3",
                "SOCIAL_BRIDGE_MASTER_KEY": SecretCipher.generate_key(),
            }):
                connection = ConnectionStore().save(
                    "youtube", "channel-1", '{"access_token":"test"}',
                    scopes=["https://www.googleapis.com/auth/youtube.upload"],
                )
                status, _, payload = route_request(
                    "POST", "/api/v1/jobs",
                    json.dumps({
                        "tool_name": "youtube_status",
                        "arguments": {"connection_id": connection.id},
                    }).encode(),
                )
                self.assertEqual(status, 403)
                self.assertEqual(payload["error"], "connection_scope_forbidden")

    def test_approval_endpoint_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_DATABASE": temp + "/approvals.sqlite3",
                "SOCIAL_BRIDGE_MASTER_KEY": SecretCipher.generate_key(),
            }):
                connection = ConnectionStore().save(
                    "youtube", "channel-1", '{"access_token":"test"}',
                    scopes=["https://www.googleapis.com/auth/youtube.upload"],
                )
                arguments = {
                    "connection_id": connection.id,
                    "file_path": "/tmp/video.mp4", "title": "Approved video",
                }
                status, _, payload = route_request(
                    "POST", "/api/v1/approvals",
                    json.dumps({"tool_name": "youtube_upload", "arguments": arguments}).encode(),
                )
                self.assertEqual(status, 400)
                self.assertEqual(payload["error"], "explicit_confirmation_required")
                status, _, payload = route_request(
                    "POST", "/api/v1/approvals",
                    json.dumps({
                        "tool_name": "youtube_upload", "arguments": arguments,
                        "confirm": True, "ttl_seconds": 300,
                    }).encode(),
                )
                self.assertEqual(status, 201)
                self.assertTrue(payload["approval_id"])

    def test_api_key_connection_endpoint_stores_secret_encrypted(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_DATABASE": temp + "/connections.sqlite3",
                "SOCIAL_BRIDGE_MASTER_KEY": SecretCipher.generate_key(),
            }):
                body = json.dumps({
                    "connector": "sample", "account_id": "workspace-1",
                    "api_key": "api-key-secret", "account_label": "Workspace",
                    "scopes": ["read", "write"],
                }).encode()
                status, _, payload = route_request("POST", "/api/v1/connections", body)
                self.assertEqual(status, 201)
                connection = ConnectionStore().list(connector="sample")[0]
                self.assertEqual(connection.id, payload["id"])
                self.assertEqual(ConnectionStore().get_api_key(connection.id), "api-key-secret")
                self.assertNotIn("api-key-secret", json.dumps(payload))

    def test_audit_endpoint_returns_redacted_execution_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_DATABASE": temp + "/audit.sqlite3",
            }):
                from social_bridge.audit import ExecutionAuditStore
                ExecutionAuditStore().record(
                    connector="youtube", tool_name="youtube_status",
                    connection_id="conn-1", status="succeeded",
                    started_at="2026-12-19T00:00:00+00:00", duration_ms=3,
                )
                status, _, payload = route_request("GET", "/api/v1/audit?connector=youtube")
                self.assertEqual(status, 200)
                self.assertEqual(payload["events"][0]["tool_name"], "youtube_status")
                self.assertNotIn("arguments", payload["events"][0])
                self.assertNotIn("result", payload["events"][0])

    def test_oauth_endpoints_reject_non_object_bodies(self):
        for path in (
            "/api/v1/auth/begin",
            "/api/v1/auth/complete",
            "/api/v1/auth/refresh",
        ):
            status, _, payload = route_request("POST", path, b"[]")
            self.assertEqual(status, 400, path)
            self.assertEqual(payload["error"], "invalid_request", path)

    def test_job_endpoint_rejects_bad_request(self):
        status, _, payload = route_request("POST", "/api/v1/jobs", b"{bad")
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"], "invalid_json")

    def test_legacy_routes_are_not_silently_simulated(self):
        for path in (
            "/api/youtube/upload",
            "/api/instagram/reel",
            "/api/ai/save_key",
            "/api/ai/keys",
        ):
            status, _, payload = route_request("POST", path, b"{}")
            self.assertEqual(status, 404, path)
            self.assertEqual(payload["error"], "not_found", path)

    def test_root_is_not_a_fake_dashboard(self):
        status, _, payload = route_request("GET", "/")
        self.assertEqual(status, 404)
        self.assertEqual(payload, "Not Found")


if __name__ == "__main__":
    unittest.main()

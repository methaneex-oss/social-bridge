"""Remote REST binding safety tests."""
import os
import tempfile
import unittest
from unittest.mock import patch

from social_bridge.security.api_keys import APIKeyStore
from social_bridge.web.server import authorize_remote_request, validate_bind_host


class RemoteAPISecurityTests(unittest.TestCase):
    def test_loopback_binding_needs_no_remote_key(self):
        self.assertFalse(validate_bind_host("127.0.0.1"))
        self.assertFalse(validate_bind_host("localhost"))

    def test_loopback_reverse_proxy_opt_in_requires_tls_and_api_key(self):
        with patch.dict(os.environ, {
            "SOCIAL_BRIDGE_ALLOW_REMOTE": "true",
        }, clear=True):
            with self.assertRaisesRegex(ValueError, "TLS"):
                validate_bind_host("127.0.0.1")
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_ALLOW_REMOTE": "true",
                "SOCIAL_BRIDGE_TLS_TERMINATED": "true",
                "SOCIAL_BRIDGE_DATABASE": temp + "/proxy.sqlite3",
            }, clear=True):
                with self.assertRaisesRegex(ValueError, "active API key"):
                    validate_bind_host("127.0.0.1")
                APIKeyStore().create("proxy", ["admin"])
                self.assertTrue(validate_bind_host("127.0.0.1"))

    def test_api_key_scopes_are_enforced_per_endpoint(self):
        with tempfile.TemporaryDirectory() as temp:
            store = APIKeyStore(temp + "/keys.sqlite3")
            read_token, _ = store.create("reader", ["read"])
            execute_token, _ = store.create("executor", ["execute"])
            self.assertEqual(
                authorize_remote_request("Bearer " + read_token, "GET", "/api/v1/tools", store)[0],
                200,
            )
            self.assertEqual(
                authorize_remote_request("Bearer " + read_token, "POST", "/api/v1/tools/x/execute", store)[0],
                403,
            )
            self.assertEqual(
                authorize_remote_request("Bearer " + execute_token, "POST", "/api/v1/tools/x/execute", store)[0],
                200,
            )
            self.assertEqual(
                authorize_remote_request("Bearer invalid", "GET", "/api/v1/tools", store)[0],
                401,
            )

    def test_remote_binding_requires_explicit_opt_in_and_tls(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "ALLOW_REMOTE"):
                validate_bind_host("0.0.0.0")
        with patch.dict(os.environ, {"SOCIAL_BRIDGE_ALLOW_REMOTE": "true"}, clear=True):
            with self.assertRaisesRegex(ValueError, "TLS"):
                validate_bind_host("0.0.0.0")

    def test_remote_binding_requires_an_active_api_key(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_ALLOW_REMOTE": "true",
                "SOCIAL_BRIDGE_TLS_TERMINATED": "true",
                "SOCIAL_BRIDGE_DATABASE": temp + "/api.sqlite3",
            }, clear=True):
                with self.assertRaisesRegex(ValueError, "active API key"):
                    validate_bind_host("0.0.0.0")
                APIKeyStore().create("deployment", ["admin"])
                self.assertTrue(validate_bind_host("0.0.0.0"))


if __name__ == "__main__":
    unittest.main()

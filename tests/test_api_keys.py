"""API key hashing, scope and revocation tests."""
import tempfile
import unittest
from pathlib import Path

from social_bridge.security.api_keys import APIKeyStore
from social_bridge.web.server import authorize_remote_request


class APIKeyStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "api-keys.sqlite3"
        self.store = APIKeyStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_key_is_returned_once_and_only_hash_is_stored(self):
        token, metadata = self.store.create("automation", ["read", "execute"])
        self.assertEqual(self.store.verify(token)["key_id"], metadata["key_id"])
        self.assertIsNone(self.store.verify(token + "wrong"))
        self.assertNotIn(token.encode(), self.path.read_bytes())
        self.assertNotIn("digest", self.store.list()[0])
        self.assertNotIn("salt", self.store.list()[0])

    def test_revoked_key_no_longer_authenticates(self):
        token, metadata = self.store.create("automation", ["read"])
        self.store.revoke(metadata["key_id"])
        self.assertIsNone(self.store.verify(token))
        self.assertEqual(self.store.list(), [])
        self.assertEqual(self.store.list(include_revoked=True)[0]["status"], "revoked")

    def test_expired_key_does_not_authenticate(self):
        token, _ = self.store.create(
            "expired", ["read"], expires_at="2000-01-01T00:00:00+00:00",
        )
        self.assertIsNone(self.store.verify(token))

    def test_zulu_expiry_timestamp_is_normalized(self):
        token, _ = self.store.create(
            "future", ["read"], expires_at="2999-01-01T00:00:00Z",
        )
        self.assertIsNotNone(self.store.verify(token))

    def test_remote_approval_endpoint_requires_admin_scope(self):
        execute_token, _ = self.store.create("executor", ["execute"])
        status, _ = authorize_remote_request(
            "Bearer " + execute_token, "POST", "/api/v1/approvals", self.store,
        )
        self.assertEqual(status, 403)
        admin_token, _ = self.store.create("operator", ["admin"])
        status, _ = authorize_remote_request(
            "Bearer " + admin_token, "POST", "/api/v1/approvals", self.store,
        )
        self.assertEqual(status, 200)

    def test_malformed_and_oversized_tokens_fail_closed(self):
        self.assertIsNone(self.store.verify(None))
        self.assertIsNone(self.store.verify("x" * 10000))
        self.assertIsNone(self.store.verify("sb_live_id_"))

    def test_non_string_labels_and_non_string_scopes_are_rejected(self):
        with self.assertRaises(ValueError):
            self.store.create(None, ["read"])
        with self.assertRaises(ValueError):
            self.store.create("automation", ["read", 7])

    def test_invalid_scopes_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Scopes"):
            self.store.create("bad", ["root"])


if __name__ == "__main__":
    unittest.main()

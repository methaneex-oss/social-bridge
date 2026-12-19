"""Provider adapter credential lookup tests."""
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from social_bridge.bridge_lib import connection_token_data
from social_bridge.connections import ConnectionStore
from social_bridge.security.secrets import SecretCipher


class ConnectionTokenLookupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.key = SecretCipher.generate_key()
        self.env = patch.dict(os.environ, {
            "SOCIAL_BRIDGE_DATABASE": self.temp.name + "/tokens.sqlite3",
            "SOCIAL_BRIDGE_MASTER_KEY": self.key,
        })
        self.env.start()
        self.store = ConnectionStore()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def test_reads_token_from_encrypted_store(self):
        self.store.save("youtube", "channel-1", json.dumps({"access_token": "secret"}))
        self.assertEqual(connection_token_data("youtube")["access_token"], "secret")

    def test_multiple_accounts_require_explicit_selection(self):
        self.store.save("x", "account-1", json.dumps({"access_token": "one"}))
        self.store.save("x", "account-2", json.dumps({"access_token": "two"}))
        with self.assertRaisesRegex(RuntimeError, "Multiple x accounts"):
            connection_token_data("x")

    def test_explicit_connection_id_selects_one_of_multiple_accounts(self):
        self.store.save("youtube", "channel-1", json.dumps({"access_token": "one"}))
        second = self.store.save("youtube", "channel-2", json.dumps({"access_token": "two"}))
        selected = connection_token_data("youtube", connection_id=second.id)
        self.assertEqual(selected["access_token"], "two")

    def test_connection_id_cannot_select_another_connector(self):
        other = self.store.save("x", "account-x", json.dumps({"access_token": "x-token"}))
        with self.assertRaises(KeyError):
            connection_token_data("youtube", connection_id=other.id)

    def test_youtube_adapter_uses_explicit_connection_id(self):
        from social_bridge.platforms.youtube import YouTubePlatform
        platform = YouTubePlatform(connection_id="connection-123")
        with patch("social_bridge.bridge_lib.google_access_token", return_value="selected-token") as lookup:
            self.assertEqual(platform._access_token(), "selected-token")
        lookup.assert_called_once_with("connection-123")

    def test_instagram_meta_info_reads_encrypted_page_token(self):
        from social_bridge.bridge_lib import meta_info
        connection = self.store.save_api_key(
            "instagram", "ig-business-123", "meta-page-token",
            account_label="@creator", scopes=["instagram:basic", "instagram:content_publish"],
        )
        result = meta_info(connection.id)
        self.assertEqual(result["ig_user_id"], "ig-business-123")
        self.assertEqual(result["page_access_token"], "meta-page-token")
        self.assertIsNone(result["page_id"])

    def test_instagram_meta_info_rejects_other_connector_connection(self):
        from social_bridge.bridge_lib import meta_info
        connection = self.store.save_api_key(
            "github", "creator", "github-token", scopes=["github:user:read"],
        )
        with self.assertRaises(PermissionError):
            meta_info(connection.id)

    def test_youtube_legacy_plaintext_token_file_is_not_used(self):
        from social_bridge.bridge_lib import google_access_token
        with patch("social_bridge.bridge_lib.load_json", side_effect=AssertionError("legacy token file accessed")):
            with self.assertRaisesRegex(RuntimeError, "encrypted connection store"):
                google_access_token()

    def test_instagram_legacy_plaintext_token_file_is_not_used(self):
        from social_bridge.bridge_lib import meta_info
        with patch("social_bridge.bridge_lib.load_json", side_effect=AssertionError("legacy token file accessed")):
            with self.assertRaisesRegex(RuntimeError, "encrypted connection store"):
                meta_info()

    def test_no_connection_returns_none_for_legacy_migration_path(self):
        self.assertIsNone(connection_token_data("tiktok"))


if __name__ == "__main__":
    unittest.main()

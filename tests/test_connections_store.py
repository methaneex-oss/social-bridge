"""Security and connection persistence tests."""
import tempfile
import unittest
from pathlib import Path

from social_bridge.connections.store import ConnectionStore
from social_bridge.security.secrets import SecretCipher, SecretConfigurationError


class SecretCipherTests(unittest.TestCase):
    def test_round_trip(self):
        cipher = SecretCipher(SecretCipher.generate_key())
        encrypted = cipher.encrypt("sensitive-token")
        self.assertNotEqual(encrypted, b"sensitive-token")
        self.assertEqual(cipher.decrypt(encrypted), "sensitive-token")

    def test_wrong_key_fails_closed(self):
        first = SecretCipher(SecretCipher.generate_key())
        second = SecretCipher(SecretCipher.generate_key())
        with self.assertRaises(SecretConfigurationError):
            second.decrypt(first.encrypt("token"))


class ConnectionStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "connections.sqlite3"
        self.cipher = SecretCipher(SecretCipher.generate_key())
        self.store = ConnectionStore(self.path, self.cipher)

    def tearDown(self):
        self.temp.cleanup()

    def test_credentials_are_encrypted_and_not_returned_in_metadata(self):
        connection = self.store.save(
            "sample", "acct-1", "secret-token",
            account_label="Example", scopes=["read", "write"],
        )
        listed = self.store.list()
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0].id, connection.id)
        self.assertEqual(listed[0].scopes, ("read", "write"))
        self.assertFalse(hasattr(listed[0], "credential"))
        self.assertEqual(self.store.get_credential(connection.id), "secret-token")
        with self.path.open("rb") as db_file:
            self.assertNotIn(b"secret-token", db_file.read())

    def test_upsert_replaces_credential_for_same_account(self):
        first = self.store.save("sample", "acct-1", "old-token")
        second = self.store.save("sample", "acct-1", "new-token")
        self.assertEqual(first.id, second.id)
        self.assertEqual(self.store.get_credential(second.id), "new-token")
        self.assertEqual(len(self.store.list()), 1)

    def test_revoke_prevents_credential_access(self):
        connection = self.store.save("sample", "acct-1", "secret-token")
        self.store.revoke(connection.id)
        self.assertEqual(self.store.list(), [])
        self.assertEqual(len(self.store.list(include_revoked=True)), 1)
        with self.assertRaises(PermissionError):
            self.store.get_credential(connection.id)

    def test_api_key_connection_is_encrypted_and_typed(self):
        connection = self.store.save_api_key(
            "sample", "acct-api", "provider-secret",
            account_label="API Account", scopes=["read"],
        )
        self.assertEqual(self.store.get_api_key(connection.id), "provider-secret")
        self.assertNotIn(b"provider-secret", self.path.read_bytes())
        with self.assertRaises(ValueError):
            self.store.get_api_key(
                self.store.save("sample", "acct-oauth", '{"access_token":"oauth"}').id
            )

    def test_unknown_connection_fails(self):
        with self.assertRaises(KeyError):
            self.store.get_credential("missing")


if __name__ == "__main__":
    unittest.main()

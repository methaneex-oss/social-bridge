"""OAuth 2.0 PKCE and encrypted token persistence tests."""
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from social_bridge.auth.oauth2 import OAuth2Client, OAuth2Config
from social_bridge.connections import ConnectionStore
from social_bridge.security.secrets import SecretCipher


class OAuth2Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = ConnectionStore(
            Path(self.temp.name) / "oauth.sqlite3",
            SecretCipher(SecretCipher.generate_key()),
        )
        self.config = OAuth2Config(
            connector="sample",
            client_id="client-id",
            authorization_url="https://provider.example/authorize",
            token_url="https://provider.example/token",
            redirect_uri="http://127.0.0.1:8765/callback",
            scopes=("profile.read", "posts.write"),
            client_secret="client-secret",
        )
        self.forms = []

        def fake_post(url, form, headers):
            self.forms.append((url, dict(form), dict(headers)))
            if form["grant_type"] == "authorization_code":
                return {
                    "access_token": "access-one",
                    "refresh_token": "refresh-one",
                    "expires_in": 3600,
                    "scope": "profile.read posts.write",
                }
            return {
                "access_token": "access-two",
                "expires_in": 3600,
            }

        self.client = OAuth2Client(self.config, self.store, post=fake_post)

    def tearDown(self):
        self.temp.cleanup()

    def test_authorization_uses_state_and_pkce_s256(self):
        result = self.client.begin()
        query = parse_qs(urlsplit(result["authorization_url"]).query)
        self.assertEqual(query["state"][0], result["state"])
        self.assertEqual(query["code_challenge_method"][0], "S256")
        self.assertIn("code_challenge", query)

    def test_code_exchange_stores_encrypted_tokens_and_consumes_state(self):
        start = self.client.begin()
        connection = self.client.complete(
            start["state"], "auth-code", "acct-42", account_label="Test Account",
        )
        self.assertEqual(connection.connector, "sample")
        self.assertEqual(connection.account_id, "acct-42")
        self.assertEqual(connection.status, "connected")
        self.assertEqual(self.forms[0][1]["code"], "auth-code")
        self.assertTrue(self.forms[0][1]["code_verifier"])
        with self.assertRaises(KeyError):
            self.client.complete(start["state"], "auth-code", "acct-42")
        self.assertEqual(len(self.store.list()), 1)

    def test_provider_can_require_comma_separated_authorization_scopes(self):
        config = OAuth2Config(
            connector="tiktok", client_id="client-id",
            authorization_url="https://provider.example/authorize",
            token_url="https://provider.example/token",
            redirect_uri="http://127.0.0.1:8765/callback",
            scopes=("user.info.basic", "video.publish"),
            scope_separator="comma",
        )
        client = OAuth2Client(config, self.store, post=lambda *args: {})
        query = parse_qs(urlsplit(client.begin()["authorization_url"]).query)
        self.assertEqual(query["scope"], ["user.info.basic,video.publish"])

    def test_provider_account_identity_is_discovered_after_oauth(self):
        config = OAuth2Config(
            connector="sample", client_id="client-id",
            authorization_url="https://provider.example/authorize",
            token_url="https://provider.example/token",
            redirect_uri="http://127.0.0.1:8765/callback",
            scopes=("profile.read",),
            client_secret="client-secret",
            account_info_url="https://provider.example/me",
            account_id_json_path="data.id",
            account_label_json_path="data.name",
        )
        client = OAuth2Client(
            config, self.store,
            post=lambda *args: {"access_token": "discovery-token", "expires_in": 3600},
            get=lambda url, headers: {
                "data": {"id": "provider-account-9", "name": "Creator Nine"},
            },
        )
        start = client.begin()
        connection = client.complete(start["state"], "callback-code")
        self.assertEqual(connection.account_id, "provider-account-9")
        self.assertEqual(connection.account_label, "Creator Nine")

    def test_missing_identity_discovery_does_not_consume_oauth_state(self):
        start = self.client.begin()
        with self.assertRaisesRegex(ValueError, "account_id is required"):
            self.client.complete(start["state"], "callback-code")
        connection = self.client.complete(start["state"], "callback-code", "manual-account")
        self.assertEqual(connection.account_id, "manual-account")

    def test_refresh_preserves_refresh_token_rotation(self):
        start = self.client.begin()
        connection = self.client.complete(start["state"], "code", "acct-42")
        refreshed = self.client.refresh(connection.id)
        self.assertEqual(refreshed.id, connection.id)
        self.assertEqual(self.forms[-1][1]["grant_type"], "refresh_token")
        import json
        token_data = json.loads(self.store.get_credential(refreshed.id))
        self.assertEqual(token_data["access_token"], "access-two")
        self.assertEqual(token_data["refresh_token"], "refresh-one")

    def test_account_info_http_client_does_not_follow_redirects(self):
        import urllib.error
        from unittest.mock import patch
        error = urllib.error.HTTPError(
            "https://provider.example/me", 302, "Found", {}, None,
        )
        with patch("social_bridge.auth.oauth2._NO_REDIRECT_OPENER.open", side_effect=error) as opener:
            with self.assertRaisesRegex(RuntimeError, "HTTP 302"):
                OAuth2Client._http_get_json(
                    "https://provider.example/me",
                    {"Authorization": "Bearer secret"},
                )
        opener.assert_called_once()

    def test_oauth_http_clients_bound_provider_response_size(self):
        from unittest.mock import patch
        class OversizedResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, limit):
                return b"x" * limit
        with patch("social_bridge.auth.oauth2._NO_REDIRECT_OPENER.open", return_value=OversizedResponse()):
            with self.assertRaisesRegex(RuntimeError, "2 MiB limit"):
                OAuth2Client._http_post(
                    "https://provider.example/token", {}, {},
                )
            with self.assertRaisesRegex(RuntimeError, "2 MiB limit"):
                OAuth2Client._http_get_json(
                    "https://provider.example/me", {},
                )

    def test_oauth_endpoints_reject_userinfo_and_fragments(self):
        with self.assertRaisesRegex(ValueError, "authorization_url"):
            OAuth2Config(
                connector="sample", client_id="id",
                authorization_url="https://user:pass@example.com/auth#fragment",
                token_url="https://provider.example/token",
                redirect_uri="http://localhost/callback", scopes=(),
            )
        with self.assertRaisesRegex(ValueError, "redirect_uri"):
            OAuth2Config(
                connector="sample", client_id="id",
                authorization_url="https://provider.example/auth",
                token_url="https://provider.example/token",
                redirect_uri="https://user:pass@example.com/callback",
                scopes=(),
            )

    def test_invalid_oauth_inputs_are_rejected_before_state_lookup(self):
        invalid_inputs = (
            (None, "code", "account"),
            (7, "code", "account"),
            ("", "code", "account"),
            ("state", 7, "account"),
            ("state", "code", None),
        )
        for state, code, account_id in invalid_inputs:
            with self.assertRaises(ValueError):
                self.client.complete(state, code, account_id)
        with self.assertRaises(ValueError):
            OAuth2Config.from_environment("../youtube")

    def test_connector_mismatch_is_rejected(self):
        start = self.client.begin()
        other = OAuth2Client(
            OAuth2Config(
                connector="other", client_id="id",
                authorization_url="https://other.example/auth",
                token_url="https://other.example/token",
                redirect_uri="http://localhost/callback", scopes=(),
            ),
            self.store, post=lambda *args: {},
        )
        with self.assertRaises(PermissionError):
            other.complete(start["state"], "code", "account")


if __name__ == "__main__":
    unittest.main()

"""GitHub connector contract tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from social_bridge.integrations.github_connector import (
    github_request, register_github_connector,
)
from social_bridge.integrations.registry import IntegrationRegistry
from social_bridge.connections import ConnectionStore
from social_bridge.security.secrets import SecretCipher


class GitHubConnectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.connections = ConnectionStore(
            Path(self.temp.name) / "github.sqlite3",
            SecretCipher(SecretCipher.generate_key()),
        )
        self.connection = self.connections.save_api_key(
            "github", "creator-account", "test-token",
            scopes=["github:user:read", "github:repo:read"],
        )
        self.registry = IntegrationRegistry(connection_store=self.connections)
        register_github_connector(self.registry)

    def tearDown(self):
        self.temp.cleanup()

    def test_manifest_declares_api_key_authentication(self):
        manifest = self.registry.connector("github")
        self.assertIn("api_key", manifest.auth_methods)
        self.assertIn("github_get_authenticated_user", [tool.name for tool in manifest.tools])

    def test_authenticated_user_uses_selected_connection(self):
        with patch(
            "social_bridge.integrations.github_connector.github_request",
            return_value={
                "id": 7, "login": "creator", "name": "Creator",
                "html_url": "https://github.com/creator",
            },
        ) as request:
            result = self.registry.execute(
                "github_get_authenticated_user", {"connection_id": self.connection.id},
            )
        request.assert_called_once_with(self.connection.id, "GET", "/user")
        self.assertEqual(result["login"], "creator")

    def test_list_repositories_uses_selected_connection(self):
        with patch(
            "social_bridge.integrations.github_connector.github_request",
            return_value=[{
                "id": 12, "name": "repo", "full_name": "creator/repo",
                "private": True, "html_url": "https://github.com/creator/repo",
                "description": "A repository",
            }],
        ) as request:
            result = self.registry.execute(
                "github_list_repositories",
                {"connection_id": self.connection.id, "per_page": 25},
            )
        self.assertEqual(request.call_args.args[:3], (
            self.connection.id, "GET", "/user/repos?per_page=25&sort=updated&visibility=all",
        ))
        self.assertEqual(result[0]["full_name"], "creator/repo")

    def test_http_request_uses_encrypted_connection_credential(self):
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, size=-1):
                return json.dumps({"login": "creator"}).encode()
        with patch("social_bridge.integrations.github_connector.ConnectionStore.get_api_key", return_value="stored-secret"), \
             patch("social_bridge.integrations.github_connector._NO_REDIRECT_OPENER.open", return_value=Response()) as open_request:
            result = github_request("connection-1", "GET", "/user")
        request = open_request.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer stored-secret")
        self.assertEqual(result["login"], "creator")

    def test_github_tools_require_connection_id(self):
        with self.assertRaisesRegex(ValueError, "connection_id is required"):
            self.registry.execute("github_get_authenticated_user", {})


if __name__ == "__main__":
    unittest.main()

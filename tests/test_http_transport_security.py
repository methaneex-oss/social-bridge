"""Security tests for the curl-backed provider transport."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from social_bridge import bridge_lib


class CurlTransportSecurityTests(unittest.TestCase):
    def test_authorization_header_is_not_passed_in_process_arguments(self):
        secret = "Bearer extremely-sensitive-token"
        observed = {}

        def fake_run(command, **kwargs):
            observed["command"] = command
            config_index = command.index("--config") + 1
            observed["config"] = Path(command[config_index]).read_text()
            return subprocess.CompletedProcess(command, 0, stdout="200", stderr="")

        with patch("subprocess.run", side_effect=fake_run):
            status, _, _ = bridge_lib.http(
                "GET", "https://api.example.test/resource",
                headers={"Authorization": secret},
            )

        self.assertEqual(status, 200)
        self.assertNotIn(secret, " ".join(observed["command"]))
        self.assertIn(secret, observed["config"])

    def test_plaintext_provider_urls_are_rejected_before_curl(self):
        with patch("subprocess.run") as run:
            with self.assertRaisesRegex(ValueError, "require an absolute HTTPS URL"):
                bridge_lib.http("GET", "http://api.example.test/resource")
        run.assert_not_called()

    def test_provider_error_body_is_not_exposed_in_exception(self):
        secret = "response-body-private-token"

        def fake_run(command, **kwargs):
            output_path = command[command.index("-o") + 1]
            Path(output_path).write_text(secret)
            return subprocess.CompletedProcess(command, 0, stdout="403", stderr="")

        with patch("subprocess.run", side_effect=fake_run):
            with self.assertRaises(RuntimeError) as raised:
                bridge_lib.http(
                    "GET", "https://api.example.test/private",
                    headers={"Authorization": "Bearer request-token"},
                )

        self.assertNotIn(secret, str(raised.exception))
        self.assertIn("HTTP 403", str(raised.exception))


if __name__ == "__main__":
    unittest.main()

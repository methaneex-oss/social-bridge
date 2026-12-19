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

    def test_signed_upload_urls_are_not_passed_in_process_arguments(self):
        signed_url = "https://upload.example.test/session?upload_id=private-capability"
        observed = {}
        def fake_run(command, **kwargs):
            observed["command"] = command
            observed["config"] = Path(command[command.index("--config") + 1]).read_text()
            return subprocess.CompletedProcess(command, 0, stdout="200", stderr="")
        with patch("subprocess.run", side_effect=fake_run):
            bridge_lib.http("PUT", signed_url, data=b"video")
        self.assertNotIn("private-capability", " ".join(observed["command"]))
        self.assertIn("private-capability", observed["config"])

    def test_multipart_credentials_and_signed_urls_are_not_in_process_arguments(self):
        signed_url = "https://upload.example.test/chunk?signature=private-signature"
        observed = {}
        def fake_run(command, **kwargs):
            observed["command"] = command
            observed["config"] = Path(command[command.index("--config") + 1]).read_text()
            return subprocess.CompletedProcess(command, 0, stdout="204", stderr="")
        with patch("subprocess.run", side_effect=fake_run):
            bridge_lib.http_multipart(
                "POST", signed_url,
                fields={"segment_index": "0"},
                files={"media": ("chunk.bin", b"payload", "application/octet-stream")},
                headers={"Authorization": "Bearer multipart-secret"},
            )
        arguments = " ".join(observed["command"])
        self.assertNotIn("private-signature", arguments)
        self.assertNotIn("multipart-secret", arguments)
        self.assertIn("private-signature", observed["config"])
        self.assertIn("multipart-secret", observed["config"])
        self.assertNotIn("segment_index=0", arguments)

    def test_plaintext_provider_urls_are_rejected_before_curl(self):
        with patch("subprocess.run") as run:
            with self.assertRaisesRegex(ValueError, "require an absolute HTTPS URL"):
                bridge_lib.http("GET", "http://api.example.test/resource")
        run.assert_not_called()

    def test_provider_error_body_is_not_exposed_in_exception(self):
        secret = "response-body-private-token"

        def fake_run(command, **kwargs):
            config_path = command[command.index("--config") + 1]
            config = Path(config_path).read_text()
            output_path = config.split('output = "', 1)[1].split('"', 1)[0]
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

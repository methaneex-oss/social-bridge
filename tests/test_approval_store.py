"""One-time, exact-argument approval token tests."""
import tempfile
import unittest
from pathlib import Path

from social_bridge.approvals import ApprovalStore


class ApprovalStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "approvals.sqlite3"
        self.store = ApprovalStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_approval_is_bound_to_exact_tool_and_arguments_and_consumed_once(self):
        arguments = {"connection_id": "conn-1", "text": "approved text"}
        token = self.store.create("x", "x_create_post", arguments)
        with self.assertRaisesRegex(PermissionError, "does not match"):
            self.store.consume(token, "x", "x_create_post", {
                "connection_id": "conn-1", "text": "different text",
            })
        self.store.consume(token, "x", "x_create_post", arguments)
        with self.assertRaisesRegex(PermissionError, "unknown, expired, or already used"):
            self.store.consume(token, "x", "x_create_post", arguments)

    def test_approval_token_cannot_be_reused_for_another_tool_or_connector(self):
        arguments = {"connection_id": "conn-1"}
        token = self.store.create("youtube", "youtube_upload", arguments)
        with self.assertRaisesRegex(PermissionError, "does not match"):
            self.store.consume(token, "github", "youtube_upload", arguments)
        self.store.consume(token, "youtube", "youtube_upload", arguments)

    def test_invalid_ttl_is_rejected(self):
        with self.assertRaises(ValueError):
            self.store.create("x", "x_create_post", {}, ttl_seconds=10)
        with self.assertRaises(ValueError):
            self.store.create("x", "x_create_post", {}, ttl_seconds=True)


if __name__ == "__main__":
    unittest.main()

"""TikTok Content Posting API v2 contract tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from social_bridge.platforms.tiktok import TikTokPlatform, TikTokError


def platform():
    instance = object.__new__(TikTokPlatform)
    instance.access_token = "token"
    instance.base_url = "https://open.tiktokapis.com/v2"
    return instance


class TikTokConnectorTests(unittest.TestCase):
    def test_plaintext_legacy_token_file_is_not_used(self):
        with patch("social_bridge.bridge_lib.connection_token_data", return_value=None), \
             patch("social_bridge.bridge_lib.load_json", side_effect=AssertionError("legacy token file accessed")):
            with self.assertRaisesRegex(RuntimeError, "not connected"):
                TikTokPlatform()

    def test_direct_post_uses_creator_options_upload_and_status_confirmation(self):
        instance = platform()
        calls = []

        def api(method, endpoint, params=None, data=None, headers=None):
            calls.append((method, endpoint, data))
            if endpoint == "/post/publish/creator_info/query/":
                return {"data": {
                    "privacy_level_options": ["PUBLIC_TO_EVERYONE"],
                    "comment_disabled": False,
                    "duet_disabled": False,
                    "stitch_disabled": False,
                }, "error": {"code": "ok"}}
            if endpoint == "/post/publish/video/init/":
                return {"data": {
                    "publish_id": "publish-1",
                    "upload_url": "https://open-upload.tiktokapis.com/video/?upload_id=1",
                }, "error": {"code": "ok"}}
            if endpoint == "/post/publish/status/fetch/":
                return {"data": {"status": "PUBLISH_COMPLETE"}, "error": {"code": "ok"}}
            raise AssertionError(endpoint)

        instance._api_request = api
        with tempfile.TemporaryDirectory() as temp:
            file_path = Path(temp) / "clip.mp4"
            file_path.write_bytes(b"video-data")
            with patch("social_bridge.platforms.tiktok.http", return_value=(201, {}, b"")) as upload:
                result = instance.upload_video(
                    str(file_path), "caption", "PUBLIC_TO_EVERYONE",
                    user_confirmed=True, poll_attempts=1,
                )
        self.assertEqual(result["publish_id"], "publish-1")
        self.assertTrue(result["published"])
        self.assertEqual(result["status"], "PUBLISH_COMPLETE")
        self.assertEqual(upload.call_args.args[0], "PUT")
        self.assertIn("Content-Range", upload.call_args.kwargs["headers"])
        self.assertTrue(any(endpoint == "/post/publish/status/fetch/" for _, endpoint, _ in calls))

    def test_direct_post_requires_explicit_user_confirmation(self):
        instance = platform()
        with self.assertRaises(PermissionError):
            instance.upload_video("missing.mp4", "caption", "PUBLIC_TO_EVERYONE", False)

    def test_privacy_level_must_be_returned_by_creator_info(self):
        instance = platform()
        instance.get_creator_info = lambda: {"privacy_level_options": ["SELF_ONLY"]}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "clip.mp4"
            path.write_bytes(b"video")
            with self.assertRaisesRegex(ValueError, "not available"):
                instance.upload_video(
                    str(path), "caption", "PUBLIC_TO_EVERYONE",
                    user_confirmed=True,
                )

    def test_unexpected_upload_host_is_rejected(self):
        instance = platform()
        instance.get_creator_info = lambda: {
            "privacy_level_options": ["SELF_ONLY"],
            "comment_disabled": False, "duet_disabled": False, "stitch_disabled": False,
        }
        instance._api_request = lambda *args, **kwargs: {
            "data": {"publish_id": "p1", "upload_url": "https://evil.example/upload"}
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "clip.mp4"
            path.write_bytes(b"video")
            with self.assertRaisesRegex(TikTokError, "unexpected upload URL"):
                instance.upload_video(str(path), "", "SELF_ONLY", True)

    def test_pending_status_is_not_reported_as_published(self):
        instance = platform()
        instance.get_creator_info = lambda: {
            "privacy_level_options": ["SELF_ONLY"],
            "comment_disabled": False, "duet_disabled": False, "stitch_disabled": False,
        }
        instance._api_request = lambda method, endpoint, params=None, data=None, headers=None: (
            {"data": {"publish_id": "p1", "upload_url": "https://open-upload.tiktokapis.com/video"}}
            if endpoint.endswith("/video/init/") else {"data": {"status": "PROCESSING_UPLOAD"}}
        )
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "clip.mp4"
            path.write_bytes(b"video")
            with patch("social_bridge.platforms.tiktok.http", return_value=(201, {}, b"")):
                result = instance.upload_video(
                    str(path), "", "SELF_ONLY", True, poll_attempts=1,
                )
        self.assertFalse(result["published"])
        self.assertEqual(result["status"], "PROCESSING_UPLOAD")

    def test_api_success_error_object_code_ok_is_not_treated_as_failure(self):
        instance = platform()
        payload = json.dumps({"data": {}, "error": {"code": "ok", "message": ""}}).encode()
        with patch("social_bridge.platforms.tiktok.http", return_value=(200, {}, payload)):
            result = instance._api_request("POST", "/test", data={})
        self.assertEqual(result["error"]["code"], "ok")


if __name__ == "__main__":
    unittest.main()

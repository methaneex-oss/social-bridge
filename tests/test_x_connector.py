"""X API v2 media and post contract tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from social_bridge.platforms.x import XPlatform, XError


def platform():
    return XPlatform(access_token="user-access-token")


class XConnectorTests(unittest.TestCase):
    def test_plaintext_legacy_token_file_is_not_used(self):
        with patch("social_bridge.bridge_lib.connection_token_data", return_value=None), \
             patch("social_bridge.bridge_lib.load_json", side_effect=AssertionError("legacy token file accessed")):
            with self.assertRaisesRegex(RuntimeError, "access token is missing"):
                XPlatform()

    def test_media_upload_uses_v2_init_append_finalize(self):
        instance = platform()
        calls = []

        def api(method, endpoint, params=None, data=None, headers=None):
            calls.append((method, endpoint, params, data))
            if endpoint == "/media/upload/initialize":
                return {"data": {"id": "media-1"}}
            if endpoint == "/media/upload/media-1/finalize":
                return {"data": {"processing_info": {"state": "succeeded"}}}
            raise AssertionError(endpoint)

        instance._api_request = api
        with tempfile.TemporaryDirectory() as temp:
            file_path = Path(temp) / "image.png"
            file_path.write_bytes(b"image-bytes")
            with patch.object(instance, "_upload_append") as append:
                media_id = instance.upload_media(str(file_path))
        self.assertEqual(media_id, "media-1")
        self.assertEqual(append.call_count, 1)
        self.assertEqual(calls[0][1], "/media/upload/initialize")
        self.assertEqual(calls[0][3]["media_category"], "tweet_image")
        self.assertEqual(calls[1][1], "/media/upload/media-1/finalize")

    def test_media_append_uses_multipart_and_bearer_auth(self):
        instance = platform()
        with patch("social_bridge.platforms.x.http_multipart", return_value=(204, {}, b"")) as upload:
            instance._upload_append("media-1", 2, b"chunk-data", "video/mp4")
        self.assertEqual(upload.call_args.args[0], "POST")
        self.assertEqual(upload.call_args.kwargs["fields"], {"segment_index": "2"})
        self.assertEqual(upload.call_args.kwargs["files"]["media"][1], b"chunk-data")
        self.assertEqual(
            upload.call_args.kwargs["headers"]["Authorization"],
            "Bearer user-access-token",
        )

    def test_video_processing_failure_is_not_reported_as_uploaded(self):
        instance = platform()
        instance._api_request = lambda method, endpoint, params=None, data=None, headers=None: (
            {"data": {"id": "media-2"}}
            if endpoint == "/media/upload/initialize"
            else {"data": {"processing_info": {"state": "failed"}}}
        )
        with tempfile.TemporaryDirectory() as temp:
            file_path = Path(temp) / "video.mp4"
            file_path.write_bytes(b"video-bytes")
            with patch.object(instance, "_upload_append"):
                with self.assertRaisesRegex(XError, "processing failed"):
                    instance.upload_media(str(file_path))

    def test_create_post_returns_real_id_and_no_fake_url(self):
        instance = platform()
        instance._api_request = lambda *args, **kwargs: {"data": {"id": "post-123", "text": "hello"}}
        result = instance.create_post("hello")
        self.assertEqual(result["post_id"], "post-123")
        self.assertIsNone(result["url"])

    def test_create_post_rejects_unconfirmed_success(self):
        instance = platform()
        instance._api_request = lambda *args, **kwargs: {"data": {}}
        with self.assertRaisesRegex(XError, "did not confirm"):
            instance.create_post("hello")

    def test_bridge_status_verifies_authenticated_user(self):
        instance = platform()
        instance._api_request = lambda *args, **kwargs: {
            "data": {"id": "user-1", "username": "creator", "name": "Creator"},
        }
        result = instance.bridge_status()
        self.assertTrue(result["provider_verified"])
        self.assertEqual(result["username"], "creator")


if __name__ == "__main__":
    unittest.main()

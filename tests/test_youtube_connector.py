"""YouTube Data API resumable upload contract tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from social_bridge.platforms.youtube import YouTubePlatform, YouTubeError


class YouTubeConnectorTests(unittest.TestCase):
    def setUp(self):
        self.platform = YouTubePlatform()
        self.platform._access_token = lambda: "access-token"

    def test_resumable_upload_uses_http_status_and_resumes_from_acknowledged_range(self):
        calls = []

        def fake_http(method, url, data=None, headers=None, **kwargs):
            calls.append((method, url, data, dict(headers or {})))
            if method == "POST":
                return 200, {"Location": "https://www.googleapis.com/upload/session"}, b""
            if len([item for item in calls if item[0] == "PUT"]) == 1:
                return 308, {"Range": "bytes=0-4"}, b""
            return 201, {}, json.dumps({
                "id": "video-1", "status": {"privacyStatus": "private"},
            }).encode()

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "clip.mp4"
            path.write_bytes(b"0123456789")
            with patch("social_bridge.platforms.youtube.http", side_effect=fake_http):
                result = self.platform.upload_video(
                    str(path), "title", made_for_kids=True,
                )
        self.assertEqual(result["videoId"], "video-1")
        put_calls = [item for item in calls if item[0] == "PUT"]
        self.assertEqual(put_calls[0][3]["Content-Range"], "bytes 0-9/10")
        self.assertEqual(put_calls[1][3]["Content-Range"], "bytes 5-9/10")
        metadata = json.loads(calls[0][2])
        self.assertTrue(metadata["status"]["selfDeclaredMadeForKids"])
        self.assertNotIn("madeForKids", metadata["status"])

    def test_missing_resumable_session_url_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "clip.mp4"
            path.write_bytes(b"video")
            with patch("social_bridge.platforms.youtube.http", return_value=(200, {}, b"")):
                with self.assertRaisesRegex(YouTubeError, "No upload URL"):
                    self.platform.upload_video(str(path), "title")

    def test_my_videos_requests_content_details(self):
        responses = [
            {"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "uploads-1"}}}]},
            {"items": [{
                "snippet": {"title": "A video", "publishedAt": "2026-12-01"},
                "contentDetails": {"videoId": "video-1"},
            }]},
        ]
        with patch("social_bridge.platforms.youtube.http", side_effect=[
            (200, {}, json.dumps(responses[0]).encode()),
            (200, {}, json.dumps(responses[1]).encode()),
        ]) as request:
            result = self.platform.my_videos()
        self.assertEqual(result["videos"][0]["video_id"], "video-1")
        self.assertIn("part=snippet%2CcontentDetails", request.call_args_list[1].args[1])

    def test_thumbnail_requires_provider_confirmation(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "thumbnail.jpg"
            path.write_bytes(b"image")
            with patch("social_bridge.platforms.youtube.http", return_value=(200, {}, b"{}")):
                with self.assertRaisesRegex(YouTubeError, "did not confirm thumbnail"):
                    self.platform.set_thumbnail("video-1", str(path))

    def test_thumbnail_returns_confirmed_provider_items(self):
        payload = json.dumps({"items": [{"videoId": "video-1"}]}).encode()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "thumbnail.jpg"
            path.write_bytes(b"image")
            with patch("social_bridge.platforms.youtube.http", return_value=(200, {}, payload)):
                result = self.platform.set_thumbnail("video-1", str(path))
        self.assertTrue(result["ok"])
        self.assertEqual(result["response"]["items"][0]["videoId"], "video-1")

    def test_bridge_status_requires_a_real_channel_response(self):
        with patch("social_bridge.platforms.youtube.http", return_value=(
            200, {}, json.dumps({"items": [{"snippet": {"title": "Channel"}}]}).encode(),
        )):
            status = self.platform.bridge_status()
            self.assertEqual(status["youtube_channel"], "Channel")
            self.assertTrue(status["provider_verified"])


if __name__ == "__main__":
    unittest.main()

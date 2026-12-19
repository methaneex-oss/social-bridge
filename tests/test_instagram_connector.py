"""Instagram adapter tests for truthful publish and unsupported capability behavior."""
import unittest
from unittest.mock import patch

from social_bridge.platforms.instagram import InstagramPlatform, InstagramError


def platform():
    instance = object.__new__(InstagramPlatform)
    instance.ig_user_id = "ig-user-1"
    instance.page_access_token = "page-token"
    instance.page_id = "page-1"
    return instance


class InstagramConnectorTests(unittest.TestCase):
    def test_reel_returns_published_media_id_and_real_permalink(self):
        instance = platform()
        calls = []

        def api(method, endpoint, params=None, data=None, headers=None):
            calls.append((method, endpoint, params, data))
            if method == "POST" and endpoint == "ig-user-1/media":
                return {"id": "container-1"}
            if method == "GET" and endpoint == "container-1":
                return {"status_code": "FINISHED"}
            if method == "POST" and endpoint == "ig-user-1/media_publish":
                return {"id": "published-1"}
            if method == "GET" and endpoint == "published-1":
                return {"permalink": "https://www.instagram.com/reel/real-shortcode/"}
            raise AssertionError((method, endpoint))

        instance._api_request = api
        with patch("social_bridge.platforms.instagram.time.sleep"):
            result = instance.publish_reel("https://cdn.example/video.mp4", "caption")
        self.assertEqual(result["media_id"], "published-1")
        self.assertEqual(result["container_id"], "container-1")
        self.assertEqual(result["permalink"], "https://www.instagram.com/reel/real-shortcode/")

    def test_image_does_not_invent_permalink(self):
        instance = platform()

        def api(method, endpoint, params=None, data=None, headers=None):
            if method == "POST" and endpoint == "ig-user-1/media":
                return {"id": "container-2"}
            if method == "GET" and endpoint == "container-2":
                return {"status_code": "FINISHED"}
            if method == "POST" and endpoint == "ig-user-1/media_publish":
                return {"id": "published-2"}
            if method == "GET" and endpoint == "published-2":
                raise InstagramError("permalink permission unavailable")
            raise AssertionError((method, endpoint))

        instance._api_request = api
        with patch("social_bridge.platforms.instagram.time.sleep"):
            result = instance.publish_image_post("https://cdn.example/image.jpg")
        self.assertEqual(result["media_id"], "published-2")
        self.assertIsNone(result["permalink"])

    def test_unfinished_container_is_not_published(self):
        instance = platform()
        with patch.object(instance, "_api_request", return_value={"status_code": "IN_PROGRESS"}) as api:
            with patch("social_bridge.platforms.instagram.time.sleep"):
                with self.assertRaises(TimeoutError):
                    instance._wait_for_container("container-3", attempts=2, interval=0)
        self.assertEqual(api.call_count, 2)

    def test_reply_uses_comment_replies_edge(self):
        instance = platform()
        with patch.object(instance, "_api_request", return_value={"id": "reply-1"}) as api:
            result = instance.reply_to_comment("comment-1", "Thanks")
        self.assertEqual(result["reply_id"], "reply-1")
        self.assertEqual(api.call_args.args[1], "comment-1/replies")
        self.assertEqual(api.call_args.kwargs["data"], {"message": "Thanks"})

    def test_reply_requires_provider_confirmation_id(self):
        instance = platform()
        instance._api_request = lambda *args, **kwargs: {}
        with self.assertRaisesRegex(InstagramError, "did not confirm comment reply"):
            instance.reply_to_comment("comment-1", "Thanks")

    def test_direct_message_requires_provider_confirmation_id(self):
        instance = platform()
        instance._api_request = lambda *args, **kwargs: {}
        with self.assertRaisesRegex(InstagramError, "did not confirm direct-message"):
            instance.send_dm("recipient-1", "Hello")

    def test_follow_status_is_explicitly_unsupported(self):
        with self.assertRaises(NotImplementedError):
            platform()._is_user_following_target("user-1", "target-1")

    def test_missing_meta_connection_fails_clearly(self):
        with patch("social_bridge.platforms.instagram.meta_info", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "not configured"):
                InstagramPlatform()


if __name__ == "__main__":
    unittest.main()

"""Instagram (Meta Graph API) platform connector for Social Bridge.

Uses Meta Graph API v21.0+ for publishing Reels and Posts.
Compatible with Creator/Business Instagram accounts linked to Facebook Pages.
"""

import json
import logging
import time
from pathlib import Path
from typing import Optional, Dict, Any, List

from social_bridge.bridge_lib import http, meta_info, META_GRAPH

log = logging.getLogger(__name__)


class InstagramError(RuntimeError):
    """Raised when Meta Graph API returns an error."""
    pass


class InstagramPlatform:
    """Meta Graph API platform connector for Instagram."""

    GRAPH_VERSION = "v21.0"

    def __init__(self):
        meta = meta_info()
        self.ig_user_id = meta.get("ig_user_id")
        self.page_access_token = meta.get("page_access_token")
        self.page_id = meta.get("page_id")

    def _api_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        data: Optional[Dict] = None,
        headers: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Make an authenticated request to the Meta Graph API."""
        if headers is None:
            headers = {}

        headers["Authorization"] = f"Bearer {self.page_access_token}"

        if params:
            import urllib.parse
            endpoint = f"{endpoint}?{urllib.parse.urlencode(params)}"

        url = f"{META_GRAPH}/{endpoint}"

        if method.upper() == "GET":
            _, _, body = http("GET", url, headers=headers)
        elif method.upper() == "POST":
            _, _, body = http("POST", url, data=data, headers=headers, form=True)
        elif method.upper() == "DELETE":
            _, _, body = http("DELETE", url, headers=headers)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")

        try:
            response = json.loads(body)
        except (json.JSONDecodeError, TypeError):
            raise InstagramError(f"Invalid JSON response: {body[:200]}")

        if "error" in response:
            error_msg = response["error"].get("message", "Unknown error")
            error_code = response["error"].get("code", "unknown")
            raise InstagramError(f"Instagram API {error_code}: {error_msg}")

        return response

    def publish_reel(
        self,
        video_url: str,
        caption: str = "",
        share_to_feed: bool = True,
        thumb_offset_ms: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Publish a Reel to Instagram via the Graph API.

        Args:
            video_url: Public URL to the video (MP4).
            caption: Reel caption.
            share_to_feed: Whether to also share to Facebook Feed.
            thumb_offset_ms: Optional thumbnail offset in milliseconds.

        Returns:
            Dict with media_id, permalink, and other metadata.
        """
        payload: Dict[str, Any] = {
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "share_to_feed": str(share_to_feed).lower(),
        }

        if thumb_offset_ms is not None:
            payload["thumb_offset"] = str(int(thumb_offset_ms))

        response = self._api_request(
            "POST",
            f"{self.ig_user_id}/media",
            data=payload,
        )

        media_id = response.get("id")
        if not media_id:
            raise InstagramError(f"Failed to create reel: {response}")

        # Poll for processing completion
        for attempt in range(60):  # ~5 minutes max
            time.sleep(5)
            status_response = self._api_request(
                "GET",
                f"{media_id}",
                params={"fields": "status_code,status"},
            )
            status_code = status_response.get("status_code")
            if status_code == "FINISHED":
                break
            if status_code in ("ERROR", "EXPIRED"):
                raise InstagramError(f"Instagram processing failed: {status_response}")

        # Publish the reel
        publish_response = self._api_request(
            "POST",
            f"{self.ig_user_id}/media_publish",
            data={"creation_id": media_id},
        )

        permalink = publish_response.get("permalink", "")
        if not permalink:
            # Build from media_id
            permalink = f"https://www.instagram.com/reel/{media_id}/"

        return {
            "media_id": media_id,
            "permalink": permalink,
            "status_code": "FINISHED",
        }

    def publish_image_post(
        self,
        image_url: str,
        caption: str = "",
        share_to_feed: bool = True,
    ) -> Dict[str, Any]:
        """Publish a static image post to Instagram.

        Args:
            image_url: Public URL to the image.
            caption: Post caption.
            share_to_feed: Whether to share to Facebook Feed.

        Returns:
            Dict with media_id and permalink.
        """
        payload: Dict[str, Any] = {
            "media_type": "IMAGE",
            "image_url": image_url,
            "caption": caption,
            "share_to_feed": str(share_to_feed).lower(),
        }

        response = self._api_request(
            "POST",
            f"{self.ig_user_id}/media",
            data=payload,
        )

        media_id = response.get("id")
        if not media_id:
            raise InstagramError(f"Failed to create image post: {response}")

        # Poll and publish (same pattern as reel)
        for attempt in range(60):
            time.sleep(5)
            status_response = self._api_request(
                "GET",
                f"{media_id}",
                params={"fields": "status_code,status"},
            )
            status_code = status_response.get("status_code")
            if status_code == "FINISHED":
                break
            if status_code in ("ERROR", "EXPIRED"):
                raise InstagramError(f"Instagram processing failed: {status_response}")

        publish_response = self._api_request(
            "POST",
            f"{self.ig_user_id}/media_publish",
            data={"creation_id": media_id},
        )

        permalink = publish_response.get("permalink", f"https://www.instagram.com/reel/{media_id}/")

        return {
            "media_id": media_id,
            "permalink": permalink,
            "status_code": "FINISHED",
        }

    def get_media_status(self, media_id: str) -> Dict[str, Any]:
        """Check the status of a published media object.

        Args:
            media_id: The Instagram media ID.

        Returns:
            Dict with status_code, status, and other metadata.
        """
        return self._api_request(
            "GET",
            f"{media_id}",
            params={"fields": "status_code,status,code,error_message"},
        )

    def _is_user_following_target(self, user_id: str, target_user_id: str) -> bool:
        """Check if an Instagram user follows a target user/account.

        Uses the Meta Graph API to check the user's following list.
        This is best-effort and may be rate-limited or fail if permissions
        are insufficient.

        Args:
            user_id: The Instagram user ID to check.
            target_user_id: The Instagram user ID of the target account.

        Returns:
            True if the user appears to follow the target, False otherwise.
        """
        try:
            # Check the user's following list for the target
            # Graph API: /{user-id}/follows
            response = self._api_request(
                "GET",
                f"{user_id}/follows",
                params={"limit": 100},
            )
            followers_list = response.get("data", [])
            following_ids = {str(f.get("id", "")) for f in followers_list if f.get("id")}
            return target_user_id in following_ids
        except Exception as e:
            log.debug(f"Could not check follow status: {e}")
            # Best-effort: if we can't determine, return False
            # (automation will fall back to asking user to follow)
            return False

    def get_recent_media(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent media posted by the connected Instagram account.

        Args:
            limit: Maximum number of media items to return.

        Returns:
            List of media dicts with id, caption, media_url, timestamp, permalink.
        """
        response = self._api_request(
            "GET",
            f"{self.ig_user_id}/media",
            params={
                "fields": "id,caption,media_url,permalink,timestamp",
                "limit": limit,
            },
        )
        return response.get("data", [])

    def get_comments(
        self,
        media_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get comments on a media object.

        Args:
            media_id: The Instagram media ID.
            limit: Maximum number of comments to return.

        Returns:
            List of comment dicts with id, text, username, user_id, timestamp, like_count.
        """
        response = self._api_request(
            "GET",
            f"{media_id}/comments",
            params={
                "fields": "id,text,username,from,timestamp,like_count",
                "limit": limit,
            },
        )
        comments = response.get("data", [])
        normalized = []
        for c in comments:
            user = c.get("from", {})
            normalized.append({
                "id": c.get("id"),
                "text": c.get("text", ""),
                "username": c.get("username", user.get("username", "unknown")),
                "user_id": user.get("id", ""),
                "timestamp": c.get("timestamp", ""),
                "like_count": c.get("like_count", 0),
            })
        return normalized

    def reply_to_comment(self, comment_id: str, message: str) -> Dict[str, Any]:
        """Reply to an Instagram comment.

        Args:
            comment_id: The comment ID to reply to.
            message: Reply text.

        Returns:
            Dict with reply ID and status.
        """
        response = self._api_request(
            "POST",
            f"{self.ig_user_id}/comments",
            data={
                "comment_id": comment_id,
                "message": message,
            },
        )
        return {
            "reply_id": response.get("id"),
            "comment_id": comment_id,
            "status": "sent",
        }

    def send_dm(self, recipient_id: str, message: str) -> Dict[str, Any]:
        """Send a direct message (DM) via Instagram Messenger API.

        Requires instagram_manage_messages permission on the Page token.

        Args:
            recipient_id: Instagram user ID of the recipient.
            message: DM text.

        Returns:
            Dict with message ID and status.
        """
        response = self._api_request(
            "POST",
            f"{self.page_id}/messages",
            data={
                "recipient": {"id": recipient_id},
                "message": {"text": message},
            },
        )
        return {
            "message_id": response.get("message_id"),
            "recipient_id": recipient_id,
            "status": "sent",
        }

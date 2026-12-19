"""TikTok platform connector for Social Bridge.

Uses TikTok API for publishing videos/reels and posts.
"""

import json
import logging
import time
from pathlib import Path
from typing import Optional, Dict, Any, List

from social_bridge.bridge_lib import http

log = logging.getLogger(__name__)

TIKTOK_API_BASE = "https://open.tiktokapis.com/v2"


class TikTokError(RuntimeError):
    """Raised when TikTok API returns an error."""
    pass


class TikTokPlatform:
    """TikTok API platform connector for publishing Reels and Posts."""

    def __init__(self):
        tok = __import__("bridge_lib").load_json("tiktok_token.json")
        if not tok:
            raise RuntimeError("TikTok not connected: run auth flow to obtain access token")
        self.access_token = tok.get("access_token", "")
        self.base_url = TIKTOK_API_BASE

    def _api_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        data: Optional[Dict] = None,
        headers: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Make an authenticated request to the TikTok API."""
        if headers is None:
            headers = {}

        headers["Authorization"] = f"Bearer {self.access_token}"
        headers["Content-Type"] = "application/json"

        if params:
            import urllib.parse
            endpoint = f"{endpoint}?{urllib.parse.urlencode(params)}"

        url = f"{self.base_url}{endpoint}"

        if method.upper() == "GET":
            _, _, body = http("GET", url, headers=headers)
        elif method.upper() == "POST":
            _, _, body = http("POST", url, data=data, headers=headers)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")

        try:
            response = json.loads(body)
        except (json.JSONDecodeError, TypeError):
            raise TikTokError(f"Invalid JSON response: {body[:200]}")

        if "error" in response:
            error_msg = response["error"].get("message", "Unknown error")
            error_code = response["error"].get("code", "unknown")
            raise TikTokError(f"TikTok API {error_code}: {error_msg}")

        return response

    def upload_video(
        self,
        file_path: str,
        caption: str = "",
        privacy_level: str = "PUBLIC",
        cover_timestamp: Optional[int] = None,
        allow_comments: bool = True,
        allow_duet: bool = True,
        allow_stitch: bool = True,
    ) -> Dict[str, Any]:
        """Upload a video to TikTok.

        Args:
            file_path: Path to the MP4 video file.
            caption: Video caption.
            privacy_level: Privacy level (PUBLIC, FRIENDS, PRIVATE).
            cover_timestamp: Thumbnail timestamp in milliseconds.
            allow_comments: Whether comments are allowed.
            allow_duet: Whether duets are allowed.
            allow_stitch: Whether stitch is allowed.

        Returns:
            Dict with video_id, video_url, and other metadata.
        """
        file_path = Path(file_path).expanduser().resolve()
        if not file_path.exists():
            raise RuntimeError(f"Video file not found: {file_path}")

        # Read video file
        video_data = file_path.read_bytes()
        size = len(video_data)

        # Upload video
        upload_response = self._api_request(
            "POST",
            "/video/upload/",
            data={
                "data": video_data,  # In real implementation, this would be multipart
                "caption": caption,
                "privacy_level": privacy_level,
                "allow_comments": allow_comments,
                "allow_duet": allow_duet,
                "allow_stitch": allow_stitch,
            },
        )

        video_id = upload_response.get("data", {}).get("video_id")
        if not video_id:
            raise TikTokError(f"Failed to upload video: {upload_response}")

        # Wait for processing
        for attempt in range(30):
            time.sleep(2)
            status_response = self._api_request(
                "GET",
                f"/video/status/{video_id}/",
            )
            status = status_response.get("data", {}).get("status")
            if status == "PROCESSED":
                break

        # Get video URL
        video_url_response = self._api_request(
            "GET",
            f"/video/info/{video_id}/",
        )

        return {
            "video_id": video_id,
            "video_url": video_url_response.get("data", {}).get("play_url", ""),
            "status": "processed",
        }

    def bridge_status(self) -> Dict[str, Any]:
        """Check TikTok connection status."""
        tok = __import__("bridge_lib").load_json("tiktok_token.json")
        if tok and tok.get("access_token"):
            return {"tiktok_connected": True}
        return {"tiktok_connected": False}

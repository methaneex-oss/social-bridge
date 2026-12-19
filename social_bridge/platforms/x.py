"""X/Twitter platform connector for Social Bridge.

Uses X API v2 (OAuth 2.0) for publishing posts, threads, and media.
"""

import json
import logging
import mimetypes
from pathlib import Path
from typing import Optional, Dict, Any, List

from social_bridge.bridge_lib import http

log = logging.getLogger(__name__)

X_API_BASE = "https://api.twitter.com/2"
X_MEDIA_BASE = "https://upload.twitter.com/1.1/media"


class XError(RuntimeError):
    """Raised when X API returns an error."""
    pass


class XPlatform:
    """X API v2 platform connector."""

    def __init__(self, access_token: Optional[str] = None):
        self.access_token = access_token or self._load_token()

    def _load_token(self) -> str:
        """Load X access token from secrets."""
        token_path = Path("secrets/x_token.json")
        if token_path.exists():
            import json
            return json.loads(token_path.read_text(encoding="utf-8")).get("access_token", "")
        raise RuntimeError("X/Twitter not configured. Run auth flow first.")

    def _api_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        data: Optional[Dict] = None,
        headers: Optional[Dict] = None,
        base_url: str = X_API_BASE,
    ) -> Dict[str, Any]:
        """Make an authenticated request to the X API."""
        if headers is None:
            headers = {}

        headers["Authorization"] = f"Bearer {self.access_token}"
        headers["Content-Type"] = "application/json"

        if params:
            import urllib.parse
            endpoint = f"{endpoint}?{urllib.parse.urlencode(params)}"

        url = f"{base_url}{endpoint}"

        if method.upper() == "GET":
            _, _, body = http("GET", url, headers=headers)
        elif method.upper() == "POST":
            _, _, body = http("POST", url, data=data, headers=headers)
        elif method.upper() == "PUT":
            _, _, body = http("PUT", url, data=data, headers=headers)
        elif method.upper() == "DELETE":
            _, _, body = http("DELETE", url, headers=headers)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")

        try:
            response = json.loads(body)
        except (json.JSONDecodeError, TypeError):
            raise XError(f"Invalid JSON response: {body[:200]}")

        if "errors" in response:
            errors = response["errors"]
            if isinstance(errors, list) and errors:
                error = errors[0]
                raise XError(f"X API {error.get('code', 'unknown')}: {error.get('message', 'Unknown error')}")
            raise XError(f"X API error: {errors}")

        return response

    def upload_media(self, file_path: str) -> str:
        """Upload media (image/video) to X and return media_id.

        Args:
            file_path: Path to the media file.

        Returns:
            X media_id string.
        """
        media_path = Path(file_path).expanduser().resolve()
        if not media_path.exists():
            raise RuntimeError(f"Media file not found: {media_path}")

        size = media_path.stat().st_size
        ctype = mimetypes.guess_type(str(media_path))[0] or "video/mp4"

        # 1. Initialize upload (for videos > 5MB, use chunked)
        if size > 5 * 1024 * 1024 or ctype.startswith("video/"):
            init = self._api_request(
                "POST",
                "/media/initialize.json",
                data={
                    "command": "INIT",
                    "total_bytes": size,
                    "media_type": ctype,
                },
                base_url=X_MEDIA_BASE,
            )
            media_id = init.get("media_id_string")
            if not media_id:
                raise XError(f"Failed to initialize media upload: {init}")

            # 2. Upload chunks
            CHUNK_SIZE = 5 * 1024 * 1024
            with media_path.open("rb") as f:
                segment = 0
                while True:
                    chunk = f.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    self._api_request(
                        "POST",
                        "/media/append.json",
                        data={
                            "command": "APPEND",
                            "media_id": media_id,
                            "segment_index": segment,
                            "media": chunk,
                        },
                        base_url=X_MEDIA_BASE,
                    )
                    segment += 1

            # 3. Finalize
            self._api_request(
                "POST",
                "/media/finalize.json",
                data={"command": "FINALIZE", "media_id": media_id},
                base_url=X_MEDIA_BASE,
            )

            return media_id

        else:
            # Small file: single upload
            with media_path.open("rb") as f:
                data = f.read()
            upload = self._api_request(
                "POST",
                "/media/upload.json",
                data={
                    "command": "UPLOAD",
                    "media": data,
                },
                base_url=X_MEDIA_BASE,
            )
            media_id = upload.get("media_id_string")
            if not media_id:
                raise XError(f"Failed to upload media: {upload}")
            return media_id

    def create_post(
        self,
        text: str,
        media_ids: Optional[List[str]] = None,
        reply_to: Optional[str] = None,
        quote_tweet_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a post (tweet) on X.

        Args:
            text: Post text (max 280 chars for free, longer for Premium).
            media_ids: List of media_ids from upload_media().
            reply_to: Tweet ID to reply to.
            quote_tweet_id: Tweet ID to quote.

        Returns:
            Dict with tweet_id, text, and created_at.
        """
        payload: Dict[str, Any] = {"text": text}

        if media_ids:
            payload["media"] = {"media_ids": media_ids}

        if reply_to:
            payload["reply"] = {"in_reply_to_tweet_id": reply_to}

        if quote_tweet_id:
            payload["quote_tweet_id"] = quote_tweet_id

        response = self._api_request("POST", "/tweets", data=payload)

        tweet_data = response.get("data", {})
        tweet_id = tweet_data.get("id")

        return {
            "tweet_id": tweet_id,
            "text": text,
            "created_at": tweet_data.get("created_at"),
            "url": f"https://x.com/user/status/{tweet_id}" if tweet_id else None,
        }

    def create_thread(self, tweets: List[str], media_map: Optional[Dict[int, List[str]]] = None) -> List[Dict[str, Any]]:
        """Create a thread of tweets.

        Args:
            tweets: List of tweet texts.
            media_map: Optional dict mapping tweet index to media_ids.

        Returns:
            List of tweet results.
        """
        results = []
        previous_tweet_id = None

        for i, text in enumerate(tweets):
            media_ids = media_map.get(i) if media_map else None
            result = self.create_post(text, media_ids=media_ids, reply_to=previous_tweet_id)
            results.append(result)
            previous_tweet_id = result.get("tweet_id")
            if not previous_tweet_id:
                raise XError(f"Failed to create thread at tweet {i}: {result}")

        return results

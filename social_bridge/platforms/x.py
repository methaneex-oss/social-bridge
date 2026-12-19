"""X API v2 connector for user-context posting and media uploads."""
from __future__ import annotations

import json
import logging
import mimetypes
import time
from pathlib import Path
from typing import Any

from social_bridge.bridge_lib import http, http_multipart

log = logging.getLogger(__name__)
X_API_BASE = "https://api.x.com/2"
X_MEDIA_CHUNK_BYTES = 4 * 1024 * 1024


class XError(RuntimeError):
    """Raised when X API returns an error."""


class XPlatform:
    def __init__(self, access_token: str | None = None, connection_id: str | None = None):
        self.connection_id = connection_id
        self.access_token = access_token or self._load_token()
        if not self.access_token:
            raise RuntimeError("X access token is missing; complete OAuth authorization.")

    def _load_token(self) -> str:
        from social_bridge.bridge_lib import connection_token_data, load_json
        token = connection_token_data("x", connection_id=self.connection_id)
        if token is None and self.connection_id is None:
            token = load_json("x_token.json")
        return token.get("access_token", "") if token else ""

    def _api_request(
        self, method: str, endpoint: str, params: dict | None = None,
        data: dict | None = None, headers: dict | None = None,
    ) -> dict[str, Any]:
        request_headers = dict(headers or {})
        request_headers["Authorization"] = f"Bearer {self.access_token}"
        request_headers.setdefault("Content-Type", "application/json")
        url = f"{X_API_BASE}{endpoint}"
        status, _, body = http(
            method.upper(), url, data=data, headers=request_headers, params=params,
        )
        try:
            response = json.loads(body.decode("utf-8") if isinstance(body, bytes) else body)
        except (json.JSONDecodeError, TypeError, UnicodeDecodeError) as exc:
            raise XError(f"X returned invalid JSON (HTTP {status})") from exc
        errors = response.get("errors") if isinstance(response, dict) else None
        if errors:
            first = errors[0] if isinstance(errors, list) and errors else errors
            raise XError(
                f"X API error: {first.get('detail') or first.get('message') or first.get('title') or first}"
            )
        if not isinstance(response, dict):
            raise XError("X returned a non-object response")
        return response

    def bridge_status(self) -> dict[str, Any]:
        response = self._api_request(
            "GET", "/users/me", params={"user.fields": "id,name,username"},
        )
        user = response.get("data") or {}
        if not user.get("id"):
            raise XError(f"X /users/me did not return an authenticated user: {response}")
        return {
            "x_connected": True,
            "provider_verified": True,
            "user_id": user.get("id"),
            "username": user.get("username"),
            "name": user.get("name"),
        }

    def _upload_append(self, media_id: str, segment_index: int, chunk: bytes, content_type: str):
        status, _, body = http_multipart(
            "POST",
            f"{X_API_BASE}/media/upload/{media_id}/append",
            fields={"segment_index": str(segment_index)},
            files={"media": ("chunk", chunk, content_type)},
            headers={"Authorization": f"Bearer {self.access_token}"},
        )
        if status < 200 or status >= 300:
            raise XError(f"X media append failed with HTTP {status}: {body[:300]!r}")

    def upload_media(self, file_path: str) -> str:
        """Upload media through X API v2 initialize/append/finalize/status."""
        media_path = Path(file_path).expanduser().resolve()
        if not media_path.is_file():
            raise FileNotFoundError(f"Media file not found: {media_path}")
        total_bytes = media_path.stat().st_size
        if total_bytes <= 0:
            raise ValueError("Media file must not be empty")
        media_type = mimetypes.guess_type(str(media_path))[0] or "application/octet-stream"
        if media_type.startswith("video/"):
            media_category = "tweet_video"
        elif media_type == "image/gif":
            media_category = "tweet_gif"
        elif media_type.startswith("image/"):
            media_category = "tweet_image"
        else:
            raise ValueError(f"Unsupported X media type: {media_type}")

        initialized = self._api_request(
            "POST", "/media/upload/initialize",
            data={
                "media_type": media_type,
                "total_bytes": total_bytes,
                "media_category": media_category,
            },
        )
        media_id = (initialized.get("data") or {}).get("id")
        if not media_id:
            raise XError(f"X media initialization did not return an id: {initialized}")

        with media_path.open("rb") as source:
            segment_index = 0
            while True:
                chunk = source.read(X_MEDIA_CHUNK_BYTES)
                if not chunk:
                    break
                self._upload_append(media_id, segment_index, chunk, media_type)
                segment_index += 1

        finalized = self._api_request(
            "POST", f"/media/upload/{media_id}/finalize", data={},
        )
        processing = (finalized.get("data") or {}).get("processing_info")
        if processing:
            state = processing.get("state")
            attempts = 0
            while state in ("pending", "in_progress") and attempts < 60:
                delay = min(max(int(processing.get("check_after_secs", 2)), 1), 30)
                time.sleep(delay)
                status = self._api_request(
                    "GET", "/media/upload",
                    params={"command": "STATUS", "media_id": media_id},
                )
                processing = (status.get("data") or {}).get("processing_info") or {}
                state = processing.get("state")
                attempts += 1
            if state == "failed":
                raise XError(f"X media processing failed: {processing}")
            if state not in (None, "succeeded"):
                raise TimeoutError(
                    f"X media {media_id} has not finished processing; current state: {state}"
                )
        return str(media_id)

    def create_post(
        self, text: str, media_ids: list[str] | None = None,
        reply_to: str | None = None, quote_tweet_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a post. The returned URL is not fabricated; only the post ID is guaranteed."""
        if not text and not media_ids:
            raise ValueError("A post must contain text or media")
        payload: dict[str, Any] = {"text": text}
        if media_ids:
            payload["media"] = {"media_ids": media_ids}
        if reply_to:
            payload["reply"] = {"in_reply_to_tweet_id": reply_to}
        if quote_tweet_id:
            payload["quote_tweet_id"] = quote_tweet_id
        response = self._api_request("POST", "/tweets", data=payload)
        post_data = response.get("data") or {}
        post_id = post_data.get("id")
        if not post_id:
            raise XError(f"X did not confirm post creation: {response}")
        return {
            "post_id": post_id,
            "text": post_data.get("text", text),
            "url": None,
        }

    def create_thread(
        self, tweets: list[str], media_map: dict[int, list[str]] | None = None,
    ) -> list[dict[str, Any]]:
        if not tweets:
            raise ValueError("A thread must contain at least one post")
        results = []
        previous_post_id = None
        for index, text in enumerate(tweets):
            result = self.create_post(
                text, media_ids=media_map.get(index) if media_map else None,
                reply_to=previous_post_id,
            )
            results.append(result)
            previous_post_id = result["post_id"]
        return results

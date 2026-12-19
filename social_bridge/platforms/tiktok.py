"""TikTok Content Posting API v2 connector.

Direct posts use the official creator-info, video-init, file-upload, and
publish-status flow. Upload initialization is not reported as a published post.
"""
from __future__ import annotations

import json
import mimetypes
import logging
import math
import time
from urllib.parse import urlsplit
from pathlib import Path
from typing import Any

from social_bridge.bridge_lib import http

log = logging.getLogger(__name__)
TIKTOK_API_BASE = "https://open.tiktokapis.com/v2"
TARGET_CHUNK_BYTES = 10 * 1024 * 1024
MIN_CHUNK_BYTES = 5 * 1024 * 1024


class TikTokError(RuntimeError):
    """Raised when the TikTok API reports an operation failure."""


class TikTokPlatform:
    def __init__(self, connection_id: str | None = None):
        from social_bridge.bridge_lib import connection_token_data, load_json
        token_data = connection_token_data("tiktok", connection_id=connection_id)
        if token_data is None and connection_id is None:
            token_data = load_json("tiktok_token.json")
        if not token_data or not token_data.get("access_token"):
            raise RuntimeError("TikTok is not connected. Complete OAuth authorization first.")
        self.access_token = token_data["access_token"]
        self.base_url = TIKTOK_API_BASE

    def _api_request(self, method: str, endpoint: str, params: dict | None = None,
                     data: dict | None = None, headers: dict | None = None):
        headers = dict(headers or {})
        headers["Authorization"] = f"Bearer {self.access_token}"
        headers.setdefault("Content-Type", "application/json; charset=UTF-8")
        if params:
            import urllib.parse
            endpoint = f"{endpoint}?{urllib.parse.urlencode(params)}"
        status, response_headers, body = http(
            method.upper(), f"{self.base_url}{endpoint}",
            data=data, headers=headers,
        )
        try:
            response = json.loads(body.decode("utf-8") if isinstance(body, bytes) else body)
        except (json.JSONDecodeError, TypeError, UnicodeDecodeError) as exc:
            raise TikTokError(f"TikTok returned invalid JSON (HTTP {status})") from exc
        error = response.get("error") if isinstance(response, dict) else None
        if error and error.get("code") not in ("ok", "OK", 0):
            raise TikTokError(
                f"TikTok API {error.get('code')}: {error.get('message', 'Unknown error')} "
                f"(log_id={error.get('log_id', 'unavailable')})"
            )
        if not isinstance(response, dict):
            raise TikTokError("TikTok returned a non-object response")
        return response

    def get_creator_info(self) -> dict[str, Any]:
        response = self._api_request(
            "POST", "/post/publish/creator_info/query/", data={},
        )
        data = response.get("data")
        if not isinstance(data, dict) or not data.get("privacy_level_options"):
            raise TikTokError(f"TikTok creator info response is incomplete: {response}")
        return data

    def get_publish_status(self, publish_id: str) -> dict[str, Any]:
        response = self._api_request(
            "POST", "/post/publish/status/fetch/",
            data={"publish_id": publish_id},
        )
        data = response.get("data")
        if not isinstance(data, dict) or not data.get("status"):
            raise TikTokError(f"TikTok publish status response is incomplete: {response}")
        return data

    @staticmethod
    def _chunk_size(video_size: int) -> tuple[int, int]:
        if video_size <= 0:
            raise ValueError("Video file must not be empty")
        if video_size < MIN_CHUNK_BYTES:
            return video_size, 1
        count = math.ceil(video_size / TARGET_CHUNK_BYTES)
        chunk_size = math.ceil(video_size / count)
        if chunk_size < MIN_CHUNK_BYTES:
            raise ValueError("Video size cannot be divided into valid TikTok upload chunks")
        return chunk_size, math.ceil(video_size / chunk_size)

    def _upload_file(self, file_path: Path, upload_url: str, chunk_size: int, content_type: str) -> None:
        total_size = file_path.stat().st_size
        start = 0
        with file_path.open("rb") as source:
            while start < total_size:
                chunk = source.read(chunk_size)
                if not chunk:
                    raise TikTokError("Unexpected end of file during TikTok upload")
                end = start + len(chunk) - 1
                headers = {
                    "Content-Type": content_type,
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {start}-{end}/{total_size}",
                }
                status, _, body = http("PUT", upload_url, data=chunk, headers=headers)
                final_chunk = end + 1 == total_size
                expected = 201 if final_chunk else 206
                if status != expected:
                    raise TikTokError(
                        f"TikTok upload chunk returned HTTP {status}; expected {expected}. "
                        f"Uploaded bytes {start}-{end} of {total_size}."
                    )
                start = end + 1

    def upload_video(
        self, file_path: str, caption: str, privacy_level: str,
        user_confirmed: bool, cover_timestamp: int | None = None,
        allow_comments: bool = True, allow_duet: bool = True,
        allow_stitch: bool = True, poll_attempts: int = 30,
        poll_interval: float = 3.0,
    ) -> dict[str, Any]:
        """Direct-post a video after querying creator constraints and user consent."""
        if user_confirmed is not True:
            raise PermissionError(
                "Direct posting requires explicit user confirmation. Set user_confirmed=true only after the user approves this post."
            )
        if poll_attempts < 1 or poll_interval < 0:
            raise ValueError("poll_attempts must be positive and poll_interval non-negative")
        path = Path(file_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Video file not found: {path}")
        size = path.stat().st_size
        content_type = mimetypes.guess_type(str(path))[0] or "video/mp4"
        if content_type not in ("video/mp4", "video/quicktime"):
            raise ValueError(f"Unsupported TikTok video media type: {content_type}")
        chunk_size, total_chunks = self._chunk_size(size)
        creator = self.get_creator_info()
        privacy_options = creator.get("privacy_level_options", [])
        if privacy_level not in privacy_options:
            raise ValueError(
                "Selected privacy_level is not available for this creator. "
                f"Available options: {', '.join(privacy_options)}"
            )
        post_info = {
            "title": caption,
            "privacy_level": privacy_level,
            "disable_comment": (not allow_comments) or bool(creator.get("comment_disabled")),
            "disable_duet": (not allow_duet) or bool(creator.get("duet_disabled")),
            "disable_stitch": (not allow_stitch) or bool(creator.get("stitch_disabled")),
        }
        if cover_timestamp is not None:
            if cover_timestamp < 0:
                raise ValueError("cover_timestamp must be non-negative")
            post_info["video_cover_timestamp_ms"] = cover_timestamp
        initialized = self._api_request(
            "POST", "/post/publish/video/init/",
            data={
                "post_info": post_info,
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": size,
                    "chunk_size": chunk_size,
                    "total_chunk_count": total_chunks,
                },
            },
        )
        init_data = initialized.get("data") or {}
        publish_id = init_data.get("publish_id")
        upload_url = init_data.get("upload_url")
        if not publish_id or not upload_url:
            raise TikTokError(
                "TikTok did not return both publish_id and upload_url for FILE_UPLOAD."
            )
        upload_host = urlsplit(upload_url)
        if upload_host.scheme != "https" or not (
            upload_host.hostname == "tiktokapis.com"
            or (upload_host.hostname or "").endswith(".tiktokapis.com")
        ):
            raise TikTokError("TikTok returned an unexpected upload URL host; refusing to send media.")
        self._upload_file(path, upload_url, chunk_size, content_type)

        latest = None
        for attempt in range(poll_attempts):
            latest = self.get_publish_status(publish_id)
            status = latest.get("status")
            if status == "PUBLISH_COMPLETE":
                return {
                    "publish_id": publish_id,
                    "status": status,
                    "published": True,
                    "public_post_ids": latest.get("publicaly_available_post_id", []),
                }
            if status == "FAILED":
                raise TikTokError(
                    f"TikTok publishing failed: {latest.get('fail_reason', 'Unknown failure')}"
                )
            if attempt + 1 < poll_attempts:
                time.sleep(poll_interval)
        return {
            "publish_id": publish_id,
            "status": latest.get("status") if latest else "unknown",
            "published": False,
            "message": "TikTok has not confirmed publication yet. Poll status using this publish_id.",
        }

    def bridge_status(self) -> dict[str, Any]:
        """Verify that the current credential can query creator publishing info."""
        creator = self.get_creator_info()
        return {
            "tiktok_connected": True,
            "provider_verified": True,
            "creator_username": creator.get("creator_username"),
            "privacy_level_options": creator.get("privacy_level_options", []),
        }

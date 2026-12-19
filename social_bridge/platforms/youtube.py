"""YouTube platform connector for Social Bridge."""

import json, logging, mimetypes, re, urllib.parse
from urllib.parse import urlsplit
from pathlib import Path
from typing import Optional, Dict, Any, List

from social_bridge.bridge_lib import http

log = logging.getLogger(__name__)

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"


class YouTubeError(RuntimeError):
    pass


class YouTubePlatform:
    def __init__(self, connection_id: str | None = None):
        self.connection_id = connection_id
        self.credentials_path = Path("secrets/google_credentials.json")
        self.token_path = Path("secrets/google_token.json")

    def _access_token(self) -> str:
        from social_bridge.bridge_lib import google_access_token
        return google_access_token(self.connection_id)

    def _api_request(self, method: str, endpoint: str, data: Optional[Dict] = None,
                     headers: Optional[Dict] = None) -> Dict[str, Any]:
        if headers is None:
            headers = {}
        token = self._access_token()
        headers["Authorization"] = f"Bearer {token}"
        url = f"{YOUTUBE_API_BASE}{endpoint}"
        if method == "GET":
            _, _, body = http("GET", url, headers=headers)
        else:
            _, _, body = http(method, url, data=data, headers=headers)
        try:
            return json.loads(body)
        except (json.JSONDecodeError, TypeError):
            raise YouTubeError(f"Invalid response: {body[:200]}")

    def upload_video(self, file_path: str, title: str, description: str = "",
                     tags: Optional[List[str]] = None, privacy_status: str = "private",
                     published_at: Optional[str] = None, category_id: str = "22",
                     made_for_kids: bool = False,
                     thumbnail_path: Optional[str] = None) -> Dict[str, Any]:
        file_path = Path(file_path).expanduser().resolve()
        if not file_path.exists():
            raise RuntimeError(f"Video file not found: {file_path}")

        size = file_path.stat().st_size
        if size <= 0:
            raise ValueError("Video file must not be empty")
        content_type = mimetypes.guess_type(str(file_path))[0] or "video/mp4"
        meta = {
            "snippet": {
                "title": title[:100],
                "description": description,
                "tags": tags or [],
                "categoryId": category_id,
            },
            "status": {
                "privacyStatus": privacy_status,
                "selfDeclaredMadeForKids": made_for_kids,
            },
        }
        if published_at:
            meta["status"]["privacyStatus"] = "private"
            meta["status"]["publishAt"] = published_at

        _, hdrs, _ = http("POST",
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            data=json.dumps(meta),
            headers={"Authorization": f"Bearer {self._access_token()}",
                     "X-Upload-Content-Type": content_type,
                     "X-Upload-Content-Length": str(size),
                     "Content-Type": "application/json"})
        session = hdrs.get("Location") or hdrs.get("location")
        if not session:
            raise YouTubeError("No upload URL from YouTube")
        upload_url = urlsplit(session)
        if (
            upload_url.scheme != "https" or not upload_url.hostname
            or upload_url.username or upload_url.password
            or not (
                upload_url.hostname == "googleapis.com"
                or upload_url.hostname.endswith(".googleapis.com")
            )
        ):
            raise YouTubeError("YouTube returned an unexpected resumable upload URL; refusing to upload media.")

        CHUNK = 8 * 1024 * 1024
        start = 0
        no_progress_retries = 0
        with file_path.open("rb") as f:
            while start < size:
                f.seek(start)
                chunk = f.read(CHUNK)
                if not chunk:
                    raise YouTubeError("Unexpected end of file during resumable upload")
                end = start + len(chunk) - 1
                status_code, response_headers, body = http(
                    "PUT", session, data=chunk,
                    headers={
                        "Content-Range": f"bytes {start}-{end}/{size}",
                        "Content-Type": content_type,
                        "Content-Length": str(len(chunk)),
                    },
                )
                if status_code in (200, 201):
                    try:
                        vid = json.loads(body.decode("utf-8") if isinstance(body, bytes) else body)
                        vid_id = vid["id"]
                    except (json.JSONDecodeError, KeyError, TypeError) as exc:
                        raise YouTubeError("YouTube final upload response did not contain a video ID") from exc
                    if thumbnail_path:
                        try:
                            self.set_thumbnail(vid_id, thumbnail_path)
                        except Exception:
                            log.warning("Thumbnail upload failed for video %s", vid_id, exc_info=True)
                    return {
                        "videoId": vid_id,
                        "watchUrl": f"https://youtu.be/{vid_id}",
                        "privacy": vid.get("status", {}).get("privacyStatus", privacy_status),
                    }
                if status_code == 308:
                    received = response_headers.get("Range") or response_headers.get("range")
                    match = re.search(r"bytes=0-(\d+)", received or "")
                    next_start = int(match.group(1)) + 1 if match else 0
                    if next_start <= start:
                        no_progress_retries += 1
                        if no_progress_retries > 5:
                            raise YouTubeError("YouTube resumable upload made no progress after five retries")
                    else:
                        no_progress_retries = 0
                    if next_start > size:
                        raise YouTubeError("YouTube acknowledged bytes beyond the file size")
                    start = next_start
                    continue
                raise YouTubeError(f"Unexpected YouTube upload HTTP status: {status_code}")
        raise YouTubeError("Upload ended without final response")

    def set_thumbnail(self, video_id: str, thumbnail_path: str) -> Dict[str, Any]:
        import uuid, mimetypes, urllib.parse
        path = Path(thumbnail_path).expanduser()
        if not path.exists():
            raise RuntimeError(f"Thumbnail not found: {path}")
        content_type = mimetypes.guess_type(str(path))[0]
        if content_type not in ("image/jpeg", "image/png"):
            raise ValueError("YouTube thumbnails must be JPEG or PNG images")
        if path.stat().st_size <= 0 or path.stat().st_size > 2 * 1024 * 1024:
            raise ValueError("YouTube thumbnail size must be between 1 byte and 2 MiB")
        token = self._access_token()
        boundary = "bridge" + uuid.uuid4().hex
        data = path.read_bytes()
        safe_filename = path.name.replace("\\", "_").replace('"', "_").replace("\r", "_").replace("\n", "_")
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{safe_filename}\"\r\n"
                f"Content-Type: {content_type}\r\n\r\n").encode() + data \
            + f"\r\n--{boundary}--\r\n".encode()
        url = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set?"
        url += urllib.parse.urlencode({"videoId": video_id})
        _, _, body = http("POST", url, data=body, headers={"Authorization": f"Bearer {token}",
                                                           "Content-Type": f"multipart/form-data; boundary={boundary}"})
        response = json.loads(body)
        if not isinstance(response, dict) or not response.get("items"):
            raise YouTubeError("YouTube did not confirm thumbnail update")
        return {"ok": True, "response": response}

    def bridge_status(self) -> Dict[str, Any]:
        token = self._access_token()
        _, _, body = http("GET", "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
                          headers={"Authorization": f"Bearer {token}"})
        channel = json.loads(body)["items"][0]["snippet"]["title"]
        return {
            "youtube_connected": True,
            "provider_verified": True,
            "youtube_channel": channel,
        }

    def my_videos(self) -> Dict[str, Any]:
        token = self._access_token()
        _, _, body = http("GET", "https://www.googleapis.com/youtube/v3/channels?part=contentDetails&mine=true",
                          headers={"Authorization": f"Bearer {token}"})
        uploads = json.loads(body)["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        q = urllib.parse.urlencode({"part": "snippet,contentDetails", "playlistId": uploads, "maxResults": "10"})
        _, _, body = http("GET", f"https://www.googleapis.com/youtube/v3/playlistItems?{q}",
                          headers={"Authorization": f"Bearer {token}"})
        items = json.loads(body).get("items", [])
        out = []
        for i in items:
            sn = i.get("snippet", {})
            vid = i.get("contentDetails", {}).get("videoId")
            out.append({
                "video_id": vid,
                "title": sn.get("title", ""),
                "watch_url": f"https://youtu.be/{vid}" if vid else "",
                "published_at": sn.get("publishedAt", ""),
            })
        return {"videos": out}

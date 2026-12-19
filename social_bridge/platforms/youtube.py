"""YouTube platform connector for Social Bridge."""

import json, logging
from pathlib import Path
from typing import Optional, Dict, Any, List

from social_bridge.bridge_lib import http

log = logging.getLogger(__name__)

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"


class YouTubeError(RuntimeError):
    pass


class YouTubePlatform:
    def __init__(self):
        self.credentials_path = Path("secrets/google_credentials.json")
        self.token_path = Path("secrets/google_token.json")

    def _access_token(self) -> str:
        from bridge_lib import google_access_token
        return google_access_token()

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
        meta = {
            "snippet": {
                "title": title[:100],
                "description": description,
                "tags": tags or [],
                "categoryId": category_id,
            },
            "status": {
                "privacyStatus": privacy_status,
                "madeForKids": made_for_kids,
            },
        }
        if published_at:
            meta["status"]["privacyStatus"] = "private"
            meta["status"]["publishAt"] = published_at

        _, hdrs, _ = http("POST",
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            data=json.dumps(meta),
            headers={"Authorization": f"Bearer {self._access_token()}",
                     "X-Upload-Content-Type": "video/mp4",
                     "X-Upload-Content-Length": str(size),
                     "Content-Type": "application/json"})
        session = hdrs.get("Location") or hdrs.get("location")
        if not session:
            raise YouTubeError("No upload URL from YouTube")

        CHUNK = 8 * 1024 * 1024
        with file_path.open("rb") as f:
            start = 0
            while start < size:
                chunk = f.read(CHUNK)
                if not chunk:
                    break
                end = start + len(chunk)
                _, hdrs, body = http("PUT", session, data=chunk,
                    headers={"Content-Range": f"bytes {start}-{end-1}/{size}",
                             "Content-Type": "video/mp4",
                             "Content-Length": str(len(chunk))})
                if hdrs.get("status") in ("200", "201"):
                    vid = json.loads(body)
                    vid_id = vid["id"]
                    if thumbnail_path:
                        try:
                            self.set_thumbnail(vid_id, thumbnail_path)
                        except Exception as e:
                            log.warning(f"Thumbnail failed: {e}")
                    return {
                        "videoId": vid_id,
                        "watchUrl": f"https://youtu.be/{vid_id}",
                        "privacy": vid.get("status", {}).get("privacyStatus", privacy_status),
                    }
                start = end
        raise YouTubeError("Upload ended without final response")

    def set_thumbnail(self, video_id: str, thumbnail_path: str) -> Dict[str, Any]:
        from bridge_lib import google_access_token
        import uuid, mimetypes, urllib.parse
        path = Path(thumbnail_path).expanduser()
        if not path.exists():
            raise RuntimeError(f"Thumbnail not found: {path}")
        token = google_access_token()
        boundary = "bridge" + uuid.uuid4().hex
        data = path.read_bytes()
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n"
                f"Content-Type: {mimetypes.guess_type(str(path))[0] or 'image/jpeg'}\r\n\r\n").encode() + data \
            + f"\r\n--{boundary}--\r\n".encode()
        url = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set?"
        url += urllib.parse.urlencode({"videoId": video_id})
        _, _, body = http("POST", url, data=body, headers={"Authorization": f"Bearer {token}",
                                                           "Content-Type": f"multipart/form-data; boundary={boundary}"})
        return {"ok": True, "response": json.loads(body)}

    def bridge_status(self) -> Dict[str, Any]:
        token = self._access_token()
        _, _, body = http("GET", "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
                          headers={"Authorization": f"Bearer {token}"})
        channel = json.loads(body)["items"][0]["snippet"]["title"]
        return {"youtube_channel": channel}

    def my_videos(self) -> Dict[str, Any]:
        token = self._access_token()
        _, _, body = http("GET", "https://www.googleapis.com/youtube/v3/channels?part=contentDetails&mine=true",
                          headers={"Authorization": f"Bearer {token}"})
        uploads = json.loads(body)["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        q = urllib.parse.urlencode({"part": "snippet", "playlistId": uploads, "maxResults": "10"})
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

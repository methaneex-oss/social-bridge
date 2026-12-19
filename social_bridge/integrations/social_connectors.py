"""Adapters that expose existing social platform modules through the registry.

These are compatibility adapters, not claims that provider credentials or live
API permissions are configured. Every operation still reports provider errors.
"""
from __future__ import annotations

from typing import Any

from social_bridge.integrations.registry import (
    ConnectorManifest,
    IntegrationRegistry,
    ToolDefinition,
)


def _status(platform_class, supports_connection_id: bool = True):
    def run(args: dict[str, Any]):
        if supports_connection_id:
            return platform_class(connection_id=args.get("connection_id")).bridge_status()
        return platform_class().bridge_status()
    return run


def _youtube_upload(args):
    from social_bridge.platforms.youtube import YouTubePlatform
    return YouTubePlatform(connection_id=args.get("connection_id")).upload_video(
        file_path=args["file_path"],
        title=args["title"],
        description=args.get("description", ""),
        tags=args.get("tags"),
        privacy_status=args.get("privacyStatus", "private"),
        published_at=args.get("published_at"),
        category_id=args.get("category_id", "22"),
        made_for_kids=args.get("made_for_kids", False),
        thumbnail_path=args.get("thumbnail_path"),
    )


def _youtube_thumbnail(args):
    from social_bridge.platforms.youtube import YouTubePlatform
    return YouTubePlatform(connection_id=args.get("connection_id")).set_thumbnail(
        video_id=args["video_id"], thumbnail_path=args["thumbnail_path"]
    )


def _youtube_videos(args: dict):
    from social_bridge.platforms.youtube import YouTubePlatform
    return YouTubePlatform(connection_id=args.get("connection_id")).my_videos()


def _instagram_reel(args):
    from social_bridge.platforms.instagram import InstagramPlatform
    return InstagramPlatform(connection_id=args.get("connection_id")).publish_reel(
        video_url=args["video_url"], caption=args.get("caption", ""),
        share_to_feed=args.get("share_to_feed", True),
        thumb_offset_ms=args.get("thumb_offset_ms"),
    )


def _instagram_image(args):
    from social_bridge.platforms.instagram import InstagramPlatform
    return InstagramPlatform(connection_id=args.get("connection_id")).publish_image_post(
        image_url=args["image_url"], caption=args.get("caption", ""),
        share_to_feed=args.get("share_to_feed", True),
    )


def _tiktok_creator_info(args):
    from social_bridge.platforms.tiktok import TikTokPlatform
    return TikTokPlatform(connection_id=args.get("connection_id")).get_creator_info()


def _tiktok_upload(args):
    from social_bridge.platforms.tiktok import TikTokPlatform
    return TikTokPlatform(connection_id=args.get("connection_id")).upload_video(
        file_path=args["file_path"], caption=args.get("caption", ""),
        privacy_level=args["privacy_level"],
        user_confirmed=True,
        cover_timestamp=args.get("cover_timestamp"),
        allow_comments=args.get("allow_comments", True),
        allow_duet=args.get("allow_duet", True),
        allow_stitch=args.get("allow_stitch", True),
    )


def _x_media(args):
    from social_bridge.platforms.x import XPlatform
    return {"media_id": XPlatform(connection_id=args.get("connection_id")).upload_media(args["file_path"])}


def _x_post(args):
    from social_bridge.platforms.x import XPlatform
    return XPlatform(connection_id=args.get("connection_id")).create_post(
        text=args["text"], media_ids=args.get("media_ids"),
        reply_to=args.get("reply_to"),
    )


def _tool(
    name, description, properties, required, executor, *,
    risk_level="read", requires_approval=False, idempotent=True,
    required_scopes=(),
):
    if required_scopes:
        required = list(dict.fromkeys([*required, "connection_id"]))
    if requires_approval:
        properties = {**properties, "approval_id": {"type": "string"}}
        required = list(dict.fromkeys([*required, "approval_id"]))
    return ToolDefinition(
        name=name,
        description=description,
        input_schema={
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
        executor=executor,
        risk_level=risk_level,
        requires_approval=requires_approval,
        idempotent=idempotent,
        required_scopes=required_scopes,
    )


def register_social_connectors(registry: IntegrationRegistry) -> None:
    from social_bridge.platforms.youtube import YouTubePlatform
    from social_bridge.platforms.instagram import InstagramPlatform
    from social_bridge.platforms.tiktok import TikTokPlatform
    from social_bridge.platforms.x import XPlatform

    string = {"type": "string"}
    connection_id = {"type": "string"}
    boolean = {"type": "boolean"}
    integer = {"type": "integer"}
    registry.register(ConnectorManifest(
        key="youtube", display_name="YouTube",
        description="Manage videos and channel operations through the YouTube Data API.",
        categories=("video", "social", "publishing"),
        auth_methods=("oauth2",),
        tools=(
            _tool("youtube_status", "Check the selected connected YouTube channel.", {
                "connection_id": connection_id,
            }, [], _status(YouTubePlatform),
            required_scopes=("https://www.googleapis.com/auth/youtube.readonly",)),
            _tool("youtube_upload", "Upload a video to the configured YouTube channel.", {
                "connection_id": connection_id,
                "file_path": string, "title": string, "description": string,
                "tags": {"type": "array", "items": string},
                "privacyStatus": {"type": "string", "enum": ["private", "unlisted", "public"]},
                "category_id": string, "made_for_kids": boolean,
                "published_at": string, "thumbnail_path": string,
            }, ["file_path", "title"], _youtube_upload,
            risk_level="write", requires_approval=True, idempotent=False,
            required_scopes=("https://www.googleapis.com/auth/youtube.upload",)),
            _tool("youtube_set_thumbnail", "Set a video's custom thumbnail.", {
                "connection_id": connection_id, "video_id": string, "thumbnail_path": string,
            }, ["video_id", "thumbnail_path"], _youtube_thumbnail,
            risk_level="write", requires_approval=True,
            required_scopes=("https://www.googleapis.com/auth/youtube.force-ssl",)),
            _tool("youtube_my_videos", "List videos on the selected connected channel.", {
                "connection_id": connection_id,
            }, [], _youtube_videos,
            required_scopes=("https://www.googleapis.com/auth/youtube.readonly",)),
        ),
    ))
    registry.register(ConnectorManifest(
        key="instagram", display_name="Instagram",
        description="Publish supported media to an Instagram professional account.",
        categories=("social", "publishing", "media"),
        auth_methods=("api_key",),
        tools=(
            _tool("instagram_status", "Verify the selected Instagram professional account using its encrypted Meta Page token.", {
                "connection_id": connection_id,
            }, [], _status(InstagramPlatform),
            required_scopes=("instagram:basic",)),
            _tool("instagram_publish_reel", "Publish a Reel from a publicly accessible video URL.", {
                "connection_id": connection_id,
                "video_url": string, "caption": string, "share_to_feed": boolean,
                "thumb_offset_ms": integer,
            }, ["video_url"], _instagram_reel,
            risk_level="write", requires_approval=True, idempotent=False,
            required_scopes=("instagram:content_publish",)),
            _tool("instagram_publish_image", "Publish an image post from a publicly accessible image URL.", {
                "connection_id": connection_id,
                "image_url": string, "caption": string, "share_to_feed": boolean,
            }, ["image_url"], _instagram_image,
            risk_level="write", requires_approval=True, idempotent=False,
            required_scopes=("instagram:content_publish",)),
        ),
    ))
    registry.register(ConnectorManifest(
        key="tiktok", display_name="TikTok",
        description="Upload videos using the TikTok Content Posting API.",
        categories=("social", "video", "publishing"),
        auth_methods=("oauth2",),
        tools=(
            _tool("tiktok_status", "Verify the selected TikTok connection and retrieve creator constraints.", {
                "connection_id": connection_id,
            }, [], _status(TikTokPlatform),
            required_scopes=("video.publish",)),
            _tool("tiktok_creator_info", "Retrieve the selected TikTok creator's privacy and interaction options before posting.", {
                "connection_id": connection_id,
            }, [], _tiktok_creator_info,
            required_scopes=("video.publish",)),
            _tool("tiktok_upload", "Direct-post a video to TikTok. Requires a valid creator privacy option and explicit user confirmation.", {
                "connection_id": connection_id, "file_path": string, "caption": string,
                "privacy_level": string,
                "cover_timestamp": integer, "allow_comments": boolean,
                "allow_duet": boolean, "allow_stitch": boolean,
            }, ["file_path", "privacy_level"], _tiktok_upload,
            risk_level="write", requires_approval=True, idempotent=False,
            required_scopes=("video.publish",)),
        ),
    ))
    registry.register(ConnectorManifest(
        key="x", display_name="X",
        description="Publish posts and upload media using the X API.",
        categories=("social", "publishing", "media"),
        auth_methods=("oauth2",),
        tools=(
            _tool("x_status", "Check the selected X account connection.", {
                "connection_id": connection_id,
            }, [], _status(XPlatform),
            required_scopes=("users.read",)),
            _tool("x_upload_media", "Upload media to X.", {"connection_id": connection_id, "file_path": string}, ["file_path"], _x_media,
                risk_level="write", requires_approval=True, idempotent=False,
                required_scopes=("media.write",)),
            _tool("x_create_post", "Create a post on X.", {
                "connection_id": connection_id, "text": string, "media_ids": {"type": "array", "items": string},
                "reply_to": string,
            }, ["text"], _x_post,
            risk_level="write", requires_approval=True, idempotent=False,
            required_scopes=("tweet.write",)),
        ),
    ))

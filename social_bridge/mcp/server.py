"""MCP JSON-RPC server for Social Bridge.

Exposes Social Bridge platform tools via the MCP JSON-RPC protocol.
Compatible with Claude Code's `claude mcp add` command.
"""

import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from social_bridge.platforms.youtube import YouTubePlatform
from social_bridge.platforms.instagram import InstagramPlatform
from social_bridge.platforms.tiktok import TikTokPlatform
from social_bridge.platforms.x import XPlatform
from social_bridge.platforms.facebook import FacebookPlatform

log = logging.getLogger(__name__)


def make_result(msg_id, result):
    """Create a standard MCP result response."""
    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "result": result,
    }


def make_error(msg_id, code, message):
    """Create a standard MCP error response."""
    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": code, "message": message},
    }


def handle_initialize(params):
    protocol_version = (params or {}).get("protocolVersion", "2024-11-05")
    return make_result(
        msg_id=None,
        result={
            "protocolVersion": protocol_version,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "social-bridge", "version": "2.0.0"},
        },
    )


def handle_ping(params):
    return make_result(msg_id=None, result={})


def handle_tools_list(params):
    from social_bridge.mcp.schemas import SCHEMAS
    return make_result(msg_id=None, result={"tools": list(SCHEMAS.values())})


def handle_tools_call(msg):
    p = msg.get("params", {})
    name = p.get("name")
    args = p.get("arguments", {})
    try:
        result = TOOL_EXECUTORS[name](args)
        return make_result(
            msg.get("id"),
            {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]},
        )
    except Exception as e:
        return make_result(
            msg.get("id"),
            {"isError": True, "content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}]},
        )


def _youtube_executor(args):
    platform = YouTubePlatform()
    action = args.get("action", "status")
    if action == "upload":
        return platform.upload_video(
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
    elif action == "set_thumbnail":
        return platform.set_thumbnail(
            video_id=args["video_id"],
            thumbnail_path=args["thumbnail_path"],
        )
    elif action == "status":
        return platform.bridge_status({})
    elif action == "my_videos":
        return platform.my_videos()
    else:
        raise ValueError(f"Unknown YouTube action: {action}")


def _instagram_executor(args):
    platform = InstagramPlatform()
    action = args.get("action", "status")
    if action == "publish_reel":
        return platform.publish_reel(
            video_url=args["video_url"],
            caption=args.get("caption", ""),
            share_to_feed=args.get("share_to_feed", True),
            thumb_offset_ms=args.get("thumb_offset_ms"),
        )
    elif action == "publish_image":
        return platform.publish_image_post(
            image_url=args["image_url"],
            caption=args.get("caption", ""),
            share_to_feed=args.get("share_to_feed", True),
        )
    elif action == "status":
        return platform.bridge_status({})
    else:
        raise ValueError(f"Unknown Instagram action: {action}")


def _tiktok_executor(args):
    platform = TikTokPlatform()
    action = args.get("action", "status")
    if action == "upload":
        return platform.upload_video(
            file_path=args["file_path"],
            caption=args.get("caption", ""),
            privacy_level=args.get("privacy_level", "PUBLIC"),
            cover_timestamp=args.get("cover_timestamp"),
            allow_comments=args.get("allow_comments", True),
            allow_duet=args.get("allow_duet", True),
            allow_stitch=args.get("allow_stitch", True),
        )
    elif action == "status":
        return platform.bridge_status({})
    else:
        raise ValueError(f"Unknown TikTok action: {action}")


def _x_executor(args):
    platform = XPlatform()
    action = args.get("action", "status")
    if action == "upload_media":
        media_id = platform.upload_media(args["file_path"])
        return {"media_id": media_id}
    elif action == "create_post":
        return platform.create_post(
            text=args["text"],
            media_ids=args.get("media_ids"),
            reply_to=args.get("reply_to"),
        )
    elif action == "status":
        return platform.bridge_status({})
    else:
        raise ValueError(f"Unknown X action: {action}")


def _facebook_executor(args):
    platform = FacebookPlatform()
    action = args.get("action", "status")
    if action == "publish_post":
        return platform.publish_post(
            message=args["message"],
            link=args.get("link"),
            picture=args.get("picture"),
        )
    elif action == "publish_photo":
        return platform.publish_photo(
            image_url=args["image_url"],
            caption=args.get("caption", ""),
        )
    elif action == "status":
        return platform.bridge_status({})
    else:
        raise ValueError(f"Unknown Facebook action: {action}")


TOOL_EXECUTORS = {
    "youtube": _youtube_executor,
    "instagram": _instagram_executor,
    "tiktok": _tiktok_executor,
    "x": _x_executor,
    "facebook": _facebook_executor,
    "bridge_status": lambda args: {"status": "ok", "message": "Social Bridge MCP server running"},
}


def main():
    """Main entry point for the MCP server."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            sys.stderr.write(f"Invalid JSON: {e}\n")
            continue

        method = msg.get("method")
        msg_id = msg.get("id")

        if method == "initialize":
            result = handle_initialize(msg.get("params", {}))
        elif method == "ping":
            result = handle_ping(msg.get("params", {}))
        elif method == "tools/list":
            result = handle_tools_list(msg.get("params", {}))
        elif method == "tools/call":
            result = handle_tools_call(msg)
        else:
            result = make_error(msg_id, -32601, f"Method not found: {method}")

        if result is not None:
            sys.stdout.write(json.dumps(result) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
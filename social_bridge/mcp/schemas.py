"""JSON schemas for Social Bridge MCP tools."""

SCHEMAS = {
    "bridge_status": {
        "name": "bridge_status",
        "description": "Which of YouTube/Instagram are connected on this device, and as which account?",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["status"]},
            },
            "required": [],
        },
    },
    "youtube_upload": {
        "name": "youtube_upload",
        "description": "Upload a video file to the signed-in YouTube channel",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string"},
                "title": {"type": "string"},
                "description": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "privacyStatus": {
                    "type": "string",
                    "enum": ["private", "unlisted", "public"],
                },
                "category_id": {"type": "string"},
                "made_for_kids": {"type": "boolean"},
                "published_at": {
                    "type": "string",
                    "description": "RFC3339 datetime to schedule, e.g. 2026-12-12T10:00:00Z",
                },
                "thumbnail_path": {"type": "string"},
            },
            "required": ["file_path", "title"],
        },
    },
    "youtube_set_thumbnail": {
        "name": "youtube_set_thumbnail",
        "description": "Set a custom thumbnail on an uploaded YouTube video",
        "inputSchema": {
            "type": "object",
            "properties": {
                "video_id": {"type": "string"},
                "thumbnail_path": {"type": "string"},
            },
            "required": ["video_id", "thumbnail_path"],
        },
    },
    "youtube_status": {
        "name": "youtube_status",
        "description": "Check YouTube connection and channel",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["status"]},
            },
            "required": [],
        },
    },
    "youtube_my_videos": {
        "name": "youtube_my_videos",
        "description": "List uploaded videos on the connected YouTube channel",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["my_videos"]},
            },
            "required": [],
        },
    },
    "instagram_publish_reel": {
        "name": "instagram_publish_reel",
        "description": "Publish a Reel to the signed-in Instagram professional account",
        "inputSchema": {
            "type": "object",
            "properties": {
                "video_url": {"type": "string"},
                "caption": {"type": "string"},
                "share_to_feed": {"type": "boolean"},
                "thumb_offset_ms": {"type": "integer"},
            },
            "required": ["video_url"],
        },
    },
    "instagram_publish_image": {
        "name": "instagram_publish_image",
        "description": "Publish a static image post to Instagram",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_url": {"type": "string"},
                "caption": {"type": "string"},
                "share_to_feed": {"type": "boolean"},
            },
            "required": ["image_url"],
        },
    },
    "instagram_status": {
        "name": "instagram_status",
        "description": "Check Instagram/Meta connection status",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["status"]},
            },
            "required": [],
        },
    },
    "tiktok_upload": {
        "name": "tiktok_upload",
        "description": "Upload a video to TikTok",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string"},
                "caption": {"type": "string"},
                "privacy_level": {
                    "type": "string",
                    "enum": ["PUBLIC", "MUTUAL_FOLLOW_FRIENDS", "SELF_ONLY"],
                },
                "cover_timestamp": {"type": "integer"},
                "allow_comments": {"type": "boolean"},
                "allow_duet": {"type": "boolean"},
                "allow_stitch": {"type": "boolean"},
            },
            "required": ["file_path"],
        },
    },
    "tiktok_status": {
        "name": "tiktok_status",
        "description": "Check TikTok connection status",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["status"]},
            },
            "required": [],
        },
    },
    "x_upload_media": {
        "name": "x_upload_media",
        "description": "Upload media to X/Twitter",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string"},
            },
            "required": ["file_path"],
        },
    },
    "x_create_post": {
        "name": "x_create_post",
        "description": "Create a post on X/Twitter",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "media_ids": {"type": "array", "items": {"type": "string"}},
                "reply_to": {"type": "string"},
            },
            "required": ["text"],
        },
    },
    "x_status": {
        "name": "x_status",
        "description": "Check X/Twitter connection status",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["status"]},
            },
            "required": [],
        },
    },
    "facebook_publish_post": {
        "name": "facebook_publish_post",
        "description": "Publish a post to Facebook Page",
        "inputSchema": {
            "type": "object",
            "properties": {
                "message": {"type": "string"},
                "link": {"type": "string"},
                "picture": {"type": "string"},
            },
            "required": ["message"],
        },
    },
    "facebook_publish_photo": {
        "name": "facebook_publish_photo",
        "description": "Publish a photo to Facebook Page",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_url": {"type": "string"},
                "caption": {"type": "string"},
            },
            "required": ["image_url"],
        },
    },
    "facebook_status": {
        "name": "facebook_status",
        "description": "Check Facebook/Page connection status",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["status"]},
            },
            "required": [],
        },
    },
}
# MCP Integration

## Register Social Bridge with Claude Code

After cloning the repo, register the MCP server so Claude Code can call its tools:

```bash
claude mcp add --scope local social-bridge \
  -- python3 /path/to/social-bridge/social_bridge/mcp/server.py
```

Then restart Claude Code and verify:

```
"bridge_status"
```

This will return YouTube/Instagram connection info.

## Available MCP Tools

| Tool | Description |
|------|-------------|
| `bridge_status` | Which platforms are connected |
| `youtube_upload` | Upload video to YouTube |
| `youtube_set_thumbnail` | Set YouTube video thumbnail |
| `instagram_publish_reel` | Publish Reel to Instagram |
| `instagram_publish_image` | Publish image post to Instagram |
| `youtube_status` | Check YouTube connection |
| `youtube_my_videos` | List uploaded videos |
| `tiktok_upload` | Upload video to TikTok |
| `x_upload_media` | Upload media to X/Twitter |
| `x_create_post` | Create post on X/Twitter |
| `facebook_publish_post` | Post to Facebook Page |
| `facebook_publish_photo` | Post photo to Facebook Page |

## Example Commands

### Upload to YouTube
```
Upload this mp4 to YouTube unlisted with title "My Fix" and description "AI tutorial"
```

### Publish Instagram Reel
```
Publish this video URL as an Instagram reel with caption "Stop doing X wrong" and share to feed
```

### Check Status
```
What's connected on this device?
```
# Getting Started with Social Bridge

## Installation

```bash
# Option 1: pip install
pip install social-bridge

# Option 2: From source
git clone https://github.com/methaneex-oss/social-bridge
cd social-bridge
pip install -e .

# Option 3: Docker
docker pull ghcr.io/methaneex-oss/social-bridge:latest
```

## One-Time Setup (Free, ~15 minutes)

### YouTube (Y1-Y4)
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project (free)
3. Enable **YouTube Data API v3** under APIs & Services → Library
4. Go to OAuth consent screen → External → add your email as a **Test user**
5. Create OAuth client ID → **Desktop app** → Download JSON
6. Save as `social-bridge/secrets/google_credentials.json`

### Instagram / Meta (M1-M4)
1. Go to [Meta Developers](https://developers.facebook.com)
2. Create a free **Developer app**
3. Save `{"app_id": "...", "app_secret": "..."}` as `social-bridge/secrets/meta_app.json`
4. Your Instagram must be **Creator/Business** linked to a Facebook Page
5. Use [Graph API Explorer](https://developers.facebook.com/tools/explorer/)
6. Add permissions: `pages_show_list`, `pages_read_engagement`, `instagram_basic`,
   `instagram_content_publish`, `business_management`
7. Generate access token and run: `python3 social-bridge/auth_meta.py`
8. Select your Facebook Page with linked Instagram → saves `meta_token.json`

## Quick Start

```bash
# Authenticate
social-bridge auth youtube
social-bridge auth instagram

# Check status
social-bridge status

# Start web UI
social-bridge web

# Or use MCP with Claude Code
# claude mcp add --scope local social-bridge -- python3 /path/to/social-bridge/social_bridge/mcp/server.py
```

## Using MCP with Claude Code

After adding the MCP server, you can use tools like:

- `bridge_status` — check YouTube/Instagram connections
- `youtube_upload` — upload a video to YouTube
- `instagram_publish_reel` — publish a Reel to Instagram
- `youtube_set_thumbnail` — set a custom thumbnail

Example: "Upload this mp4 to YouTube unlisted, and publish it as an Instagram reel with this caption."
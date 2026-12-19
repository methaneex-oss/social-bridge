# Social Bridge — Complete Feature & Capability Inventory

## Overview

Social Bridge is a free, self-hosted social publishing tool that posts to YouTube, Instagram, TikTok, X/Twitter, and Facebook Pages using official APIs. No paid connectors, no subscriptions. Tokens stay on your device (stored in `secrets/`). It runs as a CLI, an MCP server (for Claude Code), and a web dashboard (`social-bridge web`).

## Complete Feature Inventory

### 1. PLATFORM PUBLISHING (5 Platforms)

| Feature | YouTube | Instagram | TikTok | X/Twitter | Facebook Pages |
|---------|---------|-----------|--------|-----------|----------------|
| Publish Video/Reel | ✅ | ✅ | ✅ | ✅ (media) | ✅ |
| Publish Image/Post | ✅ | ✅ | — | ✅ | ✅ |
| Publish Threads | — | — | — | ✅ | — |
| Schedule Posts | ✅ (publishAt) | ✅ | — | — | — |
| Set Custom Thumbnail | ✅ | ✅ (thumb_offset) | ✅ (cover_timestamp) | — | — |
| Caption/Description | ✅ | ✅ | ✅ | ✅ | ✅ |
| Privacy Settings | ✅ | — | ✅ (public/friends/private) | — | — |
| Comments Allowed | — | — | ✅ toggle | — | — |
| Duet/Stitch Allowed | — | — | ✅ toggle | — | — |
| Share to Feed | — | ✅ | — | — | — |
| Get My Videos | ✅ | — | — | — | — |
| Get Media Status | — | ✅ | — | — | — |

### 2. COMMENT AUTOMATION (Instagram)
- Monitor comments on recent media posts
- Keyword-triggered auto-reply (comment "free" → auto-reply "Check your DMs")
- Auto-send DM resource after reply
- Follow-gate: only reward users who follow target handle
- Comment deduplication
- Configurable comment/media scan limits

### 3. AI PROVIDERS (20+ Models)

| Provider | Free Models | Default | API Key Required |
|----------|------------|---------|------------------|
| OpenRouter | ✅ | llama-3.1-8b-instruct:free | Yes |
| Groq | ✅ | llama-3.1-8b-instant | Yes |
| Ollama | ✅ (local) | llama3.1:8b | No |
| OpenAI | ✅ | gpt-3.5-turbo | Yes |
| Anthropic (Claude) | ✅ | claude-3-haiku | Yes |
| Google Gemini | ✅ | gemini-1.5-flash | Yes |
| DeepSeek | ✅ | deepseek-chat | Yes |
| Mistral AI | ✅ | mistral-tiny | Yes |
| Cohere | ✅ | command-light | Yes |
| Perplexity | ✅ | sonar-small-chat | Yes |
| AI21 Labs | ✅ | j2-light | Yes |
| Hugging Face | ✅ | gpt2 | Yes |
| Together AI | ✅ | Meta-Llama-3.1-8B-Instruct-Turbo | Yes |
| xAI (Grok) | ✅ | grok-beta | Yes |
| NVIDIA NIM | ✅ | meta/llama-3.1-8b-instruct | Yes |
| Replicate | — | — | Yes |
| AnyScale | — | — | Yes |
| Cloudflare Workers AI | ✅ | @cf/meta/llama-3.1-8b-instruct | Yes |
| Aleph Alpha | ✅ | luminous-base | Yes |
| Fireworks AI | ✅ | llama-v3-8b-instruct | Yes |
| Baseten | — | — | Yes |
| Predibase | — | — | Yes |

AI features:
- Dynamic free-default model selection (loads free model automatically when key connected)
- Connected-key detection (checks secrets/{provider}_key.json)
- User-friendly error messages (no raw 429/503 codes)

### 4. MCP SERVER (Claude Code Integration)
Tools: bridge_status, youtube_upload, youtube_set_thumbnail, youtube_status, youtube_my_videos, instagram_publish_reel, instagram_publish_image, instagram_status, tiktok_upload, tiktok_status, x_upload_media, x_create_post, x_status, facebook_publish_post, facebook_publish_photo, facebook_status.

### 5. CLI COMMANDS
- `status` — Check YouTube + Instagram connection
- `auth <platform>` — OAuth setup
- `analyze <title>` — AI title analysis (heuristic or real AI)
- `titles <topic>` — Generate viral title suggestions
- `compare` — Social Bridge vs OOTTO/Composio
- `upload youtube <file> <title>` — Upload video

### 6. WEB DASHBOARD
- `social-bridge web` → http://localhost:8787
- Sections: Overview, Features, Pricing, Setup
- Sidebar navigation, dark theme, responsive
- API endpoints: /api/status, /api/health, /api/youtube/status, /api/instagram/status, /api/tiktok/status, /api/x/status, /api/features

### 7. KEY STRENGTHS vs OOTTO/Composio
- $0/month vs $29–99/month
- Self-hosted: you control quota
- Tokens stay on your device
- No subscriptions — forever free
- Official APIs only

### 8. PROJECT STRUCTURE
```
social-bridge/
├── social_bridge/
│   ├── bridge_lib.py           # HTTP helper, OAuth token mgmt
│   ├── platforms/              # youtube.py, instagram.py, tiktok.py, x.py, facebook.py
│   ├── core/                   # engine.py (jobs), keyword_automation.py
│   ├── mcp/                    # server.py, schemas.py
│   ├── cli/                    # main.py, providers.py, ai_features.py, colors.py, ui.py
│   └── web/                    # server.py + static/index.html
├── docs/                      # api.md, getting-started.md, mcp.md, quota-guide.md
├── pyproject.toml
├── README.md
└── LICENSE (MIT)
```

This is everything Social Bridge can do right now.

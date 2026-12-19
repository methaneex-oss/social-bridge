# Social Bridge — Complete Description & File Inventory

## What is Social Bridge?

Social Bridge is a **free, self-hosted social publishing tool** that posts to YouTube, Instagram, TikTok, X/Twitter, and Facebook Pages using **official APIs only**. No paid connectors, no subscriptions, no middlemen. Tokens stay on your device (stored in `secrets/`). It runs as:

1. **CLI** — `social-bridge` command
2. **MCP Server** — for Claude Code integration
3. **Web Dashboard** — `social-bridge web` → http://localhost:8787

## Complete File Inventory

### Root Level
| File | Purpose |
|------|---------|
| `pyproject.toml` | Python package config (name, version, dependencies, scripts) |
| `README.md` | Project overview, quick start, feature matrix |
| `LICENSE` | MIT License |
| `.gitignore` | Excludes secrets/, __pycache__, uploads/, data/, dist/, .env |

### Core Library (`social_bridge/`)
| File | Purpose |
|------|---------|
| `social_bridge/__init__.py` | Package init |
| `social_bridge/bridge_lib.py` | **Core HTTP helper** — curl-backed requests, OAuth token management, secrets loading/saving (`google_credentials.json`, `google_token.json`, `meta_app.json`, `meta_token.json`, `tiktok_token.json`, `x_token.json`, AI provider keys) |

### Platform Connectors (`social_bridge/platforms/`)
| File | Platform | Key Methods |
|------|----------|-------------|
| `youtube.py` | YouTube | `upload_video()` (resumable chunked), `set_thumbnail()`, `bridge_status()`, `my_videos()` |
| `instagram.py` | Instagram (Meta Graph API v21) | `publish_reel()`, `publish_image_post()`, `get_media_status()`, `get_recent_media()`, `get_comments()`, `reply_to_comment()`, `send_dm()`, `_is_user_following_target()` |
| `tiktok.py` | TikTok | `upload_video()`, `bridge_status()` |
| `x.py` | X/Twitter (API v2) | `upload_media()` (chunked for >5MB), `create_post()`, `create_thread()` |
| `facebook.py` | Facebook Pages | `publish_post()`, `publish_photo()` |
| `__init__.py` | Package init | |

### Core Engine (`social_bridge/core/`)
| File | Purpose |
|------|---------|
| `engine.py` | **Publish job engine** — job queue, retries, status tracking, JSON persistence (`data/jobs.json`) |
| `keyword_automation.py` | **Comment automation** — keyword rules, auto-reply, auto-DM, follow-gate, deduplication, continuous polling |

### MCP Server (`social_bridge/mcp/`)
| File | Purpose |
|------|---------|
| `server.py` | **MCP JSON-RPC server** — stdio transport, exposes 15+ tools to Claude Code |
| `schemas.py` | **Tool schemas** — all tool definitions with input validation |

**MCP Tools (15+):**
- `bridge_status` — check all platform connections
- `youtube_upload` — upload video to YouTube
- `youtube_set_thumbnail` — set custom thumbnail
- `youtube_status` — YouTube connection check
- `youtube_my_videos` — list uploaded videos
- `instagram_publish_reel` — publish IG Reel
- `instagram_publish_image` — publish IG Post
- `instagram_status` — Instagram connection check
- `tiktok_upload` — upload TikTok video
- `tiktok_status` — TikTok connection check
- `x_upload_media` — upload X media
- `x_create_post` — create X post
- `x_status` — X connection check
- `facebook_publish_post` — publish FB post
- `facebook_publish_photo` — publish FB photo
- `facebook_status` — FB connection check

### CLI (`social_bridge/cli/`)
| File | Purpose |
|------|---------|
| `main.py` | **CLI entry point** — commands: `status`, `auth`, `analyze`, `titles`, `compare`, `upload` |
| `providers.py` | **20+ AI providers** — OpenRouter, Groq, Ollama, OpenAI, Anthropic, Google, DeepSeek, Mistral, Cohere, Perplexity, AI21, Hugging Face, Together AI, xAI, NVIDIA NIM, Replicate, AnyScale, Cloudflare Workers AI, Aleph Alpha, Fireworks AI, Baseten, Predibase |
| `ai_features.py` | **AI title analysis** — heuristic + real AI (OpenAI/Anthropic), viral title generator, OOTTO comparison |
| `colors.py` | Terminal color/formatting helpers |
| `ui.py` | CLI animations, tables, progress bars |
| `__init__.py` | Package init |

### Web Dashboard (`social_bridge/web/`)
| File | Purpose |
|------|---------|
| `server.py` | **HTTP server** — ThreadingHTTPServer, serves static UI + API endpoints: `/`, `/api/status`, `/api/health`, `/api/youtube/status`, `/api/instagram/status`, `/api/tiktok/status`, `/api/x/status`, `/api/features`, POST endpoints for upload/reel/post |
| `static/index.html` | **Professional UI** — sidebar nav (Overview, Features, Pricing, Setup), dark theme, responsive, OAuth buttons |

### Documentation (`docs/`)
| File | Purpose |
|------|---------|
| `api.md` | API reference |
| `getting-started.md` | Setup guide |
| `mcp.md` | MCP integration docs |
| `quota-guide.md` | Quota increase guide |
| `platforms/youtube.md` | YouTube setup |
| `platforms/instagram.md` | Instagram setup |

### Web App Project (`web-app/`)
| File | Purpose |
|------|---------|
| `package.json` | TypeScript/React/Vite project config |
| `tsconfig.json` | TypeScript config |
| `README.md` | Feature inventory |
| `SOCIAL-BRIDGE-DESCRIPTION.md` | This file |

## Features Summary

### Platform Publishing (5 Platforms)
- YouTube: videos/shorts, thumbnails, scheduling, list my videos
- Instagram: Reels, posts, comment automation, DMs, follow-gate
- TikTok: videos, privacy settings, comments/duet/stitch toggles
- X/Twitter: posts, threads, media upload (chunked >5MB)
- Facebook Pages: posts, photos

### Comment Automation (Instagram)
- Keyword-triggered auto-reply
- Auto-DM resource delivery
- Follow-gate enforcement (only reward followers)
- Deduplication, continuous polling

### AI Providers (20+)
OpenRouter, Groq, Ollama, OpenAI, Anthropic, Google, DeepSeek, Mistral, Cohere, Perplexity, AI21, Hugging Face, Together AI, xAI, NVIDIA NIM, Replicate, AnyScale, Cloudflare Workers AI, Aleph Alpha, Fireworks AI, Baseten, Predibase

### MCP Server
15+ tools for Claude Code integration

### CLI
7 commands: status, auth, analyze, titles, compare, upload

### Web Dashboard
Professional multi-page UI with sidebar navigation, dark theme, API endpoints

## Architecture

```
User → CLI / MCP / Web Dashboard
     ↓
Platform Connector (YouTube/IG/TikTok/X/FB)
     ↓
Official API (YouTube Data v3 / Meta Graph v21 / TikTok API / X API v2 / FB Graph)
     ↓
Response → UI
```

## Key Strengths vs OOTTO/Composio
- **$0/month** vs $29–99/month
- **Self-hosted** — you control quota
- **Tokens stay on your device** — never leave your infrastructure
- **No subscriptions** — forever free
- **Official APIs only** — no scraping, no hacks

## Quick Start
```bash
pip install social-bridge
social-bridge auth youtube      # one-time OAuth
social-bridge auth instagram    # one-time OAuth
social-bridge web               # opens http://localhost:8787
```

## File Locations
- **Main repo:** `/storage/emulated/0/social-bridge/`
- **Mirror:** `/mnt/sdcard/social-bridge/`
- **Web app:** `/storage/emulated/0/social-bridge/web-app/`
- **GitHub:** https://github.com/methaneex-oss/social-bridge

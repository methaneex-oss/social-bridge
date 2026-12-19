# Social Bridge — Complete Description & Feature Inventory

## What is Social Bridge?

Social Bridge is a **free, self-hosted social publishing tool** that posts to YouTube, Instagram, TikTok, X/Twitter, and Facebook Pages using **official APIs only**. No paid connectors, no subscriptions, no middlemen. Tokens stay on your device (stored in `secrets/`).

## Complete Feature Inventory

### 1. PLATFORM PUBLISHING (5 Platforms)

| Feature | YouTube | Instagram | TikTok | X/Twitter | Facebook Pages |
|---------|---------|-----------|--------|-----------|----------------|
| Publish Video/Reel | ✅ | ✅ | ✅ | ✅ (media) | ✅ |
| Publish Image/Post | ✅ | ✅ | — | ✅ | ✅ |
| Publish Threads | — | — | — | ✅ | — |
| Schedule Posts | ✅ (publishAt) | ✅ | — | — | — |
| Set Custom Thumbnail | ✅ | ✅ | ✅ | — | — |
| Caption/Description | ✅ | ✅ | ✅ | ✅ | ✅ |
| Privacy Settings | ✅ | — | ✅ | — | — |
| Hashtags/AI Caption | ✅ | ✅ | ✅ | ✅ | ✅ |
| Auto Hashtag Generation | ✅ | ✅ | ✅ | ✅ | ✅ |

### 2. AI PROVIDERS (20+ Models)

| Provider | Free Models | Default Model | API Key Required |
|----------|------------|---------------|------------------|
| OpenRouter | ✅ | llama-3.1-8b-instruct:free | Yes |
| Groq | ✅ | llama-3.1-8b-instant | Yes |
| Ollama | ✅ (local) | llama3.1:8b | **No** |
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

AI Features:
- Dynamic free-default model selection (loads free model automatically when key connected)
- Connected-key detection (checks secrets/{provider}_key.json)
- User-friendly error messages (no raw 429/503 codes)
- Auto caption generation for posts
- Auto hashtag generation
- AI title optimization

### 3. COMMENT AUTOMATION (Instagram)
- Monitor comments on recent media posts
- Keyword-triggered auto-reply (comment "free" → auto-reply "Check your DMs")
- Auto-send DM resource after reply
- Follow-gate: only reward users who follow target handle
- Comment deduplication

### 4. MCP SERVER (Claude Code Integration)
15+ tools for Claude Code integration across all platforms.

### 5. CLI COMMANDS
- `status`, `auth`, `analyze`, `titles`, `compare`, `upload`

### 6. WEB DASHBOARD
- `social-bridge web` → http://localhost:8787
- Sections: Overview, Features, Pricing, Setup, AI Providers, Scheduling

### 7. KEY STRENGTHS vs OOTTO/Composio
- $0/month vs $29–99/month
- Self-hosted: you control quota
- Tokens stay on your device
- No subscriptions — forever free
- Official APIs only

### 8. FILE STRUCTURE
```
social-bridge/
├── social_bridge/
│   ├── bridge_lib.py           # HTTP helper, OAuth token mgmt, secrets
│   ├── platforms/              # youtube, instagram, tiktok, x, facebook
│   ├── core/                   # engine.py (jobs), keyword_automation.py
│   ├── mcp/                    # server.py, schemas.py
│   ├── cli/                    # main.py, providers.py, ai_features.py, colors.py, ui.py
│   └── web/                    # server.py + static/index.html
├── docs/
├── pyproject.toml
├── README.md
└── LICENSE (MIT)
```

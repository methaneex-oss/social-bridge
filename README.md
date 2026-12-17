# Social Bridge — Free, Open-Source Social Publishing

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/docker-ready-blue.svg)](https://docker.com)

> **Post to YouTube, Instagram, TikTok, X/Twitter, and Facebook Pages from your own device via official APIs — no paid connectors, no subscriptions, no middlemen.**

Social Bridge is a self-hosted, privacy-first alternative to paid social automation platforms like OOTTO and Composio. Run it locally, on a VPS, or in Docker. Your tokens never leave your infrastructure.

---

## ✨ Features

| Capability | YouTube | Instagram | TikTok | X/Twitter | Facebook Pages |
|------------|:-------:|:---------:|:------:|:---------:|:--------------:|
| **Publish Video/Reel** | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Publish Image/Post** | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Schedule Posts** | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Set Thumbnail** | ✅ | — | ✅ | ✅ | ✅ |
| **Analytics/Insights** | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Comment Management** | ✅ | ✅ | — | ✅ | ✅ |
| **MCP Server (Claude Code)** | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Web Dashboard** | ✅ | ✅ | ✅ | ✅ | ✅ |
| **CLI** | ✅ | ✅ | ✅ | ✅ | ✅ |

---

## 🚀 Quick Start

### Option 1: Docker (Recommended)
```bash
docker run -d \
  --name social-bridge \
  -p 8787:8787 \
  -v ./data:/app/data \
  -v ./secrets:/app/secrets \
  ghcr.io/methaneex-oss/social-bridge:latest
```

### Option 2: Local Install
```bash
pip install social-bridge
social-bridge auth youtube    # one-time OAuth
social-bridge auth instagram  # one-time OAuth
social-bridge web             # opens http://localhost:8787
```

### Option 3: From Source
```bash
git clone https://github.com/methaneex-oss/social-bridge
cd social-bridge
pip install -e .
social-bridge auth youtube
social-bridge web
```

---

## 🎯 Use Cases

- **Content Creators**: Schedule a week of Shorts/Reels/TikToks from one dashboard
- **Developers**: Add social publishing to your app via MCP or REST API
- **Agencies**: Manage multiple client accounts from your own infrastructure
- **AI Workflows**: Let Claude Code publish directly via MCP tools

---

## 🔐 Security & Privacy

- **Zero Telemetry**: No tracking, no analytics, no phone-home
- **Local-First**: Tokens stored encrypted in `./secrets/` — never leave your device
- **Official APIs Only**: Uses Google YouTube Data API v3, Meta Graph API, TikTok API, X API v2, Facebook Graph API
- **Open Source**: Audit every line at `github.com/methaneex-oss/social-bridge`

---

## 📖 Documentation

- [Getting Started](docs/getting-started.md)
- [Platform Setup Guides](docs/platforms/)
- [MCP Integration](docs/mcp.md)
- [Web Dashboard](docs/web-dashboard.md)
- [CLI Reference](docs/cli.md)
- [Docker Deployment](docs/docker.md)
- [API Reference](docs/api.md)

---

## 🤝 Contributing

PRs welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

---

## ⭐ Star History

If Social Bridge saves you from a subscription, please star the repo!

[![Star History Chart](https://api.star-history.com/svg?repos=methaneex-oss/social-bridge&type=Date)](https://star-history.com/#methaneex-oss/social-bridge&Date)
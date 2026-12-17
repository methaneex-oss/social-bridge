# REST API Reference

The Web UI exposes a REST API at `http://localhost:8787/api/`.

## Endpoints

### Status
- `GET /api/status` — Platform connection status

### YouTube
- `POST /api/youtube/upload` — Upload video (multipart/form-data or JSON)
- `POST /api/youtube/thumbnail` — Set thumbnail
- `GET /api/youtube/videos` — List uploaded videos

### Instagram
- `POST /api/instagram/reel` — Publish Reel
- `POST /api/instagram/image` — Publish image post

### Job Management
- `GET /api/jobs` — List all jobs
- `GET /api/jobs/{job_id}` — Get job status

### Search
- `GET /api/youtube/search?q=query&maxResults=10` — Search YouTube videos

### Chat/Inbox
- `GET /api/chat` — Get chat history
- `POST /api/chat` — Send message
- `POST /api/inbox` — Upload screenshot for Claude
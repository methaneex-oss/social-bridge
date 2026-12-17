# YouTube API Quota Guide

## Quick Facts

| Metric | Value |
|--------|-------|
| **Default daily quota** | 10,000 units |
| **Cost per video upload** | ~1,600 units |
| **Free daily uploads** | ~6 videos |
| **Cost to increase** | $0 — it's free! |

---

## How to Request More Quota (Free)

### Step 1: Go to Google Cloud Console
Open [Google Cloud Console → APIs & Services → Quotas](https://console.cloud.google.com/apis/api/youtube.googleapis.com/quotas)

### Step 2: Find YouTube Data API v3
Search for "YouTube Data API v3" in the quotas list.

### Step 3: Request Increase
Click the **edit icon** next to "Queries per day" → **Request quota increase**

### Step 4: Fill the Form
```
Service: YouTube Data API v3
Quota: Queries per day
New limit: [your target, e.g., 50000]
Justification:
```
**Example justification:**
> "I'm building a social media management tool (Social Bridge) that helps creators publish educational content to YouTube. Current 10,000 units/day limits us to 6 uploads/day. Our users publish 20-30 educational Shorts/Reels daily. We use official API, respect rate limits, and content complies with YouTube policies."

### Step 5: Submit
- **Response time:** 1-3 business days
- **Approval email** → quota auto-increases

---

## Quota Costs Breakdown

| Operation | Units |
|-----------|-------|
| `videos.insert` (upload) | 1,600 |
| `videos.update` (metadata) | 50 |
| `videos.list` | 1 |
| `channels.list` | 1 |
| `thumbnails.set` | 1 |
| `playlistItems.insert` | 50 |

---

## Tips for Approval

✅ **DO:**
- Explain your legitimate use case clearly
- Mention you're using official YouTube Data API v3
- Note you're not automating spam/bulk uploads
- Show you have OAuth verification (or plan to)
- Reference your published app/website

❌ **DON'T:**
- Say "I need unlimited quota"
- Use vague justifications like "testing"
- Mention botting, scraping, or policy violations

---

## Multi-Account Strategy

If you hit limits, Social Bridge supports **multiple YouTube channels**:

```bash
# Each Google Cloud project gets its own 10k quota
social-bridge auth youtube  # Channel 1
social-bridge auth youtube  # Channel 2 (separate project)
```

Each project = fresh 10,000 units/day!

---

## Monitoring in Social Bridge

```bash
# Check your current quota usage
social-bridge quota status

# Get alert when approaching limit
social-bridge quota watch --threshold 80%
```

---

## FAQ

**Q: Can I pay Google for more quota?**
A: No — YouTube Data API is free. Quota increases are free requests, not paid upgrades.

**Q: What if my request is denied?**
A: Common reasons: unclear use case, new project without history, suspected policy violation. Re-apply with better justification.

**Q: How many uploads with 50,000 quota?**
A: ~31 videos/day (1,600 units each)

**Q: Does Social Bridge track quota?**
A: Yes — each upload response includes remaining quota. CLI command `social-bridge quota status` shows it.

**Q: Can I schedule uploads to avoid limits?**
A: Yes! Use `published_at` parameter to schedule — counts against quota on publish day, not upload day.

---

## Useful Links

- [YouTube API Quota Calculator](https://developers.google.com/youtube/v3/determine_quota_cost)
- [Quota Increase Form](https://console.cloud.google.com/apis/api/youtube.googleapis.com/quotas)
- [API Policies](https://developers.google.com/youtube/terms/developer-policies)
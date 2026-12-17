# YouTube Setup

## Y1. Create Google Cloud Project
Go to https://console.cloud.google.com and create a new project.

## Y2. Enable YouTube Data API v3
APIs & Services → Library → Search "YouTube Data API v3" → Enable.

## Y3. OAuth Consent Screen
OAuth consent screen → External → Your email → Add your email as a **Test user**.

## Y4. Create OAuth Credentials
Credentials → Create Credentials → OAuth client ID → **Desktop app** → Download JSON.

Save as: `social-bridge/secrets/google_credentials.json`

Then run: `social-bridge auth youtube`

## Quota
Free tier: 10,000 units/day. One upload costs ~1,600 units ≈ 6 uploads/day.
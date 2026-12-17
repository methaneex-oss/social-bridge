# Instagram / Meta Setup

## M1. Create Meta Developer App
Go to https://developers.facebook.com → Create App → Consumer.

## M2. Save App Credentials
Save `{"app_id": "...", "app_secret": "..."}` as `social-bridge/secrets/meta_app.json`.

## M3. Instagram Requirements
Your Instagram must be **Creator/Business** and linked to a Facebook Page.
IG Settings → Accounts Centre → Link Facebook Page.

## M4. Generate Token
Use [Graph API Explorer](https://developers.facebook.com/tools/explorer/)
→ Choose your app → Add permissions:
- `pages_show_list`
- `pages_read_engagement`
- `instagram_basic`
- `instagram_content_publish`
- `business_management`

Generate access token → run `social-bridge auth instagram` → select Page → saves `meta_token.json`.

Token lasts ~60 days. Re-run to renew free.
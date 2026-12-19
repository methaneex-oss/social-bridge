# Provider connector requirements and references

This document records provider-specific requirements relevant to the current experimental connector adapters. A configured OAuth endpoint is not proof that the provider has approved the app or granted the required scopes.

## YouTube

The current adapter uses YouTube Data API v3 for resumable video uploads, thumbnails, channel status, and recent uploaded videos.

OAuth scopes commonly required by these operations:
- `https://www.googleapis.com/auth/youtube.upload`
- `https://www.googleapis.com/auth/youtube.readonly`

Official references:
- https://developers.google.com/youtube/v3/guides/using_resumable_upload_protocol
- https://developers.google.com/youtube/v3/docs/videos/insert
- https://developers.google.com/youtube/v3/docs/thumbnails/set
- https://developers.google.com/youtube/v3/docs/channels/list

The adapter now uses the HTTP response status and acknowledged byte range for resumable uploads. It uses `selfDeclaredMadeForKids` for the writable self-declaration field. Real uploads still require a valid Google OAuth client, granted scopes, quota, and provider-backed verification.

For automatic account discovery, the generic OAuth identity resolver can use:
- `ACCOUNT_INFO_URL=https://www.googleapis.com/youtube/v3/channels?part=id%2Csnippet&mine=true`
- `ACCOUNT_ID_JSON_PATH=items.0.id`
- `ACCOUNT_LABEL_JSON_PATH=items.0.snippet.title`

The authenticated `channels.list` call requires OAuth and an applicable YouTube scope. Social Bridge enforces the exact stored scope per tool: `https://www.googleapis.com/auth/youtube.readonly` for channel reads, `https://www.googleapis.com/auth/youtube.upload` for uploads, and `https://www.googleapis.com/auth/youtube.force-ssl` for thumbnail updates. See the [official channels.list reference](https://developers.google.com/youtube/data/reference/rest/v3/channels/list) and [YouTube authorization guide](https://developers.google.com/youtube/data/guides/authentication).

## Instagram / Meta

The current adapter is still based on the Meta Graph API Facebook Login/Page Access Token structure. It requires an Instagram professional account linked to a Facebook Page and a Page Access Token with the relevant permissions.

Typical permission families include:
- `instagram_basic`
- `instagram_content_publish`
- `instagram_manage_comments`
- `instagram_manage_messages`
- relevant Page permissions such as `pages_show_list` and `pages_read_engagement`

Official references:
- https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/
- https://developers.facebook.com/docs/instagram-platform/content-publishing/
- https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/comments/

Automated Instagram Page discovery and Page Access Token exchange have not yet been migrated into the generic OAuth connection lifecycle. The separately documented manual encrypted Page-token connection path is supported. Follow-list lookup is not exposed by the supported Graph API path used here; Social Bridge disables follow-gated automation rather than guessing.

## Instagram / Meta

Instagram publishing now supports an encrypted Page Access Token connection. This is a manual connection path, not a completed Meta OAuth/Page-discovery flow.

1. In Meta's developer tooling, obtain a Page Access Token for the Facebook Page linked to the target Instagram professional account.
2. Obtain the linked Instagram professional account ID.
3. Store the Page Access Token without putting it in shell history:

```bash
export META_PAGE_ACCESS_TOKEN="your-page-access-token"
social-bridge connections add-api-key instagram --account-id INSTAGRAM_PRO_ACCOUNT_ID --credential-env META_PAGE_ACCESS_TOKEN --account-label @creator --scopes instagram:basic,instagram:content_publish
```

The Instagram adapter retrieves the Page token from the encrypted connection store and uses the supplied Instagram professional account ID. Social Bridge enforces the local labels `instagram:basic` for account status and `instagram:content_publish` for publishing. These labels are operator-declared; the first real Graph API call is what verifies the token's actual permissions. Page discovery, OAuth consent, token exchange/refresh, and provider-side revocation remain incomplete. Direct-message support also needs the Page ID and additional Meta permissions and is not exposed as a tool.

Official references:
- https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/
- https://developers.facebook.com/docs/graph-api/

## TikTok

The current adapter uses Content Posting API v2 direct video posts:
1. Query creator information and available privacy options.
2. Require explicit user confirmation for the post.
3. Initialize a direct post with `video.publish`.
4. Upload the file to TikTok's returned HTTPS upload URL in chunks.
5. Poll the returned `publish_id` until TikTok confirms `PUBLISH_COMPLETE` or reports failure.

Relevant scopes:
- `video.publish`
- `user.info.basic` where required by the creator information query.

Official references:
- https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post
- https://developers.tiktok.com/docs/en/content-posting-api-media-transfer-guide
- https://developers.tiktok.com/docs/en/content-posting-api-reference-get-video-status

TikTok requires the app to have the Content Posting API product and the appropriate review/approval. Creator privacy options must be queried; the connector does not assume that a universal privacy enum is valid for every account. A pending status is never reported as a completed publication.

For automatic account discovery, use:
- `ACCOUNT_INFO_URL=https://open.tiktokapis.com/v2/user/info/?fields=open_id,display_name`
- `ACCOUNT_ID_JSON_PATH=data.user.open_id`
- `ACCOUNT_LABEL_JSON_PATH=data.user.display_name`

The endpoint requires the user-info scope `user.info.basic`. The creator-info and upload tools require `video.publish`. Configure `SOCIAL_BRIDGE_TIKTOK_OAUTH_SCOPE_SEPARATOR=comma` because TikTok's authorization request expects comma-separated scopes. See TikTok's [Get User Info reference](https://developers.tiktok.com/docs/en/tiktok-api-v2-get-user-info).

## X

The current adapter uses X API v2 for:
- `GET /2/users/me` account verification;
- `POST /2/media/upload/initialize`;
- `POST /2/media/upload/{id}/append` multipart chunks;
- `POST /2/media/upload/{id}/finalize`;
- media processing status polling;
- `POST /2/tweets`.

Relevant OAuth 2.0 user-context scopes include:
- `users.read`
- `tweet.read`
- `tweet.write`

- `offline.access` when refresh tokens are needed.

Official references:
- https://docs.x.com/x-api/media/quickstart/media-upload-chunked
- https://docs.x.com/x-api/media/get-media-upload-status
- https://docs.x.com/x-api/posts/manage-tweets/introduction
- https://docs.x.com/fundamentals/authentication/oauth-2-0/authorization-code

The adapter returns a post ID and does not invent a public post URL. Current provider access tiers, quotas, and permissions must be verified for the actual app and user.

For automatic account discovery, use:
- `ACCOUNT_INFO_URL=https://api.x.com/2/users/me`
- `ACCOUNT_ID_JSON_PATH=data.id`
- `ACCOUNT_LABEL_JSON_PATH=data.name`

Social Bridge enforces `users.read` for account status, `media.write` for media upload, and `tweet.write` for post creation. See the [official authenticated user lookup sample](https://github.com/xdevplatform/samples/blob/main/python/users/get_users_me.py).

## GitHub

The first non-social connector uses the GitHub REST API with an encrypted API-key connection. It currently exposes read-only operations:
- `GET /user` for the authenticated account profile;
- `GET /user/repos` for repositories accessible to that account.

Store a personal access token using the CLI without putting the secret in shell history or process arguments:

```bash
export GITHUB_TOKEN="your-token"
social-bridge connections add-api-key github --account-id my-github-account --credential-env GITHUB_TOKEN
```

The returned connection ID is passed to GitHub tools as `connection_id`. Include the local scope labels `github:user:read` and `github:repo:read` when creating the connection; Social Bridge enforces these labels per tool. They are operator-declared permission labels, not provider-verified GitHub permission introspection. Trusted connector code retrieves the key through `ConnectionStore.get_api_key(connection_id)`; the credential is never exposed in tool schemas, connection metadata, or audit events. Use the minimum permissions required by the selected token type and operations. GitHub write operations are intentionally not exposed until a real user-approval policy exists.

Official references:
- https://docs.github.com/en/rest/users/users#get-the-authenticated-user
- https://docs.github.com/en/rest/repos/repos#list-repositories-for-the-authenticated-user
- https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens

## Verification rule

For each connector operation, maintain separate evidence for:
- implemented source;
- contract tests;
- provider sandbox or test-account execution;
- independent behavioral verification;
- accepted capability.

A successful local mock is not evidence of a successful live provider operation.

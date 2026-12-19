# Getting Started

This guide sets up the current backend foundation. Social Bridge is an integration platform in active development, not a finished Composio replacement yet.

## Install from source

Requires Python 3.10 or newer.

```bash
git clone https://github.com/methaneex-oss/social-bridge.git
cd social-bridge
python -m pip install -e .
```

## Configure credential encryption

Generate a Fernet master key:

```bash
social-bridge security generate-key
```

Store the value in a trusted secret manager or the process environment as `SOCIAL_BRIDGE_MASTER_KEY`. Do not commit it or write it into the repository. Losing it makes encrypted credentials unrecoverable.

The same key protects OAuth PKCE state and connection tokens, and encrypted background job arguments/results/errors.

## Configure a connector's OAuth 2.0 settings

For a connector named `youtube`, configure:

- `SOCIAL_BRIDGE_YOUTUBE_OAUTH_CLIENT_ID`
- `SOCIAL_BRIDGE_YOUTUBE_OAUTH_AUTHORIZATION_URL`
- `SOCIAL_BRIDGE_YOUTUBE_OAUTH_TOKEN_URL`
- `SOCIAL_BRIDGE_YOUTUBE_OAUTH_REDIRECT_URI`
- `SOCIAL_BRIDGE_YOUTUBE_OAUTH_SCOPES` (comma-separated)
- `SOCIAL_BRIDGE_YOUTUBE_OAUTH_CLIENT_SECRET` where required
- `SOCIAL_BRIDGE_YOUTUBE_OAUTH_TOKEN_AUTH_METHOD` (`client_secret_post`, `client_secret_basic`, or `none`)
- `SOCIAL_BRIDGE_YOUTUBE_OAUTH_PKCE` (defaults to true)
- `SOCIAL_BRIDGE_YOUTUBE_OAUTH_ACCOUNT_INFO_URL` (optional authenticated profile endpoint)
- `SOCIAL_BRIDGE_YOUTUBE_OAUTH_ACCOUNT_ID_JSON_PATH` (required with account info URL, e.g. `items.0.id`)
- `SOCIAL_BRIDGE_YOUTUBE_OAUTH_ACCOUNT_LABEL_JSON_PATH` (optional display-name path)

Authorization and token endpoints must use HTTPS. Redirect URIs must use HTTPS or loopback HTTP for local development.

Start authorization:

```bash
social-bridge auth begin youtube
```

Open the returned authorization URL. Complete authorization with the callback code and the same state:

```bash
social-bridge auth complete youtube --state STATE --code CODE --account-id PROVIDER_ACCOUNT_ID
```

The account ID can be supplied manually, or discovered automatically when the connector's authenticated profile endpoint and JSON paths are configured. Generic OAuth does not define a common account-profile endpoint. Refresh a connection with:

```bash
social-bridge auth refresh youtube CONNECTION_ID
```

YouTube, TikTok, and X token lookup reads encrypted OAuth connection credentials. Instagram publishing supports an encrypted manually supplied Meta Page Access Token and explicit `connection_id`; automated Meta OAuth consent, Page/Instagram account discovery, and token refresh remain incomplete. Legacy plaintext token files are not loaded. Reconnect existing accounts using the new OAuth/connection flow before removing old files.

## Add an API-key connection

Put the provider key in an environment variable rather than a command-line argument:

```bash
export GITHUB_TOKEN="your-provider-key"
social-bridge connections add-api-key github --account-id github-user --credential-env GITHUB_TOKEN --scopes github:user:read,github:repo:read
social-bridge connections list --connector github
```

The CLI reads the secret from the named environment variable, stores it encrypted, and prints only connection metadata. For remote setup, use `POST /api/v1/connections` over HTTPS with a scoped `connections` API key. Connector executors can retrieve the secret with `ConnectionStore.get_api_key(connection_id)`; never put credentials into tool schemas or agent-visible results.

## Discover tools

```bash
social-bridge connectors list
social-bridge tools search upload
social-bridge tools schema youtube_upload
```

A listed tool is a registered adapter, not proof of live provider authorization. YouTube, TikTok, and X tools accept `connection_id` to select a specific account. Retrieve IDs using `social-bridge connections list` or the `list_connections` MCP meta-tool.

## Use MCP

Run the MCP server:

```bash
social-bridge-mcp
```

For Claude Code, configure the command as an MCP stdio server using Claude Code's supported MCP configuration. The same server can be used by other MCP-compatible agents, including Codex.

## Local REST API

```bash
social-bridge-web
```

The service listens on `127.0.0.1:8787` and exposes connector/tool discovery, execution, connection metadata, and job endpoints. Remote binding requires `SOCIAL_BRIDGE_ALLOW_REMOTE=true`, a declared TLS-terminating reverse proxy, and at least one active scoped API key. When the reverse proxy connects to a loopback listener, bearer-key authentication is still enforced. This is a single-operator deployment, not multi-tenant isolation; do not issue keys to mutually untrusted users. See [the REST API reference](api.md).

## Background worker

Queue a validated tool and run one worker pass:

```bash
social-bridge jobs enqueue youtube_status --arguments-json '{}'
social-bridge worker run --once
social-bridge jobs list
```

Run a persistent worker with `social-bridge worker run`.

## Current limitations

- Connector catalogue currently contains experimental YouTube, Instagram, TikTok, and X adapters plus a read-only GitHub connector using API-key authentication.
- Instagram automated OAuth/Page discovery is not implemented; encrypted manual Page-token connections are supported.
- Provider-side token revocation is connector-specific and not yet implemented generically.
- Remote REST is single-operator only. Multi-tenant isolation, rate limiting, audit retention, and production hardening remain incomplete.
- Real provider-backed verification is still required for each connector operation.
- The web frontend is intentionally deferred until the backend contracts and real provider operations are verified.

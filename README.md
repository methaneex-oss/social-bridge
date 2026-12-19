# Social Bridge

**Free, open-source integration and tool-execution infrastructure for people and AI agents.**

Social Bridge is intended to provide a self-hosted alternative to integration platforms such as Composio and OOTTO. Its goal is to let users connect services, discover available capabilities, authorize actions, and execute those actions through MCP, CLI, REST APIs, SDKs, and background workers.

The project is being restructured around one provider-neutral integration registry and execution layer. The interfaces must be adapters over that shared backend—not separate implementations.

> **Development status:** backend foundation in active development. The current connector catalog contains experimental YouTube, Instagram, TikTok, and X adapters plus a read-only GitHub connector using encrypted API-key connections. Generic OAuth, encrypted OAuth/API-key account storage, explicit account selection for YouTube, TikTok, X, and Instagram publishing, and per-tool provider-scope enforcement are implemented. Instagram's Meta OAuth/Page-discovery flow, provider-side revocation, live provider verification, user/tenant isolation, automated approval policies and the web application remain incomplete. Manual encrypted Page Access Token setup is supported. Do not interpret a listed connector or tool as proof that a provider account is connected or that a live operation has been verified.

## Product principles

- Open source and free to self-host. Third-party providers may still charge for their own APIs, usage, quotas, or services.
- Provider-neutral architecture: integrations are not limited to social media.
- One shared source of truth for connector manifests, tool schemas, argument validation, and execution.
- Explicit user authorization, per-tool risk metadata, and one-time approval tokens for side-effecting operations.
- Credentials encrypted at rest; master-key management belongs to the operator.
- No simulated success. Unsupported or unverified capabilities must fail explicitly.
- Durable background jobs with visible states and no blind automatic replay of side-effecting operations.
- MCP, CLI, REST, SDKs, and web must consume the same backend contracts.

## Current backend foundation

| Component | Current implementation | Verification status |
|---|---|---|
| Connector registry | Provider-neutral manifest, validation, trusted entry-point plugins | 193 CI tests pass on Python 3.10–3.14; independent plugin review pending |
| Tool discovery | Search connectors/tools and retrieve schemas | CI contract tests pass; third-party connector proof pending |
| Argument validation | JSON Schema Draft 2020-12 validation, including nested objects, arrays, constraints, enums, and unknown-property rules | CI contract tests pass; format-specific provider semantics still require connector tests |
| MCP | JSON-RPC stdio adapter, dynamic registry-backed plugin discovery, strict initialization, discovery/execution/connection/job/audit meta-tools; writes and connection revocation require operator approvals | 193-test CI matrix passes; real Claude Code/Codex client test and Streamable HTTP pending |
| CLI | Connector/tool discovery, direct tool call, OAuth, connections, approvals, jobs, audit, worker, MCP and REST commands | 193-test CI matrix passes; full clean-machine smoke test pending |
| REST | Shared registry, OAuth, connections, approvals, jobs, execution audit, scoped remote API keys | 193-test CI matrix passes; single-operator mode only; production deployment review pending |
| Connection storage | SQLite metadata, Fernet OAuth/API-key credentials, generic OAuth PKCE, explicit account selection for YouTube/TikTok/X/Instagram publishing | Simulated OAuth/token tests pass; real provider OAuth and Meta OAuth/Page discovery pending |
| Background jobs | Encrypted SQLite queue, leases, worker, interrupted state, explicit retry confirmation | CI queue/worker/recovery tests pass; production supervision/idempotency pending |
| Scope authorization | Per-tool granted-scope checks and connector ownership validation | CI contract tests pass; real provider grants and tenant isolation pending |
| Security | Encrypted credentials/jobs, hashed scoped API keys, per-tool scope checks, one-time write approvals, redacted execution audit with API-key caller attribution, HTTPS remote SDK, loopback-default REST | 193-test CI matrix passes; independent security review pending; atomic master-key rotation is available; legacy plaintext token fallback removed |
| Web application | Not in this backend milestone | Intentionally deferred |

## Installation

Requires Python 3.10 or newer.

```bash
git clone https://github.com/methaneex-oss/social-bridge.git
cd social-bridge
python -m pip install -e .
```

## CLI

List available connector adapters:

```bash
social-bridge connectors list
```

Search available tools:

```bash
social-bridge tools search upload
social-bridge tools search --connector youtube
```

Inspect a tool schema:

```bash
social-bridge tools schema youtube_upload
```

Execute a tool directly:

```bash
social-bridge tools call youtube_status --arguments-json '{"connection_id":"YOUR_CONNECTION_ID"}'
```

The command invokes the real adapter. It does not create a fake connection or simulate a successful provider response.

## MCP

Run the stdio MCP server:

```bash
social-bridge-mcp
```

The server exposes meta-tools for listing connectors, searching tools, retrieving tool schemas, executing tools, inspecting redacted execution history, and managing background jobs. Provider-specific tools are generated from the shared registry.

Example Claude Code MCP configuration (adapt the command path/environment to your installation):

```json
{
  "mcpServers": {
    "social-bridge": {
      "command": "social-bridge-mcp"
    }
  }
}
```

Codex and other MCP clients can use the same stdio server through their respective MCP configuration formats.

## Local REST API

Start the local API:

```bash
social-bridge-web
```

The server binds to `127.0.0.1:8787` by default. Remote binding is disabled unless explicitly enabled, a TLS-terminating reverse proxy is declared, and at least one active scoped API key exists.

Create a key (the plaintext is shown once):

```bash
social-bridge security create-api-key --label "agent" --scopes read,execute,jobs,connections
social-bridge security list-api-keys
social-bridge security revoke-api-key KEY_ID
```

Scopes are `read`, `execute`, `jobs`, `connections`, and `admin`. Remote approval creation requires `admin`. For a remote deployment behind a trusted TLS reverse proxy, set `SOCIAL_BRIDGE_ALLOW_REMOTE=true` and `SOCIAL_BRIDGE_TLS_TERMINATED=true`, create at least one active API key, then bind to the appropriate interface. If the proxy forwards to loopback, the opt-in still forces bearer-key authentication for every request. Remote requests must send `Authorization: Bearer YOUR_API_KEY`. The API itself does not terminate TLS. Multi-tenant isolation, rate limiting, and a production deployment review are still required before exposing it to untrusted networks.

Available endpoints:

- `GET /api/v1/health`
- `GET /api/v1/connectors`
- `GET /api/v1/tools?q=upload&connector=youtube`
- `GET /api/v1/tools/{tool_name}`
- `POST /api/v1/tools/{tool_name}/execute` with `{"arguments": {...}}`
- `GET /api/v1/connections`
- `POST /api/v1/connections` (store an API-key credential encrypted)
- `POST /api/v1/auth/begin`
- `POST /api/v1/auth/complete`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/connections/{connection_id}/revoke` (local revocation; requires an operator approval token)
- `POST /api/v1/approvals` (operator confirmation; remote requires admin scope)
- `GET /api/v1/audit` (redacted execution history)
- `GET /api/v1/jobs`
- `POST /api/v1/jobs`
- `GET /api/v1/jobs/{job_id}`
- `POST /api/v1/jobs/{job_id}/retry` with `{"confirm_external_state_checked": true}`

The REST server supports scoped API-key authentication for remote use behind TLS termination. It is currently a single-operator service: API keys are scoped clients of the same local connection store, not isolated tenants. Do not issue keys to mutually untrusted users. Multi-tenant isolation, rate limiting, audit retention, and production hardening are still required.

## Credential encryption

Generate a Fernet key:

```bash
social-bridge security generate-key
```

Store the output in a trusted secret manager or process environment as `SOCIAL_BRIDGE_MASTER_KEY`. Do not commit it, put it in a repository file, or expose it to an agent unnecessarily. Losing the key makes encrypted credentials unrecoverable.

Rotate stored credentials, OAuth state, and queued job payloads without passing key material on the command line:

```bash
export SOCIAL_BRIDGE_NEW_MASTER_KEY="$(social-bridge security generate-key)"
social-bridge security rotate-master-key
export SOCIAL_BRIDGE_MASTER_KEY="$SOCIAL_BRIDGE_NEW_MASTER_KEY"
unset SOCIAL_BRIDGE_NEW_MASTER_KEY
```

Restart every Social Bridge process after rotation. Keep the old key only as long as required to decrypt pre-rotation backups; database rotation does not rewrite external backups or erase old encrypted pages from historical snapshots.

Connection metadata can be listed without exposing credential values. API-key credentials can be added through `social-bridge connections add-api-key` using `--credential-env` so the secret is not exposed in command arguments. Copy a connection ID and pass it as the optional `connection_id` argument to YouTube, TikTok, X, or Instagram tools to select that account explicitly:

```bash
social-bridge connections list
```

The generic OAuth 2.0 Authorization Code + PKCE flow is available after configuring provider-specific environment variables. For a connector key such as `youtube`, set `SOCIAL_BRIDGE_YOUTUBE_OAUTH_CLIENT_ID`, `SOCIAL_BRIDGE_YOUTUBE_OAUTH_AUTHORIZATION_URL`, `SOCIAL_BRIDGE_YOUTUBE_OAUTH_TOKEN_URL`, `SOCIAL_BRIDGE_YOUTUBE_OAUTH_REDIRECT_URI`, `SOCIAL_BRIDGE_YOUTUBE_OAUTH_SCOPES`, and `SOCIAL_BRIDGE_YOUTUBE_OAUTH_CLIENT_SECRET` where required. For automatic account identity discovery, also configure `SOCIAL_BRIDGE_YOUTUBE_OAUTH_ACCOUNT_INFO_URL` and `SOCIAL_BRIDGE_YOUTUBE_OAUTH_ACCOUNT_ID_JSON_PATH` (plus optional `ACCOUNT_LABEL_JSON_PATH`). Otherwise, supply the stable account ID manually. See [the backend architecture](docs/architecture/BACKEND_ARCHITECTURE.md) for all configuration options.

```bash
social-bridge auth begin youtube
social-bridge auth complete youtube --state STATE --code CODE --account-id PROVIDER_ACCOUNT_ID
social-bridge auth refresh youtube CONNECTION_ID
```

YouTube, TikTok, and X adapters read encrypted OAuth connection credentials. Instagram publishing also supports an encrypted manually supplied Meta Page Access Token and explicit `connection_id`; automated Meta OAuth consent, Page/Instagram account discovery, and token refresh remain incomplete. Legacy plaintext provider-token files are no longer loaded. Existing accounts must reconnect through the encrypted connection lifecycle. Provider-side token revocation is not yet implemented generically.

## Python SDK

Use the in-process SDK when your Python application runs alongside Social Bridge, or the HTTP client when connecting to a running REST service:

```python
from social_bridge.sdk import RemoteSocialBridgeClient

client = RemoteSocialBridgeClient(
    "http://127.0.0.1:8787",
)
connectors = client.connectors()
tools = client.search_tools("upload")
```

For remote deployments, pass a scoped API key to `RemoteSocialBridgeClient(base_url, api_key=...)`. The HTTP client uses the same REST contracts as MCP, CLI, and workers.

## Background jobs

Queue a tool:

```bash
social-bridge jobs enqueue youtube_status --arguments-json '{}'
```

Run one worker pass:

```bash
social-bridge worker run --once
```

Run a persistent worker:

```bash
social-bridge worker run
```

For write tools, first create an approval token with `social-bridge approvals create TOOL_NAME --arguments-json '{...}' --confirm`; include the returned `approval_id` in the exact tool arguments. Connection revocation through MCP or REST also requires an operator-issued approval: `social-bridge approvals create revoke_connection --arguments-json '{"connection_id":"..."}' --confirm`. Tokens are single-use and bound to the exact operation. Direct `social-bridge connections revoke` remains an explicit operator CLI action.

Inspect execution history with `social-bridge audit list` or MCP `list_execution_events`.

Inspect jobs:

```bash
social-bridge jobs list
social-bridge jobs get JOB_ID
social-bridge jobs retry JOB_ID --confirm-external-state-checked
```

Job arguments and results are encrypted at rest with the same master key. Jobs are not automatically retried after failures or worker interruption. A failed/interrupted write job requires a fresh approval token for manual retry. An external operation may have succeeded immediately before a worker crashed; inspect the provider before manually retrying to avoid duplicate side effects. The queue is designed for recoverable, at-least-once execution—not a false exactly-once guarantee.

## Backend completion gates

The backend is not considered complete until all of the following are demonstrated:

1. Clean install and package entry points work on supported Python versions.
2. MCP handshake, tool discovery, schema retrieval, tool calls, notifications, and errors work in real clients.
3. CLI commands work from a clean install without repository-path hacks.
4. REST endpoints pass HTTP integration tests and remain protected from remote access until authentication exists.
5. OAuth connection creation, refresh, expiry, revocation, and multi-account selection use the encrypted connection store.
6. Provider adapters use the shared connection lifecycle and least-privilege scopes.
7. Workers survive restart, lease expiry, concurrent claims, and failure without blind duplicate execution.
8. Real provider-backed tests verify each supported operation and permission boundary.
9. Security tests cover credential confidentiality, key loss/wrong key, path handling, and unauthorized access.
10. MCP, CLI, REST, and SDK all execute the same backend operations.
11. Documentation and capability claims match verified behavior.

The web frontend is deliberately deferred until these backend gates are met.

## Contributing

Contributions are welcome. Connector implementations must provide a manifest, explicit auth requirements, JSON Schema Draft 2020-12 tool contracts, safe execution behavior, tests, and documentation. See [Building a connector](docs/connectors/BUILDING_CONNECTORS.md). Never advertise an operation as supported solely because a schema or UI control exists.

## License

MIT. See [LICENSE](LICENSE).

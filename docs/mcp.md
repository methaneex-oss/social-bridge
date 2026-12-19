# MCP Integration

Social Bridge exposes its shared integration registry through an MCP stdio server:

```bash
social-bridge-mcp
```

Configure this command in Claude Code, Codex, or another MCP-compatible client. The MCP process uses the same registry and executors as the CLI, REST API, Python SDK, and background worker.

## Agent-facing meta-tools

| Tool | Purpose |
|---|---|
| `list_connectors` | List registered connector manifests and authentication methods |
| `search_tools` | Search tool names/descriptions and filter by connector |
| `get_tool_schema` | Retrieve the exact input schema before execution |
| `execute_tool` | Execute a discovered tool through the shared registry |
| `begin_auth` | Start OAuth 2.0 Authorization Code + PKCE |
| `complete_auth` | Exchange a callback code and store encrypted credentials |
| `refresh_connection` | Refresh an OAuth connection |
| `list_connections` | List connection metadata without credential values |
| `list_execution_events` | Inspect redacted tool execution history |
| `revoke_connection` | Revoke a connection locally; requires a one-time operator `approval_id` |
| `enqueue_tool` | Queue a validated tool for background execution |
| `list_jobs` | List job metadata |
| `get_job` | Inspect job metadata |
| `retry_job` | Manually retry a failed/interrupted job |

Provider-specific tools are generated from connector manifests. The current experimental catalog includes YouTube, Instagram, TikTok, X, and read-only GitHub operations. Social publishing and other write tools declare their risk and require a one-time `approval_id` bound to the exact tool arguments. An operator creates that token with `social-bridge approvals create ... --confirm`; approval creation is intentionally not exposed as an agent-callable MCP tool. Connection revocation is also destructive: approve it with `social-bridge approvals create revoke_connection --arguments-json '{"connection_id":"..."}' --confirm` before the agent calls `revoke_connection` with the returned token. A failed/interrupted write job needs a fresh approval token when retried. YouTube, TikTok, and X tools accept an optional `connection_id` argument so an agent can select one linked account without relying on process-wide account selection. Instagram supports an encrypted manually supplied Meta Page Access Token and explicit `connection_id`; automated Meta OAuth/Page discovery is not implemented.

## Authentication

Set `SOCIAL_BRIDGE_MASTER_KEY` before storing credentials. API-key connections can be added through the CLI or authenticated REST API; do not pass provider secrets as MCP tool arguments. After adding a connection, use `list_connections` to obtain its ID and pass `connection_id` to a compatible connector tool. Set the OAuth environment variables before beginning OAuth. Configure the connector-specific `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_*` environment variables. The MCP tool `begin_auth` returns an authorization URL and one-time state; the user completes the provider consent screen and supplies the callback code to `complete_auth`. Configure provider identity discovery to omit `account_id`; otherwise supply the provider account ID explicitly.

## Safety and capability status

- Tool schemas are not evidence of a working provider connection.
- Provider actions return actual adapter/provider errors; simulated success is not permitted.
- Connection listing never returns access or refresh tokens.
- MCP connection revocation requires a one-time operator approval token. Local connection revocation does not necessarily revoke the upstream provider grant.
- Interrupted background jobs are not automatically replayed; inspect provider state before retrying. The `retry_job` tool requires `confirm_external_state_checked: true`.
- Live provider verification and each provider's current OAuth scopes/approval requirements remain necessary.

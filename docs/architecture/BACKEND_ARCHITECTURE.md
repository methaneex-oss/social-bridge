# Social Bridge backend architecture

## Purpose

Social Bridge is an integration platform. Social-media connectors are the first connector family, not the product boundary. The backend must support arbitrary trusted connector plugins and present a consistent capability surface to AI agents and human-operated clients.

## Runtime flow

```text
MCP stdio ─┐
CLI ───────┤
REST API ──┼──> IntegrationRegistry ──> ConnectorManifest / ToolDefinition
Python SDK ┤              │
Worker ────┘              ├── JSON Schema Draft 2020-12 argument validation
                          ├── provider executor
                          └── provider error/result
                                 │
ConnectionStore <── OAuth2Client ┘
       │
       └── SQLite metadata + Fernet-encrypted credential payloads

JobQueue <── CLI / MCP / REST / SDK
   │
   └── Worker claims due jobs, executes through IntegrationRegistry,
       persists result/failure, and records interrupted leases.
```

Every interface must call the shared registry. Do not add provider mappings independently to MCP, CLI, REST, or SDK.

## Connector contract

A connector is a `ConnectorManifest` containing:
- stable normalized key and display name;
- description, categories, authentication methods;
- one or more `ToolDefinition` values;
- each tool's public JSON Schema input contract and executor;
- risk metadata (`read`, `write`, or `destructive`), idempotency hint, and whether operator approval is required.

Third-party Python connector packages can register a `social_bridge.connectors` entry point. The entry point must return a `ConnectorManifest`. Entry points execute installed Python code and therefore must be treated as trusted plugins.

The registry rejects duplicate connector keys and duplicate tool names. Write tools require a one-time approval token bound to the exact connector, tool, and canonical argument set. The operator creates approvals through the CLI or admin-scoped REST endpoint; agents cannot create approval tokens through MCP. Tokens are short-lived, single-use, and consumed by the worker at execution time for scheduled jobs. A failed/interrupted write job requires a newly issued approval token before manual retry. Tool arguments are validated before execution and before a job is queued. Tools may declare required provider scopes; the registry verifies that the selected active connection belongs to the connector and contains every required scope before execution or enqueue. The registry validates tool input contracts using JSON Schema Draft 2020-12. Provider-specific semantic constraints and live permission checks remain the responsibility of connector executors and provider-backed tests.

## Connection and credential lifecycle

`ConnectionStore` persists account metadata in SQLite. Credential payloads are encrypted with Fernet. The master key is supplied out of band using `SOCIAL_BRIDGE_MASTER_KEY`; Social Bridge does not silently write a key next to the database.

The connection store supports both generic encrypted API-key credentials and OAuth token payloads. API-key credentials are added through the CLI, REST API, or SDK and retrieved by trusted connector executors using `ConnectionStore.get_api_key(connection_id)`. The generic OAuth client implements Authorization Code + PKCE, one-time state validation, token exchange, refresh-token rotation preservation, and encrypted token persistence. Granted scopes are stored and checked against tool requirements. API-key scope labels are supplied by the operator and are not provider-verified. Provider-specific scopes, endpoints, client IDs, secrets, redirect URIs, and token authentication methods are configured through environment variables:

- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_CLIENT_ID`
- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_AUTHORIZATION_URL`
- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_TOKEN_URL`
- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_REDIRECT_URI`
- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_SCOPES` (comma-separated list in environment; Social Bridge joins with spaces by default)
- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_SCOPE_SEPARATOR` (`space` by default, or `comma` for providers such as TikTok)
- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_CLIENT_SECRET` (where required)
- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_TOKEN_AUTH_METHOD` (`client_secret_post`, `client_secret_basic`, or `none`)
- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_PKCE` (defaults to true)
- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_ACCOUNT_INFO_URL` (optional HTTPS identity endpoint)
- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_ACCOUNT_ID_JSON_PATH` (required with account info URL; dot path such as `data.id` or `items.0.id`)
- `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_ACCOUNT_LABEL_JSON_PATH` (optional display-name path)

The CLI exposes `connections add-api-key`, `auth begin`, `auth complete`, and `auth refresh`. If provider identity discovery is configured, the OAuth client fetches the authenticated profile and extracts the account ID/display label using configured JSON paths. Otherwise, the operator supplies the account ID during completion. The identity endpoint is connector-specific; generic OAuth does not define a provider-independent profile endpoint.

YouTube, TikTok, X, and Instagram provider tools accept an explicit `connection_id` argument, allowing MCP, CLI, REST, SDK, and queued jobs to select one specific linked account. If omitted, a single active account is selected automatically; when multiple accounts exist, the operator can use `SOCIAL_BRIDGE_<CONNECTOR>_ACCOUNT_ID` as a process-level default. Explicit `connection_id` takes precedence. Legacy plaintext provider-token files are no longer read; existing users must reconnect through the encrypted connection lifecycle. Old files should be removed after reconnection is confirmed. Instagram can now use an encrypted manually supplied Meta Page Access Token connection with an explicit Instagram professional account ID. Automated Meta OAuth, Page/Instagram account discovery, token exchange/refresh, and provider-side revocation remain provider-specific work. The generic OAuth client alone is not enough to complete that flow.

The TikTok adapter now uses the official Content Posting API v2 sequence: creator-info query, user-confirmed direct-post initialization, chunked file transfer, and publish-status polling. A pending or failed status is not reported as published. The X adapter uses API v2 media initialize/append/finalize/status and returns a real post ID without inventing a public URL. YouTube resumable uploads now use HTTP status codes and acknowledged byte ranges rather than a nonexistent response header. These source-level corrections still require provider-backed verification against approved developer apps and real accounts.

Local connection revocation disables access through the Social Bridge store and replaces the active credential ciphertext. SQLite pages, WAL files, and backups may retain older encrypted pages until reclaimed; this is not guaranteed secure physical erasure. It does not necessarily revoke the grant at the upstream provider. Remote REST API keys are independently hashed with PBKDF2, scoped, expirable, and revocable. Provider-side revocation endpoints remain connector-specific work. Atomic master-key rotation re-encrypts connection credentials, OAuth state, and job payloads in the shared SQLite database. It does not re-encrypt external backups or guarantee physical erasure of historical encrypted SQLite pages; retain the old key as required for backup recovery.

## Background jobs

Jobs are stored in SQLite and contain a tool name, encrypted JSON arguments, due time, status, attempt count, lease, encrypted result/error, and optional idempotency key. Job database directories and files are restricted to owner access where the operating system supports POSIX permissions.

Statuses:
- `queued`
- `running`
- `succeeded`
- `failed`
- `interrupted`

The worker claims due jobs under a SQLite write transaction and renews its lease while an executor is running. If a worker disappears and the lease expires, the job becomes `interrupted`; it is not automatically replayed.

This is deliberate. An external provider may have completed a side effect immediately before the worker crashed. Retrying blindly can publish duplicates or repeat another irreversible operation. Operators must inspect the provider state before manually retrying an interrupted job.

The queue provides durable at-least-once execution attempts, not exactly-once side effects. Existing plaintext job payloads are migrated to encryption when the master key is available. Provider idempotency keys and operation-specific reconciliation remain future connector responsibilities.

## MCP

The MCP server is a stdio JSON-RPC adapter. It exposes:
- connector listing
- redacted execution audit listing;
- tool search;
- tool schema retrieval;
- direct tool execution;
- background job enqueue/list/get/retry;
- OAuth begin/complete/refresh and connection list/local revoke;
- provider-specific tools generated from the registry.

It preserves request IDs, suppresses valid notifications, rejects malformed notification/request shapes, performs required initialization validation and version negotiation, builds the tool catalog from the live registry (including installed plugins), paginates tool listing, and reports tool execution failures as redacted tool errors. It currently supports stdio only; MCP Streamable HTTP is not implemented.

## CLI

The CLI is a human-operated adapter over the same registry, OAuth client, connection store, audit store, and job queue. It supports connector discovery, tool search/schema/execution, OAuth start/complete/refresh, connection metadata/revocation, redacted audit listing, job management, worker execution, MCP stdio, and the local REST service.

## REST API

The REST API exposes connector/tool discovery, tool execution, operator approval creation, API-key connection creation, OAuth begin/complete/refresh, approval-gated connection revocation, redacted execution audit events with API-key caller attribution, and job management. It is loopback-only by default. Remote access requires explicit opt-in, an operator-declared TLS-terminating reverse proxy, and at least one active scoped API key. The opt-in also forces bearer authentication when a reverse proxy forwards requests to a loopback listener; relying on the proxy's loopback source address alone would bypass remote authentication. API keys are stored as PBKDF2 hashes and are only displayed at creation. Remote requests are authorized by endpoint scope. This is currently a single-operator service: all keys share one local connection store and are not isolated tenants. Do not issue keys to mutually untrusted users. Multi-tenant isolation, rate limiting, audit retention controls, configurable browser-origin policy, and a production deployment review remain required before exposure to untrusted networks.

## Security boundaries

- Never return credential payloads through list/status APIs.
- Never log access tokens, refresh tokens, client secrets, PKCE verifiers, or raw OAuth callback URLs.
- Never accept arbitrary remote requests to execute local tools.
- Never mark a provider action successful unless the provider response confirms it.
- Do not automatically retry side-effecting jobs without a connector-specific idempotency/reconciliation contract.
- Treat installed connector plugins as executable trusted code.
- Never load legacy plaintext provider-token files. Reconnect accounts through the encrypted connection store and remove old token files after verifying the new connection.

## Current known gaps

1. Provider-specific OAuth config, identity endpoint, JSON paths, and callback setup must be validated against each provider's current policies.
2. Instagram publishing supports encrypted manually supplied Meta Page Access Token credentials and explicit connection selection. Automated Meta OAuth consent, Page/Instagram discovery, token refresh, and provider-side revocation remain incomplete.
3. YouTube, TikTok, and X accept explicit connection IDs and configurable identity endpoints/JSON paths; live validation of those endpoints/scopes remains incomplete. Instagram accepts an explicit connection ID with a manually supplied encrypted Page token; automated Meta OAuth/Page discovery remains incomplete.
4. Provider-side token revocation is not implemented generically.
5. Remote REST supports hashed scoped API keys behind a declared TLS-terminating reverse proxy; multi-tenant isolation, rate limiting, and production deployment hardening remain incomplete.
6. The Python SDK provides an in-process client and a dependency-light HTTP client. Both expose discovery, execution, jobs, connection lifecycle, and redacted audit listing over the shared backend contracts.
7. Additional non-social connectors and an independently maintained plugin package are required to prove generality; GitHub is the first built-in non-social API-key connector.
8. The CLI handles SIGINT/SIGTERM and the worker stops polling after its current execution; per-job cancellation, process supervision, metrics, a separate dead-letter policy, and provider-specific idempotency remain to be completed.
9. Backend CI verification is being rerun after the latest MCP, transport, and credential-lifecycle changes; do not rely on earlier test counts until the latest matrix completes.
10. No provider-backed end-to-end operation has been independently verified in this environment.
11. User/tenant identity isolation and per-connection authorization are not yet implemented. Per-tool risk metadata and one-time operator approval enforcement are implemented for social write tools; automated policy-based approvals and richer destructive-action workflows remain future work. The execution audit log records a running event before execution and a redacted success/failure outcome afterward; interrupted executions remain visibly running. Actor attribution distinguishes CLI, MCP, Python SDK, worker, local REST, and remote API-key IDs. It does not yet represent end-user/tenant identity, and retention/remote audit administration are not yet implemented.

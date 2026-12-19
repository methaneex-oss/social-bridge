# Social Bridge backend foundation checkpoint

**Date:** 2026-12-19  
**Repository:** `methaneex-oss/social-bridge`  
**Base:** `main` at `7195ac829513e56f2ca9a08db6318e24a42e1a0c`  
**Working branch:** `audit/foundation-architecture-2026-12-19`  
**Latest CI-verified source commit:** `9301a1c1e6c929e02d52de64f493268404b903ed`  
**Pull request:** https://github.com/methaneex-oss/social-bridge/pull/1 (draft; do not merge yet)

## Product boundary

Social Bridge is being rebuilt as a free, open-source, provider-neutral integration and tool-execution platform for Claude Code, Codex, and other compatible agents. Social media is the first connector family, not the product boundary. CLI, MCP, REST, SDKs, and workers must all consume one shared registry and execution contract. The React frontend remains frozen.

## Implemented on this branch

1. Provider-neutral `ConnectorManifest` / `ToolDefinition` registry, duplicate protection, limited JSON Schema validation, trusted Python entry-point discovery, and a built-in read-only GitHub connector proving non-social API-key integration.
2. MCP stdio JSON-RPC adapter with live-registry tool discovery (including installed trusted plugins), meta-tools for search/schema/execute, connection lifecycle, jobs, redacted audit listing, request-ID preservation, strict initialization/version negotiation, notification validation, pagination, and malformed-request handling.
3. General CLI for connector/tool discovery and execution, OAuth, encrypted API-key connection creation from environment variables, connection metadata/revocation, API keys for remote REST, redacted audit listing, jobs, workers, MCP, and REST startup.
4. Local REST API over the shared registry with connector/tool discovery, execution, OAuth lifecycle, encrypted API-key connection creation, connection metadata, job operations, redacted execution audit listing, scoped API-key authentication for opt-in remote binding, and loopback-only default.
5. SQLite connection metadata and Fernet-encrypted OAuth/API-key credential material with CLI, REST, and SDK API-key connection creation; generic OAuth 2.0 Authorization Code + PKCE, one-time state, encrypted verifier, token exchange, refresh-token preservation, input/URL validation, and optional provider identity discovery through configured HTTPS profile endpoints and JSON paths.
6. YouTube, TikTok, X, and Instagram publishing tools select accounts explicitly through `connection_id`. The registry checks that the connection belongs to the connector and has every tool-declared required scope before execution or enqueue. Instagram publishing now supports encrypted manual Meta Page Access Token connections with explicit account IDs; automated Meta OAuth/Page discovery remains incomplete.
7. Durable SQLite jobs with encrypted arguments/results/errors, due-time scheduling, transactional claim, leases/heartbeat, interruption state, explicit retry, and no blind automatic replay.
8. Explicit retry acknowledgement is required in queue, CLI, MCP, REST, and both SDKs: the caller must confirm it checked the provider for an existing side effect.
9. Remote SDK connections require HTTPS outside loopback; API keys are hashed, scoped, expirable, and revocable. Connection revocation through MCP/REST/SDK requires a one-time operator approval; direct CLI revocation remains an explicit operator action.
10. Added a durable execution audit store. A `running` event is persisted before tool execution; the event is finalized with a redacted success/failure status and error type. Raw arguments, results, and credentials are not stored. Interrupted executions remain visible as `running`.
11. Added a built-in read-only GitHub REST connector using encrypted API-key connections as the first non-social integration.
12. Added tool risk/idempotency metadata and one-time, argument-bound approval tokens for social write tools. Approval creation is an explicit CLI/REST/SDK operator action; MCP cannot create approval tokens. Workers consume approval tokens at execution time for scheduled jobs.
13. Removed false-success legacy API routes from the active API surface, retained historical UI source but stopped presenting it as operational.
14. Added architecture, provider requirements, MCP, getting-started, REST, and keep/repair/remove documentation.

## Verification evidence

GitHub Actions workflow: **Backend CI**, run 849, commit `9301a1c1e6c929e02d52de64f493268404b903ed` ([run details](https://github.com/methaneex-oss/social-bridge/actions/runs/50540794485)).

- Python 3.10: 193 tests passed.
- Python 3.11: 193 tests passed.
- Python 3.12: 193 tests passed.
- Python 3.13: 193 tests passed.
- Python 3.14: 193 tests passed.
- Package installation and `compileall` completed successfully in each matrix job.

These are automated CI tests using deterministic mocks/contracts. They do not establish that a live provider approved the app, granted the required scopes, or accepted a real account operation.

## Status ledger

| Area | Implemented | Tested | Independently verified | Accepted |
|---|---|---|---|---|
| Registry / tool schemas | Yes | CI contract tests pass | No external reviewer | Pending |
| MCP protocol / dispatch | Yes; stdio only | 193-test CI matrix passes | No Claude Code/Codex live client session; no Streamable HTTP transport | Pending |
| CLI | Yes | Parser/handler contract tests pass; package installs | No full clean-machine command walkthrough | Pending |
| REST API | Yes | Route/server/security contract tests pass | No production deployment review | Pending |
| OAuth / encrypted connections | Generic flow implemented | Simulated token endpoint and storage tests pass | No real provider OAuth/account discovery | Pending |
| YouTube / TikTok / X adapters | Explicit connections and per-tool required-scope enforcement | Mocked provider contract tests pass | No real account operation | Pending |
| Instagram | Encrypted manual Page-token connection, explicit account selection, required-scope enforcement | Credential-loading/registry contract tests pass | No live Meta token/account verification | Pending |
| Jobs / worker | Durable queue, leases, heartbeat, interruption, explicit retry and graceful stop-after-current-job | Queue, lease, encryption, worker tests pass | No production process supervision/load test, per-job cancellation, metrics or provider idempotency | Pending |
| Execution audit | Redacted running/succeeded/failed events with CLI/MCP/SDK/worker/local REST/API-key actor attribution | Store, registry, MCP, REST, SDK and CLI tests pass | No end-user/tenant identity or retention/operations review | Pending |
| Scope authorization | Per-tool required scopes and connector/connection ownership checks | Registry, REST, CLI, MCP, SDK and provider contract tests pass | No provider-grant or tenant-ownership review | Pending |
| Write approval | Risk metadata and one-time argument-bound approvals for social write tools and destructive connection revocation | Approval store, registry, CLI, REST, MCP schema, SDK and worker tests pass | No independent approval UX/security review | Pending |
| SDK | In-process and HTTP clients implemented | SDK contract/security tests pass | No external consumer compatibility review | Pending |
| Web frontend | Frozen; no work in this milestone | Not applicable | Not applicable | Deferred |

## Remaining backend blockers before frontend work

1. **Instagram connection lifecycle:** encrypted manual Page Access Token storage and explicit account selection are implemented. Meta OAuth consent, Page/Instagram discovery, token refresh, and provider-side revocation remain incomplete.
2. **Provider identity discovery:** generic OAuth now supports configurable HTTPS identity endpoints and JSON paths; YouTube, TikTok, and X examples are documented. Verify endpoints/scopes against each approved app. Instagram still requires a Meta-specific OAuth/Page resolver.
3. **Provider verification:** run approved OAuth and safe read/write operations against real test accounts for YouTube, TikTok, X, and Instagram. Respect provider app review, scope, quota, and API-tier restrictions.
4. **Authorization and ownership:** connection records are local but not scoped to a user/tenant identity. Add a durable identity/tenant model before multi-user or hosted use.
5. **Tool policy and approvals:** social write tools declare risk and require one-time operator approval tokens bound to exact arguments. Required provider scopes and connector ownership are enforced. Automated policy-based approvals, tenant authorization, and richer destructive-action workflows remain incomplete.
6. **Audit trail:** surface/API-key actor attribution is implemented, but end-user/tenant identity, retention controls, remote audit administration, and operational alerting remain.
7. **Credential lifecycle:** generic Fernet master-key rotation is implemented; provider-side grant revocation remains connector-specific. Legacy plaintext provider-token fallback has been removed; existing accounts must reconnect through encrypted storage.
8. **Worker operations:** graceful stop-after-current-job is implemented. Add process supervision, per-job cancellation, metrics, a separate dead-letter policy, and connector-specific idempotency/reconciliation.
9. **Connector ecosystem:** GitHub is the first built-in non-social API-key connector (read-only). Add more non-social integrations, prove third-party entry-point loading with an independently maintained package, and publish a stable connector authoring SDK.
10. **MCP client verification:** connect a clean Claude Code and Codex-compatible client and prove discovery, connection selection, read operation, write operation, and failure reporting.
11. **Production REST hardening:** current remote mode is single-operator only; all scoped API keys share one local connection store. Add multi-tenant ownership/isolation, rate limiting, audit retention, origin policy, and a deployment/security review before untrusted multi-user exposure.

## Keep / repair / retire decision

- **Keep:** Git history, MIT license, packaging, useful YouTube/Instagram/TikTok/X API research, and provider code that survives contract tests.
- **Repair/refactor:** shared credential helpers, provider adapters, MCP, CLI, REST, jobs, and SDK around the registry/connection model.
- **Freeze:** React/Vite frontend and old static dashboard.
- **Retire from active product path:** old social-specific title-generation/AI-provider comparison commands and the JSON-backed legacy job engine. Preserve them until references are checked and migration is complete; do not delete historical code blindly.
- **Do not restore:** fabricated provider statuses, simulated publish IDs, fake analytics, or success responses unsupported by provider confirmation.

## Safety and merge decision

- `main` remains unchanged.
- No frontend work, release, deployment, provider-account operation, or merge has been performed.
- PR #1 remains draft.
- The backend foundation is **implemented and CI-tested**, but the backend is **not complete or independently accepted**. Live provider-account verification, Meta's provider-specific OAuth/Page lifecycle, multi-tenant isolation, real Claude Code/Codex client verification, and worker/production operational controls remain material requirements, not cosmetic follow-up tasks.
- Do not start frontend expansion until the connection, authorization, provider verification, audit, and worker-operability gates are resolved or explicitly re-scoped by the Director.

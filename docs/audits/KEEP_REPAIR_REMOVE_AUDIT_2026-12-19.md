# Social Bridge Keep / Repair / Remove Audit

**Date:** 2026-12-19  
**Repository:** methaneex-oss/social-bridge  
**Audited main commit:** 7195ac829513e56f2ca9a08db6318e24a42e1a0c  
**Audit branch:** audit/foundation-architecture-2026-12-19  
**Related checkpoint:** docs/audits/FOUNDATION_ARCHITECTURE_AUDIT_2026-12-19.md  
**Status:** Source and commit-history audit. No runtime tests executed. No application source files removed or rewritten.

## 1. Director's definition — authoritative product target

Social Bridge is a free, open-source alternative to Composio and OOTTO. Its primary purpose is to let users and AI agents such as Claude Code, Codex, and other compatible clients connect external services, discover their available capabilities, authenticate safely, and execute real actions through a consistent platform.

Required surfaces: CLI, MCP, web application, REST API, background workers/automation, and SDKs/libraries.

The social-media publishing code is a possible connector/domain feature. It is not the product's identity or the architectural centre.

## 2. Executive decision

**Do not throw away the repository. Do not continue expanding the current product as-is.**

Keep the package/repository foundations, connector research and useful provider-specific code as salvageable assets. Rework the core architecture around connections, integration metadata, tool discovery, authorization, execution, and durable jobs. Freeze the current UI and remove fake product claims from the active user experience.

The current state is best described as a partially assembled social-media automation prototype with an unfinished CLI, MCP server, Python HTTP server, and disconnected React frontend. It is not yet a general integration platform and is not yet a credible Composio replacement.

## 3. Keep / repair / remove decisions

| Existing area | Decision | Reason and next action |
|---|---|---|
| Git repository, MIT license, package structure | KEEP | Preserve project history, license, packaging foundation and contributor entry points. |
| Python package `social_bridge/` | KEEP, REORGANIZE | Retain as current implementation language; split stable domain/application contracts from interfaces and provider adapters. |
| `bridge_lib.py` | REPAIR / REFACTOR | Some OAuth, HTTP and secret-file utilities may be reusable. It currently mixes transport, credential loading, provider-specific token refresh and persistence. Make dependencies explicit, replace shell-curl coupling where appropriate, add typed errors/timeouts/retry rules and secure secret boundaries. |
| YouTube connector | KEEP AS PROTOTYPE | Real provider-specific code is more valuable than UI mockups. Audit API scopes, upload flow, token refresh, errors, quotas and resumable upload behavior before declaring operational. |
| Instagram connector | KEEP AS PROTOTYPE | Preserve provider API research and code, but validate supported account types, Graph API permissions, publishing lifecycle, rate limits and review requirements. |
| TikTok connector | REPAIR | Keep the adapter concept; fix package import and verify official API requirements, creator authorization, upload/publish status and audit limitations. |
| X connector | KEEP AS PROTOTYPE | Preserve code and validate current API product access, media workflow, rate limits, scopes and real account behavior. |
| Facebook | REMOVE FALSE SUPPORT CLAIMS; REVISIT LATER | No Facebook platform module exists in the current package tree, yet the README/dashboard still claim Facebook support. Do not advertise it or leave a dead executor. Add later only with a real adapter and tested official API path. |
| MCP schemas | KEEP CONCEPT, REBUILD CONTRACT | Tool definitions are useful product intent, but names/arguments must be generated from or validated against one canonical registry. Do not maintain a separate hand-written schema list that can drift. |
| MCP server | REPAIR / REWRITE CORE | Retain the stdio/MCP entry-point intent. Correct protocol response correlation, dispatch, argument validation, errors, initialization/capabilities and lifecycle. Add MCP client integration tests. |
| CLI command framework | KEEP SHELL, REDESIGN COMMANDS | Keep the installable command entry point. Replace social-only command assumptions with commands for integrations, connections, tools, execution, jobs, configuration and diagnostics. |
| CLI title/SEO AI utilities | REMOVE FROM CORE; OPTIONAL EXTENSION | These are unrelated to the central integration platform. They can survive as an optional social-media extension if maintained, but must not consume core architecture effort. |
| CLI OOTTO/Composio comparison | REMOVE | The current comparison contains unsupported and outdated claims (for example fixed pricing, platform coverage and privacy comparisons). Replace with a factual, dated capability comparison only if needed. |
| AI provider catalogue (20+) | RECLASSIFY AS OPTIONAL | Model-provider connectivity is not the same as application/service integrations. Preserve useful adapter code only if it has a clear optional AI-provider package boundary. Do not use a static list or a provider count as proof of functioning support. |
| `core/engine.py` JSON job model | KEEP IDEAS, REPLACE IMPLEMENTATION | Job lifecycle concepts may be reused. A JSON file and in-memory dictionary without a durable worker, scheduler, idempotency, leases and crash recovery are not a production automation engine. |
| `core/keyword_automation.py` | OPTIONAL CONNECTOR FEATURE | Social comment automation may be useful later, but it is not the general execution runtime. Preserve as a domain extension only after core connector contracts and permission controls exist. |
| Python `web/server.py` | REPAIR OR RETIRE AFTER MIGRATION | It currently contains mock/simulated routes and provider-specific HTTP logic separate from connector implementations. Do not retain two competing sources of truth. Keep only if it becomes the canonical API host and delegates to application services. |
| `social_bridge/static/index.html` | RETIRE AFTER UI DECISION | It is a separate legacy UI from the React app. Do not continue maintaining two dashboards. Preserve in Git history; remove from active serving path once the chosen frontend is integrated and tested. |
| React/Vite `web-app/` scaffold | KEEP ONLY AS A SCAFFOLD; FREEZE | It can be a future management UI, but current pages are not evidence of working product capabilities. Fix or replace after API contracts stabilize. Do not add screens now. |
| React dashboard metrics | REMOVE / REPLACE WITH LIVE DATA | Hardcoded counts and claims (five platforms, 20+ providers, $0, tokens on device) misrepresent actual operational state. Render evidence-backed connection and capability states from the API. |
| React analytics sample values | REMOVE | The current analytics page contains static example metrics. Never present fabricated performance data as user data. |
| React Features page | REWRITE LATER | It advertises publishing, analytics, automation and provider support that are not verified. Product documentation must derive from verified capabilities. |
| React AI provider page | REMOVE STATIC CATALOGUE OR REBUILD FROM REGISTRY | Static names/model labels do not establish working providers, current model availability or free usage. Show only configured and tested providers. |
| React Publish form | REMOVE FROM MVP OR REBUILD LATER | It is disconnected from the backend and has type/state problems. Social publishing is a connector capability, not the central home screen. |
| React Schedule page | HOLD | No durable scheduler has been established. A scheduling UI before a real scheduler is misleading. |
| React Analytics page | HOLD | No real unified analytics service has been established. |
| `web-app/SOCIAL-BRIDGE-DESCRIPTION.md` | REWRITE | It currently describes the old social-publishing product and duplicates a stale file inventory. Replace with the Director's integration-platform definition and current verified architecture. |
| Existing operational audit | ARCHIVE AS HISTORICAL EVIDENCE; DO NOT TRUST ITS STATUS LABELS | It labels schema-only MCP tools and simulated HTTP responses as OK. Keep the historical record but supersede it with evidence-based audits. |
| README and package metadata | REWRITE AFTER CORE DIRECTION IS SET | Current description, keywords, feature matrix and setup instructions position the project incorrectly and claim unverified support. |

## 4. Specific evidence of wasted or misleading work

### 4.1 Latest React dashboard commit

Commit `7195ac829513e56f2ca9a08db6318e24a42e1a0c` is titled "Add complete TypeScript React dashboard UI source code".

The added frontend currently has:
- Imports from `react-bootstrap` and Bootstrap CSS/icons, but those packages are absent from the declared `web-app/package.json` dependencies.
- `App.tsx` references `Features` and `Pricing` without importing/defining them; no Pricing page exists in the current tree.
- The navigation advertises pages while several imported pages are not actually routed.
- Dashboard values are hardcoded, including platform counts and claims about local token storage.
- Analytics uses fabricated sample metrics.
- The AI page is a static provider/model list, not a live provider registry.
- The Publish form has no demonstrated API integration and contains incompatible state typing for scheduling.
- The React app has no established integration/deployment path through the Python web server.

Decision: retain the scaffold in Git history and on this audit branch, but freeze it. It is not a usable product frontend and must not be the next development priority.

### 4.2 Previous web/API commit

Commit `272ac4e20fc1c0bb4b4e967e2fea99f6662bc21f` added AI key and scheduling endpoints. The code shows:
- API connection statuses hardcoded true.
- AI provider count hardcoded to 20.
- A key-save endpoint writes under a hardcoded Android filesystem path.
- Key-save filename and key-list filename conventions do not match.
- No visible authentication/authorization around key management.
- Scheduling endpoint returns success but does not persist or execute a scheduled job.
- Existing publish endpoints return simulated identifiers rather than executing real platform operations.

Decision: remove these stubs from the active API contract or return explicit `not_implemented` errors until backed by real services. Never retain simulated success as production behavior.

### 4.3 Earlier CLI repair commit

Commit `d4317ac5f373448b8780bdfa2b69185043ad5857` fixes the quoted TOML key for Bug Tracker. That is a valid small packaging correction. However, the CLI remains social-specific and the `auth` command primarily prints setup instructions rather than implementing a complete general connection lifecycle.

Decision: keep the packaging fix; do not mistake it for a complete CLI repair.

### 4.4 MCP mismatch

The current MCP design has advertised tool names such as provider-specific action names while dispatch expects different executor registry keys. The previous audit also identified response-ID handling and import-root defects. This must be repaired as a contract-level issue, not patched one tool at a time.

Decision: keep MCP as a required interface, but rebuild the tool registry/dispatch contract around one canonical capability model.

## 5. What Social Bridge should be built around

The primary abstraction should not be a social platform or a page in the dashboard. It should be an **integration connection and capability**.

Recommended conceptual model:

1. **Integration definition** — service identity, icon/name, supported auth methods, scopes, API/version metadata, available capabilities, docs and health requirements.
2. **Connection** — a user's authorized account instance, tenant/user ownership, credentials reference, granted scopes, status, expiry, refresh and revocation metadata.
3. **Capability/tool definition** — stable tool ID, description, input/output schema, read/write classification, required scopes, risk/approval policy, timeout and idempotency characteristics.
4. **Discovery service** — search integrations and tools, retrieve exact schemas, show missing prerequisites and identify which connection can execute a tool.
5. **Execution service** — validate identity, connection, permissions, schema, policy and arguments; invoke the connector; normalize results/errors; record audit events.
6. **Authentication service** — initiate OAuth/API-key/device flows, return authorization URLs, wait for callback/completion, refresh, revoke and rotate secrets.
7. **Job/automation service** — durable asynchronous execution, scheduling, retries, idempotency, cancellation, dead-letter state and recovery.
8. **Interfaces** — MCP, CLI, REST API, SDK and web app are adapters over the same application services. None owns a separate implementation of provider actions.
9. **Connector SDK/contract** — a clear way for contributors to add a connector with auth, capabilities, schemas, tests and documentation.
10. **Policy and audit** — per-user/tenant isolation, least privilege, explicit approval for sensitive operations, execution history and secret redaction.

This is a target design direction, not a statement that these components already exist.

## 6. First MVP: narrow enough to prove, general enough to matter

Do not attempt to reproduce every Composio integration immediately. First prove the platform architecture with a small number of representative integrations.

Recommended initial proof:
- One OAuth integration with token refresh and revocation.
- One API-key integration.
- One read-only tool and one write tool.
- One MCP client path (Claude Code) working end-to-end.
- One CLI path performing the same operation.
- One REST path performing the same operation.
- One connection manager in the web app.
- One durable background job with retry/idempotency and restart recovery.
- A deterministic fake/test connector for repeatable integration tests.

The same capability must produce the same authorization, execution, normalized result and audit behavior through each interface. Once that contract is proven, scale the connector catalogue.

## 7. Non-negotiable architecture rules

- One connector/capability implementation; multiple interface adapters.
- No hardcoded provider status, integration counts, fake analytics, simulated IDs or fake success.
- No claims of free API usage where the upstream provider charges or imposes gated access.
- No secrets in source, frontend bundles, logs, URLs or unprotected API responses.
- Never expose raw credentials to AI agents when a server-side execution boundary can be used.
- Every tool declares input/output schema, scopes, risk class and error contract.
- Default to least privilege; read-only access before write access.
- All mutating actions must have clear authorization and auditable execution.
- All background jobs need durable state, idempotency and restart recovery.
- A capability is not "supported" until the auth flow and a real operation pass automated and provider-backed tests.
- No UI expansion until the backend contracts and real capabilities exist.
- Keep a decision log and checkpoint before/after each bounded work unit.

## 8. Recommended disposition by repository area

**Preserve and improve**
- MIT license and Git history.
- Python packaging and CLI entry-point foundation.
- Provider-specific API research and potentially useful code from YouTube, Instagram, TikTok and X.
- MCP interface intent and existing tool descriptions as requirements input.
- Existing docs as historical context, not as authoritative current capability claims.

**Refactor substantially**
- `bridge_lib.py`, platform adapters, MCP server/schemas, CLI command model, job engine, Python web/API server.
- Product docs and README after architecture decision.

**Freeze or retire from active product**
- Current React feature expansion.
- Hardcoded dashboard values and static analytics.
- Static AI provider catalogue.
- Social-specific AI title generator and vendor comparison as core functionality.
- Duplicate legacy static dashboard once one frontend path is chosen.
- Unimplemented scheduling/publishing endpoints that claim success.

**Do not delete immediately**
No application files should be deleted in this audit stage. First isolate and label what is retained, deprecated, or replaced. Only remove code after replacement exists, tests prove parity where required, and the migration is documented.

## 9. Work sequence

P0 — Stop feature/UI expansion; correct README/product definition; mark false capabilities as unverified/not implemented.

P1 — Define integration, connection, capability, execution, permission and error contracts.

P2 — Rebuild MCP registry/dispatch and protocol behavior against those contracts; verify with an actual MCP client.

P3 — Implement connection lifecycle and secure secret management.

P4 — Make CLI and REST call the same application services as MCP.

P5 — Implement durable jobs/workers and prove retry/recovery/idempotency.

P6 — Choose one web frontend and connect it to real APIs; remove static/demo data.

P7 — Validate representative connectors against official APIs; add further integrations only through the connector contract.

P8 — Build SDKs and connector contribution tooling; then expand catalogue coverage.

## 10. Verification and limitations

- Source and commit-history inspection only.
- No clean Python installation or CLI smoke test was executed.
- No MCP client session was executed.
- No TypeScript dependency installation or build was executed.
- No real OAuth, external API, publishing, scheduling or background worker operation was executed.
- No independent behavioral verification was performed.
- Platform support and upstream costs/permissions require per-provider confirmation.

## 11. Decision

The correct path is **salvage and refactor, not blind continuation and not total deletion**.

The current product's social-media-specific code is reusable connector material. The current MCP/CLI/API/web layers are not yet a coherent integration platform. The React dashboard is mostly presentation work and should be frozen until it can manage real connections and execute real shared capabilities.

The next implementation objective should be a minimal, end-to-end integration vertical slice—not another dashboard, provider count, or collection of tool schemas.

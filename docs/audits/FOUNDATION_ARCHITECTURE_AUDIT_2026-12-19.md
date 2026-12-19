# Social Bridge Foundation Architecture Audit

**Date:** 2026-12-19  
**Repository:** `methaneex-oss/social-bridge`  
**Audited base commit:** `7195ac829513e56f2ca9a08db6318e24a42e1a0c`  
**Audit branch:** `audit/foundation-architecture-2026-12-19`  
**Status:** Source inspection in progress; runtime verification not performed.

## 1. Director's product definition

Social Bridge is intended to be a free, open-source alternative to OOTTO and Composio, with equal or better integration and tool-use capabilities. Its central purpose is to let people and AI agents—including Claude Code, Codex, and other compatible agents—connect services/accounts, discover available capabilities, and use those capabilities through consistent interfaces.

Required interfaces: CLI, MCP, web application, API/REST API, background workers/automation, and SDK/libraries.

The social publishing functionality may remain an important connector/domain, but it must not be mistaken for the entire product. The repository's current README and package description still position Social Bridge primarily as a social-media publishing tool. That positioning does not match the Director's product definition.

## 2. Scope and evidence standard

This report records findings from source and documentation inspection at the audited base commit. No Python package installation, TypeScript build, unit/integration test, MCP client session, live API request, OAuth flow, or real account operation was executed during this inspection.

Statuses in this report:
- **Source-confirmed defect:** directly visible in the inspected source.
- **Source-level concern:** design or implementation strongly indicates a defect, but runtime confirmation remains necessary.
- **Not verified:** documentation or code claims functionality without execution evidence.
- **Blocked:** cannot be established without an executable environment, credentials, or platform account.

No capability is classified as independently verified merely because a function, route, schema, or UI component exists.

## 3. Critical source-confirmed defects

### 3.1 MCP tool names do not route to their executors

In `social_bridge/mcp/server.py`, `handle_tools_call` dispatches with `TOOL_EXECUTORS[name]`. The schemas in `social_bridge/mcp/schemas.py` advertise names such as `youtube_upload`, `youtube_status`, `instagram_publish_reel`, `tiktok_upload`, and `x_create_post`. The executor registry instead uses keys such as `youtube`, `instagram`, `tiktok`, and `x`.

There is no mapping from the advertised tool names to the platform executors. As written, calls to those advertised names fail registry lookup. Only the matching `bridge_status` key has a direct registry entry. This is a release-blocking MCP defect.

The executor functions expect an `action` field (for example `action="upload"`), but the advertised tool schemas do not expose a corresponding action field for the individual named tools. The schema/dispatcher/executor contract is inconsistent in both tool identity and argument shape.

### 3.2 MCP protocol response IDs are discarded

The request loop reads `msg_id`, but `handle_initialize`, `handle_ping`, and `handle_tools_list` construct responses with `msg_id=None`. JSON-RPC responses must correlate to the request ID. This needs correction and protocol-level testing with actual MCP clients.

### 3.3 MCP server path setup is incorrect for package imports

The server inserts `Path(__file__).resolve().parent.parent` (the `social_bridge` package directory) into `sys.path`, then imports modules using the top-level package name `social_bridge...`. The import root for that package is the repository parent directory, not the package directory itself. The documented direct-script launch therefore has a likely import failure unless the environment happens to supply the repository root separately. Verify using the exact documented Claude Code launch command.

### 3.4 TikTok connector imports a nonexistent top-level module

`social_bridge/platforms/tiktok.py` calls `__import__("bridge_lib").load_json(...)`, while the helper is packaged as `social_bridge.bridge_lib`. No top-level `bridge_lib.py` exists in the repository tree. TikTok initialization/status therefore has a source-confirmed import-path defect in a normal package installation.

### 3.5 Facebook executor references an undefined class

`social_bridge/mcp/server.py` defines `_facebook_executor` using `FacebookPlatform`, but the module does not import that class. The executor registry still includes `facebook`, while the current platform package exports only YouTube, Instagram, TikTok, and X. Facebook MCP execution is not operational as written, regardless of whether its schema is currently advertised.

### 3.6 React web application has unresolved source references

`web-app/src/App.tsx` references `Features` and `Pricing` as route elements without importing or defining them. It imports `Schedule` but does not register a schedule route. The repository tree contains a Features page but no Pricing page. The app also imports `Container` from `react-bootstrap`, while `web-app/package.json` does not declare `react-bootstrap` or the Bootstrap package. Several page files also import React Bootstrap components. The declared dependencies do not currently establish those imports.

The TypeScript/Vite build has not been run, so the build failure is a strong source-level conclusion, not a reported build output. A clean install and `npm run build` must confirm the exact errors.

## 4. Critical web/API defects and misleading success responses

### 4.1 API status is hardcoded

`social_bridge/web/server.py` returns `true` for YouTube, Instagram, TikTok, X, and AI in `api_status()`, without checking credentials or provider connectivity. The dashboard's aggregate status cannot be treated as connection evidence.

### 4.2 Publishing endpoints return fabricated results

The current POST routes return fixed values:
- YouTube upload: `simulated_id`
- Instagram Reel: a fixed TEST permalink
- TikTok upload: a fixed video ID
- X post: a fixed tweet ID

These handlers do not invoke the corresponding platform connectors or persist/execute publish jobs. They are stubs, not publishing implementations. Returning HTTP 200 does not mean a post was queued or published.

### 4.3 Other web routes also report simulated success

The keyword-check route returns a fixed comment count. The scheduling route returns success using the submitted post ID without storing a schedule or dispatching a job. These are placeholders, not operational automation/scheduling.

### 4.4 Credential handling is inconsistent and unsafe

The shared helper stores JSON secrets under a repository-relative `secrets/` directory and attempts restrictive file permissions. The web server instead reads/writes AI keys under the hardcoded path `/mnt/sdcard/social-bridge/secrets`. Its save route writes `{key_name}.json`, while its list route searches for files ending in `_key.json`. These paths and naming conventions do not agree.

The web key-save endpoint has no visible authentication or authorization and uses user-supplied `key_name` in a filesystem path without validation. The server defaults to localhost binding, which reduces exposure in the default configuration, but the handler can be configured to bind elsewhere. It must not be exposed on a network until authentication, authorization, path validation, and secret-handling boundaries are implemented.

The README's claim that tokens are encrypted is not supported by the inspected `save_json` implementation: it writes plaintext JSON and applies filesystem permissions where supported. This is permission-restricted plaintext storage, not encryption at rest.

### 4.5 Web platform request helpers are not reliable connector paths

The web server's TikTok helper does not attach the saved TikTok bearer token or forward request data. Its X helper uses a v1.1-style account verification path under the v2 API base and silently ignores token-load errors. The web server has its own request logic instead of consistently calling the platform connector implementations, creating divergent behavior across interfaces.

## 5. Scheduling and background execution

`social_bridge/core/engine.py` currently provides an in-memory job dictionary backed by a JSON file. It can create, list, update, and retry records. The inspected module does not contain a worker loop, due-job polling, platform dispatch, scheduler process, lease/locking model, crash recovery, or idempotency mechanism.

A `scheduled_for` timestamp is stored, but storing a timestamp is not scheduling. The current engine does not establish that scheduled work will execute at the requested time, survive restart safely, or avoid duplicate publishing. The web scheduling endpoint does not use this engine.

The JSON persistence also has integrity concerns: writes are direct rather than atomic, and malformed/unreadable job data is converted to an empty job dictionary. A corrupt file could therefore appear as an empty queue instead of producing a recoverable integrity error.

## 6. Interface and architecture fragmentation

The repository currently contains:
- A Python CLI under `social_bridge/cli`.
- A Python MCP server under `social_bridge/mcp`.
- A Python HTTP server under `social_bridge/web`.
- A separate React/Vite app under `web-app`.
- Platform-specific connector classes under `social_bridge/platforms`.
- A JSON-backed publish-job model under `social_bridge/core`.

The inspected web server contains its own API request helpers and simulated publishing routes rather than delegating to the platform classes and shared job engine. The React app is a separate frontend project, while the Python web server serves `social_bridge/static/index.html`. The repository does not yet demonstrate a coherent deployment path that builds and serves the React app through the Python service. This is an architectural integration gap requiring a deliberate decision, not another UI feature.

The current package scripts expose CLI, MCP, and web entry points. That packaging metadata alone does not prove that these entry points start successfully or that their commands call a common application/service layer.

## 7. CLI capability mismatch

The CLI currently exposes `status`, `auth`, `analyze`, `titles`, `compare`, and `upload`. The upload command only accepts YouTube. The `auth` command prints setup instructions; the inspected handler does not execute an OAuth flow. The status command checks only YouTube and Instagram.

This is not a general-purpose integration CLI comparable to Composio's broad connection/tool model. It is currently a small social-media utility CLI with AI title helper commands.

## 8. Product architecture required by the Director's definition

The target architecture must be connector-agnostic and interface-independent. The following is a target boundary, not a claim that these components already exist:

1. **Connection and identity layer:** account linking, OAuth lifecycle, token refresh/revocation, secure secret storage, connection health, multiple accounts, scopes and permission visibility.
2. **Integration/connector registry:** discoverable service definitions, provider metadata, auth requirements, capabilities, input/output schemas, rate limits, and connector versions.
3. **Shared execution/runtime layer:** one implementation of each capability, invoked consistently by CLI, MCP, REST, SDK, web app, and workers.
4. **Tool discovery and policy layer:** searchable tools, machine-readable schemas, permission checks, user approval for sensitive actions, audit logs, and execution boundaries.
5. **Durable job/automation layer:** persistent queues, schedulers, workers, retries, idempotency, cancellation, timeouts, dead-letter handling, and restart recovery.
6. **Public API and SDK layer:** stable versioned contracts, generated or contract-tested SDKs, predictable errors, pagination, and compatibility policy.
7. **User-facing management layer:** web interface for connections, permissions, integrations, executions, workflows, logs, and usage. The UI must operate on real services; it must not simulate success.
8. **Agent compatibility layer:** correct MCP implementation and clear setup for Claude Code, Codex where supported, and other compatible clients. MCP is one interface, not the entire platform.

## 9. Immediate priority order

**P0 — Establish a reliable baseline**
- Freeze feature/UI expansion.
- Record the exact main commit and preserve this audit branch.
- Obtain a reproducible local/runtime environment.
- Add or identify automated checks for imports, package installation, CLI entry points, MCP protocol, API routes, and frontend build.
- Replace misleading status labels with evidence-backed states.

**P1 — Repair the shared execution contract**
- Define one canonical connector/capability interface.
- Make MCP schemas, dispatcher names, executor registration, and argument validation derive from the same contract.
- Ensure CLI, MCP, REST, and workers call the same application services.
- Remove or clearly label all stubs; never return fabricated success IDs.

**P2 — Fix connection management**
- Establish real OAuth flows, token refresh, secure storage, multiple connections, scopes, revoke/disconnect, and health checks.
- Do not claim support for a provider until its auth and a real safe operation have been verified.

**P3 — Build durable execution**
- Implement a real queue/worker/scheduler boundary with persistence, idempotency, retries, and restart recovery.
- Prove execution with a deterministic local test connector before testing external services.

**P4 — Reconcile the web application**
- Choose one frontend serving/deployment architecture.
- Ensure it calls the same backend service contracts as the other interfaces.
- Build and test from a clean dependency install before adding screens.

**P5 — Expand connectors and ecosystem**
- Add connectors based on stable contracts and official APIs.
- Publish SDKs, connector authoring documentation, and compatibility tests.
- Compare coverage with OOTTO/Composio feature-by-feature only after the base platform is reliable.

## 10. Verification ledger

| Area | Source status | Runtime tested | Independent verification |
|---|---|---|---|
| CLI | Partial social-media commands; limited platform coverage | No | No |
| MCP | Advertised names do not map to executor keys; protocol ID handling defect | No | No |
| Python web API | Multiple hardcoded/simulated responses | No | No |
| React web app | Unresolved route references and dependency gaps visible in source | No | No |
| Connections/OAuth | Partial token helpers; CLI auth only prints instructions | No | No |
| Background jobs | JSON job record model; no worker/scheduler found in inspected engine | No | No |
| Platform publishing | Connector code exists; several source-level defects and API workflows unverified | No | No |
| SDK | No public SDK surface established in inspected tree | No | No |

## 11. Explicit blockers and limits

- Live OAuth and publishing verification require provider developer credentials, authorized test accounts, and appropriate API permissions.
- Platform capabilities are constrained by each provider's official API, app review, scopes, quotas, media requirements, and terms. "Free Social Bridge" cannot make paid or restricted provider APIs free.
- This audit is based on source inspection only. It is not a claim that tests were run.
- No source code has been changed in this audit checkpoint. The only intended repository change is this documentation report on the isolated audit branch.

## 12. Next bounded objective

Complete a reproducible baseline audit in an executable environment: clean install, import checks, CLI smoke tests, MCP protocol/client test, Python API route tests, TypeScript build, and test discovery. Capture exact commands, outputs, failures, and environment details. Then produce a prioritized repair plan and implement the P0/P1 contract corrections without expanding UI or connector scope.

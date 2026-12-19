# Social Bridge implementation checkpoint — 2026-12-19

## Scope
Bounded work unit: repair the MCP tool dispatch/protocol adapter and remove connector token-helper import/path defects that prevent provider adapters from finding the shared secret store.

## Branch safety
- Working branch: `audit/foundation-architecture-2026-12-19`
- Main branch: unchanged.
- No application files deleted.
- No deployment, merge, release, or external social-account operation performed.

## Changes committed

1. `social_bridge/mcp/server.py`
   - Added explicit public MCP tool name → provider executor/action routing.
   - Ensured every advertised schema tool has a dispatch entry.
   - Removed the dead Facebook executor referencing an undefined `FacebookPlatform`.
   - Preserved JSON-RPC request IDs for initialize, ping and tools/list.
   - Suppressed responses to notifications.
   - Preserved newline-delimited stdio output.
   - Returned tool execution failures as MCP tool errors and logged diagnostics to stderr.

2. `tests/test_mcp_dispatch.py` and `tests/__init__.py`
   - Added unittest contract coverage for schema/dispatch parity, action routing, unknown tools, JSON-RPC IDs, notifications and tool errors.

3. Connector token access
   - YouTube now imports `google_access_token` from `social_bridge.bridge_lib`, not a nonexistent top-level `bridge_lib` module.
   - TikTok now uses the package's `load_json` helper rather than importing a nonexistent top-level module.
   - X now reads its token through the same canonical `load_json` helper, avoiding a working-directory-dependent secrets path.

## Evidence / commits
- MCP dispatch and JSON-RPC repair: `90d3c5388f835a69b5a1897149bdfe7b41f1a8eb`
- MCP stdio newline correction: `24a027191d439365828460837b614554ba931155`
- MCP contract tests: `1faf641ad6ef49a86086f1a6c73aae5e1ba983f4`, `36f18fcec1f670b40d96a5169eb17f2ad79609b1`
- YouTube token import correction: `9e0d787663f441649119fb8eea72aa180ec867f7`
- TikTok token helper correction: `b83324e01b61e190642e4c77f44cf191232505ab`
- X token helper/path correction: `0684ffaada7a548f62c3b301636d2628309f6535`

## Verification status
- Implemented: yes, changes are committed on the isolated branch.
- Test cases written: yes.
- Tests executed: no. The connected GitHub file interface does not provide a local Python runtime for this checkout, and no repository CI workflow has yet been established/verified. Do not describe this work as runtime-tested.
- Independent verification: pending.
- Accepted: pending Director review.
- Blocked: real provider-backed MCP operations remain unverified pending runnable environment, credentials, scopes and provider approval.

## Known remaining work
- Execute tests in a clean checkout and fix any failures.
- Verify MCP handshake and tool calls with real MCP clients (Claude Code and Codex-compatible client path).
- Audit/repair authentication flows, connector lifecycle, shared execution contracts, CLI, REST, workers, SDK and frontend integration.
- Review provider API policies/scopes and do not claim unsupported capabilities.
- Replace any mock/simulated success responses with explicit not-implemented errors until real operations exist.

## Operating rule
Do not merge to main, delete existing application code, deploy, or claim end-to-end completion on the basis of source inspection alone.

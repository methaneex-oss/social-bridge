# REST API Reference

Social Bridge exposes a local REST API over the shared integration registry. It binds to `127.0.0.1:8787` by default.

## Discovery

- `GET /api/v1/health` — process health only.
- `GET /api/v1/connectors` — connector manifests and tool counts.
- `GET /api/v1/tools?q=upload&connector=youtube` — search registered tools.
- `GET /api/v1/tools/{tool_name}` — retrieve one tool schema.

## Execution

- `POST /api/v1/tools/{tool_name}/execute`
- Request body: `{"arguments": {...}}`
- The shared registry validates arguments against each tool's JSON Schema Draft 2020-12 contract and invokes the registered executor.
- Provider failures return an error response; the API does not fabricate successful publishing IDs.

## Connections

- `POST /api/v1/auth/begin` — body: `{"connector":"youtube"}`.
- `POST /api/v1/auth/complete` — body contains `connector`, `state`, and `code`; `account_id` and `account_label` are optional when provider identity discovery is configured.
- `POST /api/v1/auth/refresh` — body contains `connector` and `connection_id`.
- `GET /api/v1/connections` — metadata only; credential values are never returned.
- `POST /api/v1/connections` — create an encrypted API-key connection; body contains `connector`, `account_id`, `api_key`, and optional `account_label`/`scopes`. Never send this request over unencrypted remote HTTP.
- `POST /api/v1/connections/{connection_id}/revoke` — local revocation only; body must contain an operator-issued `approval_id`; upstream provider grants may remain active.

OAuth configuration is supplied through `SOCIAL_BRIDGE_<CONNECTOR>_OAUTH_*` environment variables. A Fernet master key must be configured before OAuth state or tokens can be stored.

## Execution approvals
- `POST /api/v1/approvals` — create a one-time, argument-bound approval token for a write tool or connection revocation. For a write tool, body: `{"tool_name":"youtube_upload","arguments":{...},"confirm":true,"ttl_seconds":300}`. For revocation, use `{"tool_name":"revoke_connection","arguments":{"connection_id":"..."},"confirm":true}`. Remote calls require an `admin` API-key scope. The token is returned once and expires; use it only for the exact approved operation.

## Execution audit
- `GET /api/v1/audit` — list redacted execution metadata; optional `connector`, `tool_name`, `status`, and `limit` filters. Raw arguments, results, and credential values are not stored in audit events.

## Jobs

- `POST /api/v1/jobs` — queue a validated tool; optional `run_at` must be timezone-aware ISO-8601.
- `GET /api/v1/jobs` — list job metadata.
- `GET /api/v1/jobs/{job_id}` — inspect metadata without returning encrypted arguments/results.
- `POST /api/v1/jobs/{job_id}/retry` — manually retry a failed or interrupted job with a JSON body containing `confirm_external_state_checked: true` after checking provider state. Write jobs also require a fresh `approval_id` because the original one-time token was consumed on the first attempt.

Job arguments, results, and errors are encrypted at rest. Jobs are not automatically retried because the external side effect may already have happened.

## Authentication and remote binding

Loopback requests are intended for the local operator environment. Remote binding requires:

1. `SOCIAL_BRIDGE_ALLOW_REMOTE=true`.
2. `SOCIAL_BRIDGE_TLS_TERMINATED=true` to attest that a trusted reverse proxy terminates TLS.
3. At least one active API key.

Create keys with `social-bridge security create-api-key`. Send remote credentials using `Authorization: Bearer <key>`. Scopes are `read`, `execute`, `jobs`, `connections`, and `admin`. Only `admin` keys can create remote execution approvals. Keys are PBKDF2-hashed at rest and displayed only once.

Multi-tenant isolation, rate limiting, audit retention, configurable browser-origin policy, and production deployment hardening remain incomplete. Do not expose this API to untrusted networks until those controls are reviewed.

## Capability status

A connector manifest or tool schema proves that an adapter is registered; it does not prove that an account is connected or that the provider has approved the required scopes. Provider-backed tests are required before any operation is described as verified.

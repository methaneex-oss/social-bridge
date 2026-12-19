# Web frontend — deferred

The current React/Vite application is retained as historical scaffold only. It is not the source of truth for Social Bridge capabilities and must not be presented as a complete or operational product.

The project definition is a general-purpose, free, open-source integration platform for Claude Code, Codex, and other AI agents. The frontend must eventually be a client of the shared backend contracts; it must not implement separate connector, authentication, or execution logic.

## Current status

- Backend integration registry, MCP, CLI, local REST API, OAuth foundation, connection storage, job queue, and Python SDK are being developed first.
- The Python web server no longer serves the old simulated dashboard or fake publishing endpoints.
- The React UI is frozen until backend completion gates are met.
- Existing feature tables and claims about Facebook, analytics, AI provider counts, pricing, scheduling, and successful publishing are historical and unverified. Do not reuse them as current product claims.

## Frontend start gate

Frontend work may begin only after the backend has stable, tested contracts for connector discovery, connection lifecycle, tool discovery/execution, jobs, errors, and authorization. The UI must consume those APIs without duplicating business logic.

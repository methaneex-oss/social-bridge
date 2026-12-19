# Building a Social Bridge connector

Social Bridge loads trusted Python connector packages through the
social_bridge.connectors entry-point group. A connector package contributes
one or more ConnectorManifest objects; it does not implement a second MCP,
CLI, REST, or worker execution path.

## Minimal connector

    from social_bridge.integrations.registry import (
        ConnectorManifest,
        IntegrationRegistry,
        ToolDefinition,
    )

    def register(registry: IntegrationRegistry) -> None:
        registry.register(ConnectorManifest(
            key="example",
            display_name="Example Service",
            description="A demonstration provider connector.",
            categories=("developer-tools",),
            auth_methods=("api_key",),
            tools=(
                ToolDefinition(
                    name="example_get_profile",
                    description="Read the connected Example Service profile.",
                    input_schema={
                        "type": "object",
                        "properties": {
                            "connection_id": {"type": "string"},
                        },
                        "required": ["connection_id"],
                        "additionalProperties": False,
                    },
                    executor=get_profile,
                    required_scopes=("profile.read",),
                    risk_level="read",
                ),
            ),
        ))

    def get_profile(arguments: dict):
        from social_bridge.connections import ConnectionStore
        api_key = ConnectionStore().get_api_key(arguments["connection_id"])
        return example_service_client(api_key).get_profile()

The executor and example_service_client above are illustrative; replace them
with the provider's official API client and error handling. Do not return the
credential or log it.

## Package registration

In the connector package's pyproject.toml:

    [project.entry-points."social_bridge.connectors"]
    example = "social_bridge_example:register"

Install the package in the same Python environment as Social Bridge. The entry
point is imported at Social Bridge startup and must return a ConnectorManifest
(or a factory that returns one). Installed entry points execute arbitrary Python
code with the Social Bridge process's privileges. Only install packages from
sources the operator trusts.

## Contract requirements

- Use a normalized, globally unique connector key and globally unique tool names.
- Declare authentication methods, provider scopes, and tool risk accurately.
- Use JSON Schema Draft 2020-12 for every tool's input_schema.
- Require an explicit connection_id for tools that depend on a stored account.
- Declare OAuth scopes exactly as returned by the provider. API-key scope labels
  are operator declarations and must not be described as provider-verified.
- Mark every side-effecting tool as risk_level="write" or "destructive" and set
  requires_approval=True.
- Set idempotent=False unless the provider operation is demonstrably idempotent
  or has a provider-enforced idempotency key.
- Validate provider responses before reporting success. Never invent IDs,
  permalinks, analytics, or completion states.
- Keep credentials out of schemas, logs, errors, and results.
- Use HTTPS for provider endpoints and reject unsafe redirects.
- Add mocked contract tests for success, provider rejection, malformed
  responses, timeouts, retries, and ambiguous side-effect outcomes.
- Add provider-backed tests with approved test accounts before claiming the
  operation is independently verified.

## Shared lifecycle

Use ConnectionStore for encrypted credential persistence and metadata.
Use OAuth2Client only where the provider's OAuth behavior is compatible with
its configured Authorization Code flow; provider-specific OAuth flows must be
implemented explicitly rather than forced into a false generic model.
Use the shared registry for execution, the job queue for background work, and
the audit store for redacted execution metadata.

The registry validates schemas, connector ownership, required scopes, and
one-time approvals. MCP, CLI, REST, SDK, and workers expose the same registered
tools. Do not duplicate tool definitions or provider dispatch tables in an
interface adapter.

## Verification

A connector is not considered complete because its package installs or its
manifest appears in discovery. Verify its public schema, auth lifecycle,
least-privilege scopes, real provider behavior, failure handling, and operation
reconciliation independently.

"""In-process Python SDK over shared Social Bridge backend services."""
from __future__ import annotations

from typing import Any

from social_bridge.connections import ConnectionStore
from social_bridge.auth import OAuth2Client, OAuth2Config
from social_bridge.audit import ExecutionAuditStore
from social_bridge.approvals import ApprovalStore
from social_bridge.integrations import get_default_registry
from social_bridge.jobs import JobQueue


class SocialBridgeClient:
    """Use the same registry, connection store and queue as the CLI/MCP/REST.

    This in-process SDK does not create an alternate provider execution path.
    It is intended for trusted Python applications running alongside Social
    Bridge. Remote applications should use RemoteSocialBridgeClient with a
    scoped API key when connecting to a remote deployment.
    """

    def __init__(
        self,
        *,
        registry=None,
        connections: ConnectionStore | None = None,
        jobs: JobQueue | None = None,
        approvals: ApprovalStore | None = None,
    ):
        self.registry = registry or get_default_registry()
        self.connections = connections or ConnectionStore()
        self.jobs = jobs or JobQueue()
        self.approvals = approvals or ApprovalStore(self.connections.database_path)

    def connectors(self, query: str | None = None) -> list[dict[str, Any]]:
        return [{
            "key": item.key,
            "display_name": item.display_name,
            "description": item.description,
            "categories": list(item.categories),
            "auth_methods": list(item.auth_methods),
            "tools": len(item.tools),
        } for item in self.registry.connectors(query)]

    def search_tools(
        self, query: str | None = None, connector: str | None = None,
    ) -> list[dict[str, Any]]:
        return [{
            **tool.public_schema(),
            "connector": manifest.key,
        } for manifest, tool in self.registry.tools(query, connector)]

    def tool_schema(self, name: str) -> dict[str, Any]:
        manifest, tool = self.registry.tool(name)
        return {"connector": manifest.key, **tool.public_schema()}

    def execute(self, name: str, arguments: dict[str, Any] | None = None) -> Any:
        return self.registry.execute(name, arguments, actor_id="python-sdk")

    def enqueue(
        self, name: str, arguments: dict[str, Any], *,
        idempotency_key: str | None = None,
    ):
        self.registry.authorize(name, arguments)
        return self.jobs.enqueue(
            name, arguments, idempotency_key=idempotency_key,
        )

    def get_job(self, job_id: str):
        return self.jobs.get(job_id)

    def list_jobs(self, status: str | None = None, limit: int = 100):
        return self.jobs.list(status=status, limit=limit)

    def retry_job(
        self, job_id: str, *, confirm_external_state_checked: bool,
        approval_id: str | None = None,
    ):
        return self.jobs.retry(
            job_id, confirm_external_state_checked=confirm_external_state_checked,
            approval_id=approval_id,
        )

    def begin_auth(self, connector: str):
        client = OAuth2Client(OAuth2Config.from_environment(connector), self.connections)
        return client.begin()

    def complete_auth(
        self, connector: str, state: str, code: str, account_id: str | None = None,
        account_label: str | None = None,
    ):
        client = OAuth2Client(OAuth2Config.from_environment(connector), self.connections)
        return client.complete(state, code, account_id, account_label=account_label)

    def refresh_connection(self, connector: str, connection_id: str):
        client = OAuth2Client(OAuth2Config.from_environment(connector), self.connections)
        return client.refresh(connection_id)

    def revoke_connection(self, connection_id: str, *, approval_id: str) -> None:
        """Revoke locally after consuming a one-time operator approval."""
        self.approvals.consume(
            approval_id, "social_bridge", "revoke_connection",
            {"connection_id": connection_id},
        )
        self.connections.revoke(connection_id)

    def create_approval(
        self, tool_name: str, arguments: dict, *,
        ttl_seconds: int = 300, confirm: bool = False,
    ) -> str:
        if confirm is not True:
            raise ValueError("Explicit confirmation is required to create a tool approval")
        if tool_name == "revoke_connection":
            if not isinstance(arguments, dict) or set(arguments) != {"connection_id"}:
                raise ValueError("revoke_connection approval requires exactly one connection_id")
            self.connections.get_metadata(arguments["connection_id"])
            return self.approvals.create(
                "social_bridge", "revoke_connection", arguments,
                ttl_seconds=ttl_seconds,
            )
        manifest, tool = self.registry.tool(tool_name)
        if not tool.requires_approval:
            raise ValueError(f"{tool_name} does not require an approval token")
        self.registry.authorize(tool_name, {**arguments, "approval_id": "pending-validation"})
        return self.approvals.create(
            manifest.key, tool_name, arguments, ttl_seconds=ttl_seconds,
        )

    def list_audit(
        self, *, connector: str | None = None, tool_name: str | None = None,
        status: str | None = None, limit: int = 100,
    ):
        return ExecutionAuditStore().list(
            connector=connector, tool_name=tool_name, status=status, limit=limit,
        )

    def add_api_key_connection(
        self, connector: str, account_id: str, api_key: str, *,
        account_label: str | None = None, scopes: tuple[str, ...] = (),
    ):
        return self.connections.save_api_key(
            connector, account_id, api_key,
            account_label=account_label, scopes=scopes,
        )

    def list_connections(self, connector: str | None = None):
        return self.connections.list(connector=connector)

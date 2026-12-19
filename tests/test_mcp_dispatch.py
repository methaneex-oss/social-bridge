"""Contract tests for the MCP adapter and shared integration registry."""
import unittest
import os
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from social_bridge.integrations.registry import (
    ConnectorManifest, IntegrationRegistry, ToolDefinition,
)
from social_bridge.mcp import schemas, server
from social_bridge.connections import ConnectionStore
from social_bridge.security.secrets import SecretCipher
from social_bridge.approvals import ApprovalStore


class IntegrationRegistryTests(unittest.TestCase):
    def test_installed_connector_entry_points_are_loaded(self):
        manifest = ConnectorManifest("plugin", "Plugin", "Installed plugin")
        entry = SimpleNamespace(name="plugin", group="social_bridge.connectors", load=lambda: (lambda: manifest))
        with patch("social_bridge.integrations.registry.entry_points", return_value=[entry]):
            registry = IntegrationRegistry()
            self.assertEqual(registry.load_entry_points(), ["plugin"])
            self.assertEqual(registry.connector("plugin").display_name, "Plugin")

    def test_duplicate_connector_is_rejected(self):
        registry = IntegrationRegistry()
        manifest = ConnectorManifest("sample", "Sample", "Example")
        registry.register(manifest)
        with self.assertRaisesRegex(ValueError, "already registered"):
            registry.register(manifest)

    def test_duplicate_tool_name_is_rejected(self):
        registry = IntegrationRegistry()
        tool = ToolDefinition("same", "example", {"type": "object"}, lambda args: {})
        registry.register(ConnectorManifest("one", "One", "First", tools=(tool,)))
        with self.assertRaisesRegex(ValueError, "already registered"):
            registry.register(ConnectorManifest("two", "Two", "Second", tools=(tool,)))

    def test_tool_search_and_execution_use_registered_executor(self):
        registry = IntegrationRegistry()
        tool = ToolDefinition(
            "sample_echo", "Echo supplied text",
            {"type": "object", "properties": {"text": {"type": "string"}}},
            lambda args: {"echo": args["text"]},
        )
        registry.register(ConnectorManifest("sample", "Sample", "Example", tools=(tool,)))
        self.assertEqual(registry.tools(query="echo")[0][1].name, "sample_echo")
        self.assertEqual(registry.execute("sample_echo", {"text": "hello"}), {"echo": "hello"})


class MCPDispatchTests(unittest.TestCase):
    def test_advertised_provider_tools_match_registry(self):
        registry = server.get_default_registry()
        advertised = set(schemas.SCHEMAS) - set(schemas.META_SCHEMAS)
        self.assertEqual(advertised, {tool.name for _, tool in registry.tools()})

    def test_execution_audit_meta_tool_returns_redacted_events(self):
        expected = [{"id": "event-1", "tool_name": "youtube_status", "status": "succeeded"}]
        with patch("social_bridge.mcp.server.ExecutionAuditStore") as store:
            store.return_value.list.return_value = expected
            result = server.dispatch_tool(
                "list_execution_events", {"connector": "youtube"},
            )
        self.assertEqual(result["events"], expected)

    def test_oauth_complete_tool_allows_provider_identity_discovery(self):
        required = schemas.META_SCHEMAS["complete_auth"]["inputSchema"]["required"]
        self.assertNotIn("account_id", required)
        self.assertIn("state", required)
        self.assertIn("code", required)

    def test_retry_tool_requires_external_state_confirmation(self):
        required = schemas.META_SCHEMAS["retry_job"]["inputSchema"]["required"]
        self.assertIn("confirm_external_state_checked", required)

    def test_social_write_tools_require_operator_approval_tokens(self):
        registry = server.get_default_registry()
        for name in (
            "youtube_upload", "youtube_set_thumbnail",
            "instagram_publish_reel", "instagram_publish_image",
            "tiktok_upload", "x_upload_media", "x_create_post",
        ):
            _, tool = registry.tool(name)
            self.assertTrue(tool.requires_approval, name)
            self.assertIn("approval_id", tool.input_schema["required"], name)
            self.assertFalse(tool.public_schema()["annotations"]["readOnlyHint"], name)

    def test_supported_provider_tools_accept_explicit_connection_ids(self):
        registry = server.get_default_registry()
        for name in (
            "youtube_status", "youtube_upload", "youtube_set_thumbnail", "youtube_my_videos",
            "instagram_status", "instagram_publish_reel", "instagram_publish_image",
            "tiktok_status", "tiktok_creator_info", "tiktok_upload",
            "x_status", "x_upload_media", "x_create_post",
        ):
            _, tool = registry.tool(name)
            self.assertIn("connection_id", tool.input_schema["properties"], name)

    def test_all_meta_tools_are_advertised(self):
        self.assertTrue(set(schemas.META_SCHEMAS).issubset(schemas.SCHEMAS))

    def test_search_tools_meta_tool(self):
        result = server.dispatch_tool("search_tools", {"query": "upload", "connector": "youtube"})
        self.assertIn("youtube_upload", {tool["name"] for tool in result["tools"]})

    def test_get_tool_schema_meta_tool(self):
        result = server.dispatch_tool("get_tool_schema", {"name": "youtube_upload"})
        self.assertEqual(result["name"], "youtube_upload")
        self.assertIn("inputSchema", result)

    def test_get_tool_schema_returns_meta_tool_contracts(self):
        result = server.dispatch_tool("get_tool_schema", {"name": "revoke_connection"})
        self.assertIn("approval_id", result["inputSchema"]["required"])

    def test_execute_tool_meta_tool_routes_to_registry(self):
        with patch("social_bridge.integrations.registry.IntegrationRegistry.execute",
                   return_value={"ok": True}) as execute:
            result = server.dispatch_tool("execute_tool", {
                "name": "youtube_status", "arguments": {},
            })
        self.assertEqual(result, {"ok": True})
        execute.assert_called_once_with("youtube_status", {})

    def test_unknown_tool_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown tool"):
            server.dispatch_tool("not_a_real_tool", {})

    def test_jsonrpc_request_ids_are_preserved(self):
        for method, params in (
            ("initialize", {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "test-client", "version": "1.0"},
            }),
            ("ping", {}),
            ("tools/list", {}),
        ):
            response = server.process_message({
                "jsonrpc": "2.0", "id": "request-17",
                "method": method, "params": params,
            })
            self.assertEqual(response["id"], "request-17")
            self.assertEqual(response["jsonrpc"], "2.0")
            self.assertIn("result", response)

    def test_initialize_negotiates_supported_protocol_version(self):
        response = server.process_message({
            "jsonrpc": "2.0", "id": 2, "method": "initialize",
            "params": {
                "protocolVersion": "unknown-version",
                "capabilities": {},
                "clientInfo": {"name": "test-client", "version": "1.0"},
            },
        })
        self.assertEqual(response["result"]["protocolVersion"], "2025-11-25")

    def test_initialize_rejects_missing_required_fields(self):
        response = server.process_message({
            "jsonrpc": "2.0", "id": 3, "method": "initialize",
            "params": {"protocolVersion": "2025-11-25"},
        })
        self.assertEqual(response["error"]["code"], -32602)

    def test_notification_with_id_is_rejected_as_invalid_request(self):
        response = server.process_message({
            "jsonrpc": "2.0", "id": 4,
            "method": "notifications/initialized",
        })
        self.assertEqual(response["error"]["code"], -32600)

    def test_tools_call_rejects_non_object_arguments_as_invalid_params(self):
        response = server.process_message({
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "youtube_status", "arguments": []},
        })
        self.assertEqual(response["error"]["code"], -32602)

    def test_connection_revocation_requires_one_time_operator_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {
                "SOCIAL_BRIDGE_DATABASE": temp + "/mcp-revoke.sqlite3",
                "SOCIAL_BRIDGE_MASTER_KEY": SecretCipher.generate_key(),
            }):
                connection = ConnectionStore().save(
                    "sample", "account-1", "encrypted-token",
                )
                with self.assertRaisesRegex(ValueError, "approval_id is required"):
                    server.dispatch_tool("revoke_connection", {
                        "connection_id": connection.id,
                        "approval_id": "",
                    })
                approval = ApprovalStore().create(
                    "social_bridge", "revoke_connection",
                    {"connection_id": connection.id},
                )
                result = server.dispatch_tool("revoke_connection", {
                    "connection_id": connection.id,
                    "approval_id": approval,
                })
                self.assertEqual(result["status"], "locally_revoked")
                with self.assertRaises(PermissionError):
                    ConnectionStore().get_credential(connection.id)

    def test_tools_list_paginates_and_rejects_bad_cursor(self):
        registry = IntegrationRegistry()
        tools = tuple(
            ToolDefinition(
                f"plugin_tool_{index}", f"Plugin tool {index}",
                {"type": "object", "properties": {}, "additionalProperties": False},
                lambda arguments: {"ok": True},
            )
            for index in range(55)
        )
        registry.register(ConnectorManifest(
            "plugin", "Plugin", "Dynamically installed plugin", tools=tools,
        ))
        with patch.object(server, "get_default_registry", return_value=registry):
            first = server.handle_tools_list({}, 1)
            self.assertEqual(len(first["result"]["tools"]), 50)
            second = server.handle_tools_list({"cursor": first["result"]["nextCursor"]}, 2)
            self.assertEqual(len(second["result"]["tools"]), 19)
            bad = server.handle_tools_list({"cursor": "not-valid"}, 3)
            self.assertIn("error", bad)

    def test_tools_list_includes_runtime_installed_plugin_tools(self):
        registry = IntegrationRegistry()
        registry.register(ConnectorManifest(
            "custom", "Custom", "Runtime plugin",
            tools=(ToolDefinition(
                "custom_echo", "Echo input",
                {"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"]},
                lambda arguments: {"echo": arguments["value"]},
            ),),
        ))
        with patch.object(server, "get_default_registry", return_value=registry):
            response = server.handle_tools_list({}, 1)
            names = {item["name"] for item in response["result"]["tools"]}
            self.assertIn("custom_echo", names)
            result = server.dispatch_tool("custom_echo", {"value": "dynamic"})
        self.assertEqual(result, {"echo": "dynamic"})

    def test_jsonrpc_requests_without_ids_are_notifications(self):
        response = server.process_message({
            "jsonrpc": "2.0", "method": "ping", "params": {},
        })
        self.assertIsNone(response)

    def test_non_string_method_is_rejected_without_crashing(self):
        response = server.process_message({
            "jsonrpc": "2.0", "id": 8, "method": ["tools/list"],
        })
        self.assertEqual(response["error"]["code"], -32600)

    def test_empty_array_params_are_not_treated_as_empty_objects(self):
        response = server.process_message({
            "jsonrpc": "2.0", "id": 8, "method": "tools/list", "params": [],
        })
        self.assertEqual(response["error"]["code"], -32602)

    def test_malformed_method_params_return_invalid_params(self):
        response = server.process_message({
            "jsonrpc": "2.0", "id": 7, "method": "tools/call",
            "params": ["not", "an", "object"],
        })
        self.assertEqual(response["error"]["code"], -32602)

    def test_notifications_do_not_receive_responses(self):
        self.assertIsNone(server.process_message({
            "jsonrpc": "2.0", "method": "notifications/initialized",
            "params": {},
        }))

    def test_tool_execution_errors_are_reported_as_tool_errors(self):
        with patch.object(server, "dispatch_tool", side_effect=RuntimeError("offline")):
            response = server.handle_tools_call({
                "jsonrpc": "2.0", "id": 9,
                "params": {"name": "youtube_status", "arguments": {}},
            })
        self.assertEqual(response["id"], 9)
        self.assertTrue(response["result"]["isError"])
        self.assertIn("provider execution failed", response["result"]["content"][0]["text"])
        self.assertNotIn("offline", response["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()

"""MCP newline-delimited stdio integration tests."""
import io
import json
import unittest
from unittest.mock import patch

from social_bridge.mcp.server import main


class MCPStdioTests(unittest.TestCase):
    def test_initialize_and_notifications_use_newline_delimited_json(self):
        requests = [
            {"jsonrpc": "2.0", "id": "hello", "method": "initialize",
             "params": {
                 "protocolVersion": "2025-11-25",
                 "capabilities": {},
                 "clientInfo": {"name": "stdio-test", "version": "1.0"},
             }},
            {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
            {"jsonrpc": "2.0", "method": "ping"},
        ]
        source = io.StringIO("\n".join(json.dumps(item) for item in requests) + "\n")
        output = io.StringIO()
        with patch("sys.stdin", source), patch("sys.stdout", output):
            main()
        lines = output.getvalue().splitlines()
        self.assertEqual(len(lines), 1)
        response = json.loads(lines[0])
        self.assertEqual(response["id"], "hello")
        self.assertEqual(response["result"]["serverInfo"]["name"], "social-bridge")

    def test_invalid_json_returns_parse_error(self):
        source = io.StringIO("{not-json}\n")
        output = io.StringIO()
        with patch("sys.stdin", source), patch("sys.stdout", output):
            main()
        response = json.loads(output.getvalue())
        self.assertEqual(response["error"]["code"], -32700)


if __name__ == "__main__":
    unittest.main()

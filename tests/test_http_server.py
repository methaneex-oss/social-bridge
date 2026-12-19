"""Real HTTP server integration smoke tests."""
import json
import threading
import unittest
from urllib.request import urlopen
from http.server import ThreadingHTTPServer

from social_bridge.web.server import Handler
from social_bridge.sdk import RemoteSocialBridgeClient, SocialBridgeAPIError


class HTTPServerIntegrationTests(unittest.TestCase):
    def test_remote_sdk_uses_same_rest_contracts(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            client = RemoteSocialBridgeClient(base)
            self.assertIn("youtube", {item["key"] for item in client.connectors()})
            self.assertIn("youtube_upload", {
                item["name"] for item in client.search_tools("upload", "youtube")
            })
            self.assertEqual(client.tool_schema("youtube_upload")["name"], "youtube_upload")
            with self.assertRaises(SocialBridgeAPIError) as error:
                client.execute("youtube_upload", {"unexpected": True})
            self.assertEqual(error.exception.status_code, 400)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_loopback_server_serves_health_and_discovery(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            with urlopen(base + "/api/v1/health", timeout=5) as response:
                health = json.loads(response.read())
                self.assertEqual(response.status, 200)
                self.assertTrue(health["ok"])
            with urlopen(base + "/api/v1/connectors", timeout=5) as response:
                connectors = json.loads(response.read())
                self.assertIn("youtube", {item["key"] for item in connectors["connectors"]})
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()

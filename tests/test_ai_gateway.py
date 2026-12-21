import io
import json
import os
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_gateway as gateway


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.requests.append((self.path, dict(self.headers), json.loads(raw)))
        if self.server.redirect:
            self.send_response(307)
            self.send_header("Location", "/redirect-target")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(self.server.payload)))
        self.end_headers()
        self.wfile.write(self.server.payload)


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.server.requests = []
        self.server.redirect = False
        self.server.payload = json.dumps({
            "choices": [{"message": {"content": "Hi\x1b[31m\nready"}}]
        }).encode()
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def test_explicit_prompt_only_and_sanitized_response(self):
        output = gateway.chat("local-model", "Hello", base_url=self.url)
        self.assertEqual(output, "Hi[31m\nready")
        path, headers, body = self.server.requests[0]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(body["messages"], [{"role": "user", "content": "Hello"}])
        self.assertEqual(body["model"], "local-model")
        self.assertFalse(body["stream"])
        self.assertEqual(body["max_tokens"], 2048)
        self.assertNotIn("Authorization", headers)

    def test_auth_only_when_requested(self):
        with patch.dict(os.environ, {"MOXY_TEST_KEY": "test-token"}):
            gateway.chat("model", "prompt", base_url=self.url, api_key_env="MOXY_TEST_KEY")
        self.assertEqual(self.server.requests[0][1]["Authorization"], "Bearer test-token")

    def test_redirect_rejected(self):
        self.server.redirect = True
        with self.assertRaisesRegex(gateway.AIError, "HTTP 307"):
            gateway.chat("model", "prompt", base_url=self.url)
        self.assertEqual(len(self.server.requests), 1)

    def test_bad_response(self):
        self.server.payload = b'{"choices":[]}'
        with self.assertRaisesRegex(gateway.AIError, "unsupported response"):
            gateway.chat("model", "prompt", base_url=self.url)

    def test_response_size_bound(self):
        with patch.object(gateway, "MAX_RESPONSE_BYTES", 8):
            with self.assertRaisesRegex(gateway.AIError, "size limit"):
                gateway.chat("model", "prompt", base_url=self.url)

    def test_missing_key_does_not_connect(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(gateway.AIError, "missing or invalid"):
                gateway.chat("model", "prompt", base_url=self.url, api_key_env="MISSING")
        self.assertEqual(self.server.requests, [])


class GatewayValidationTests(unittest.TestCase):
    def test_requires_tls_for_remote(self):
        with self.assertRaisesRegex(gateway.AIError, "require HTTPS"):
            gateway.endpoint_url("http://example.com/v1")
        self.assertEqual(gateway.endpoint_url("https://example.com/v1/"),
                         "https://example.com/v1/chat/completions")

    def test_loopback_endpoints(self):
        for url in ("http://127.0.0.1:11434/v1", "http://localhost:1234/v1",
                    "http://[::1]:1234/v1"):
            with self.subTest(url=url):
                self.assertEqual(gateway.endpoint_url(url), url + "/chat/completions")

    def test_invalid_urls(self):
        for url in ("file:///tmp/config", "https://user:password@example.com/v1",
                    "https://example.com?q=secret", "https://example.com/#fragment",
                    "https://example.com:bad", "https://example.com\n"):
            with self.subTest(url=url), self.assertRaises(gateway.AIError):
                gateway.endpoint_url(url)

    def test_input_bounds(self):
        with self.assertRaises(gateway.AIError):
            gateway.chat("model", "x" * (gateway.MAX_PROMPT_CHARS + 1))
        with self.assertRaises(gateway.AIError):
            gateway.chat("model", "prompt", timeout=0)

    def test_unpaired_surrogate_and_c1_removed(self):
        self.assertEqual(gateway.terminal_text("a\ud800\x9b\r\nb"), "a\nb")

    def test_cli_ai_text_only(self):
        with patch.object(gateway, "chat", return_value="echo hello") as chat, \
                patch.object(cli.native, "launch_native") as launch, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(["ai", "--model", "local", "help"]), 0)
        self.assertEqual(output.getvalue().strip(), "echo hello")
        chat.assert_called_once()
        launch.assert_not_called()

    def test_cli_failure_has_nonzero_status(self):
        with patch.object(gateway, "chat", side_effect=gateway.AIError("Unavailable")), \
                redirect_stderr(io.StringIO()) as output:
            self.assertEqual(cli.main(["ai", "--model", "local", "help"]), 1)
        self.assertIn("Unavailable", output.getvalue())

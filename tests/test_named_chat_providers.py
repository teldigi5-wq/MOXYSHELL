"""Offline transport and profile tests for explicitly selected cloud chat APIs."""
from moxyshell import __version__

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from email.message import Message
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_gateway as g, ai_providers as p, ai_profiles, ai_conversation


TARGETS = (
    ("openrouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    ("groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY"),
)
MESSAGES = [{"role": "user", "content": "hello"}]


class FakeResponse(io.BytesIO):
    def __init__(self, payload, content_type):
        super().__init__(payload)
        self.headers = Message()
        self.headers["Content-Type"] = content_type


class NamedProviderTests(unittest.TestCase):
    def request(self, action, payload, content_type="application/json"):
        with patch.dict("os.environ", {key: "fake-" + name for name, _, key in TARGETS}, clear=True):
            with patch.object(g, "build_opener") as build:
                open_request = build.return_value.open
                open_request.return_value = FakeResponse(payload, content_type)
                result = action()
                open_request.assert_called_once()
                req = open_request.call_args.args[0]
                return result, req

    def test_default_endpoints(self):
        for name, base, key in TARGETS:
            with self.subTest(provider=name):
                self.assertEqual(p.resolve_endpoint(name, None, key), base)
                self.assertEqual(p.resolve_endpoint(name, base + "/", key), base)

    def test_buffered_requests_and_bearer_auth(self):
        payload = json.dumps({"choices": [{"message": {"content": "Hi"}, "finish_reason": "stop"}]}).encode()
        for name, base, key in TARGETS:
            with self.subTest(provider=name):
                result, req = self.request(lambda: p.chat_response(name, "model", "hello", api_key_env=key), payload)
                self.assertEqual(result, g.ChatResult("Hi"))
                self.assertEqual(req.full_url, base + "/chat/completions")
                self.assertEqual(req.get_header("Authorization"), "Bearer fake-" + name)
                self.assertEqual(req.get_header("User-agent"), f"MOXYSHELL/{__version__}")
                self.assertEqual(json.loads(req.data), {
                    "model": "model", "messages": MESSAGES, "stream": False, "max_tokens": 2048,
                })

    def test_stream_requests(self):
        payload = (b'data: {"choices":[{"delta":{"content":"Hi"}}]}\n\n'
                   b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
                   b'data: [DONE]\n\n')
        for name, base, key in TARGETS:
            with self.subTest(provider=name):
                chunks = []
                result, req = self.request(
                    lambda: p.stream_response(name, "model", MESSAGES, on_text=chunks.append, api_key_env=key),
                    payload, "text/event-stream")
                self.assertEqual(result, g.ChatResult("Hi"))
                self.assertEqual(chunks, ["Hi"])
                self.assertEqual(req.full_url, base + "/chat/completions")
                self.assertEqual(req.get_header("Authorization"), "Bearer fake-" + name)
                self.assertEqual(req.get_header("User-agent"), f"MOXYSHELL/{__version__}")
                self.assertTrue(json.loads(req.data)["stream"])

    def test_model_discovery(self):
        for name, base, key in TARGETS:
            with self.subTest(provider=name):
                result, req = self.request(lambda: p.list_models(name, api_key_env=key),
                                           b'{"data":[{"id":"model"}]}')
                self.assertEqual(result, ("model",))
                self.assertEqual(req.full_url, base + "/models")
                self.assertEqual(req.get_method(), "GET")
                self.assertIsNone(req.data)
                self.assertEqual(req.get_header("Authorization"), "Bearer fake-" + name)
                self.assertEqual(req.get_header("User-agent"), f"MOXYSHELL/{__version__}")

    def test_all_routes_reject_unsafe_endpoint_or_key_reference(self):
        for name, base, key in TARGETS:
            for url, env in ((g.DEFAULT_BASE_URL, key), ("https://other.example/v1", key),
                             (base, None), (base, "invalid-key-name"), (base + "?x=1", key)):
                with self.subTest(provider=name, url=url, env=env), patch.object(g, "build_opener") as build:
                    options = dict(base_url=url, api_key_env=env)
                    calls = (
                        lambda: p.chat_response(name, "m", "hello", **options),
                        lambda: p.conversation_response(name, "m", MESSAGES, **options),
                        lambda: p.stream_response(name, "m", MESSAGES, on_text=lambda _: None, **options),
                        lambda: p.list_models(name, **options),
                    )
                    for call in calls:
                        with self.assertRaises(g.AIError):
                            call()
                    build.assert_not_called()

    def test_missing_key_never_connects(self):
        for name, _, key in TARGETS:
            with self.subTest(provider=name), patch.dict("os.environ", {}, clear=True), patch.object(g, "build_opener") as build:
                for call in (lambda: p.chat_response(name, "m", "hello", api_key_env=key),
                             lambda: p.stream_response(name, "m", MESSAGES, on_text=lambda _: None, api_key_env=key),
                             lambda: p.list_models(name, api_key_env=key)):
                    with self.assertRaisesRegex(g.AIError, "missing or invalid"):
                        call()
                build.assert_not_called()

    def test_profile_round_trip_and_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ai_profiles.ProfileStore(directory)
            with patch.object(ai_profiles, "ProfileStore", return_value=store), redirect_stdout(io.StringIO()):
                for name, base, key in TARGETS:
                    self.assertEqual(cli.main(["ai-profile", "add", name, "--provider", name,
                                               "--model", "m", "--api-key-env", key]), 0)
                    saved = store.get(name)
                    self.assertEqual((saved.provider, saved.base_url, saved.api_key_env), (name, base, key))
                    data = json.loads((Path(directory) / f"profile-{name}.json").read_text())
                    self.assertEqual(data["version"], 2)
                    self.assertEqual(set(data), {"version", "provider", "model", "base_url", "api_key_env"})
                    result, req = self.request(lambda: cli.main(["ai", "--profile", name, "hello"]),
                        b'{"choices":[{"message":{"content":"Hi"},"finish_reason":"stop"}]}')
                    self.assertEqual(result, 0)
                    self.assertEqual(req.full_url, base + "/chat/completions")

    def test_switch_between_cloud_and_local_clears_context_and_key(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ai_profiles.ProfileStore(directory)
            store.add("local", ai_profiles.AIProfile("qwen"))
            for name, _, key in TARGETS:
                store.add(name, ai_profiles.AIProfile("m", api_key_env=key, provider=name))
            c = ai_conversation.Conversation("m", provider="groq", api_key_env="GROQ_API_KEY", stream=True)
            payload = (b'data: {"choices":[{"delta":{"content":"hello"}}]}\n\n'
                       b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
                       b'data: [DONE]\n\n')
            for name, base, _ in TARGETS:
                c.switch_profile(name, store)
                self.assertEqual(c.turn_count, 0)
                _, req = self.request(lambda: c.ask("private", on_text=lambda _: None), payload, "text/event-stream")
                self.assertEqual(req.full_url, base + "/chat/completions")
                self.assertEqual(json.loads(req.data)["messages"], [{"role": "user", "content": "private"}])
                self.assertEqual(c.turn_count, 1)
            c.switch_profile("local", store)
            self.assertEqual(c.turn_count, 0)
            self.assertIsNone(c.api_key_env)
            _, req = self.request(lambda: c.ask("public", on_text=lambda _: None), payload, "text/event-stream")
            self.assertEqual(req.full_url, g.DEFAULT_BASE_URL + "/chat/completions")
            self.assertIsNone(req.get_header("Authorization"))
            self.assertEqual(json.loads(req.data)["messages"], [{"role": "user", "content": "public"}])

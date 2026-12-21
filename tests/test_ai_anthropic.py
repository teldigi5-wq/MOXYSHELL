"""Offline Claude Messages API transport, safety and profile tests."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_gateway as g, ai_anthropic, ai_providers as p, ai_profiles, ai_conversation

BASE = g.ANTHROPIC_BASE_URL
KEY = "ANTHROPIC_API_KEY"
MODEL = "claude-example"
MESSAGES = [{"role": "user", "content": "hello"}]


def answer(blocks=None, reason="end_turn"):
    return {"type": "message", "role": "assistant", "stop_reason": reason,
            "content": [{"type": "text", "text": "hi"}] if blocks is None else blocks}


class AnthropicTests(unittest.TestCase):
    def request(self, action, result):
        with patch.dict("os.environ", {KEY: "fake-anthropic-key"}, clear=True), patch.object(g, "build_opener") as build:
            opener = build.return_value.open
            opener.return_value = io.BytesIO(json.dumps(result).encode())
            value = action()
            opener.assert_called_once()
            return value, opener.call_args.args[0]

    def test_messages_request_and_versioned_bearer_auth(self):
        messages = MESSAGES + [{"role": "assistant", "content": "old"}, {"role": "user", "content": "new"}]
        value, req = self.request(lambda: p.conversation_response("anthropic", MODEL, messages,
                                                                  api_key_env=KEY, max_tokens=128), answer())
        self.assertEqual(value, g.ChatResult("hi"))
        self.assertEqual(req.full_url, BASE + "/messages")
        self.assertEqual(req.get_header("Authorization"), "Bearer fake-anthropic-key")
        self.assertEqual(req.get_header("Anthropic-version"), "2026-10-21")
        self.assertIsNone(req.get_header("X-goog-api-key"))
        self.assertEqual(req.get_header("User-agent"), g.USER_AGENT)
        self.assertEqual(json.loads(req.data), {"model": MODEL, "messages": messages, "max_tokens": 128, "stream": False})

    def test_list_models_first_page_only(self):
        result, req = self.request(lambda: p.list_models("anthropic", api_key_env=KEY),
                                   {"data": [{"id": "z"}, {"id": "a"}, {"id": "z"}], "has_more": True})
        self.assertEqual(result, ("a", "z"))
        self.assertEqual(req.full_url, BASE + "/models")
        self.assertEqual(req.get_method(), "GET")
        self.assertIsNone(req.data)
        self.assertEqual(req.get_header("Anthropic-version"), "2026-10-21")

    def test_model_list_invalid_or_error(self):
        for result in ({}, {"data": [], "error": {"message": "private"}},
                       {"data": [{"id": ""}]}, {"data": [None]}):
            with self.subTest(result=result), self.assertRaises(g.AIError):
                self.request(lambda: p.list_models("anthropic", api_key_env=KEY), result)

    def test_text_sanitized_and_thinking_ignored(self):
        response = answer([{"type": "thinking", "thinking": "private"},
                           {"type": "redacted_thinking", "data": "opaque"},
                           {"type": "text", "text": "a\x1b[31m"},
                           {"type": "text", "text": "b"}])
        self.assertEqual(ai_anthropic.parse_response(response), g.ChatResult("a[31mb"))

    def test_token_limit(self):
        self.assertEqual(ai_anthropic.parse_response(answer(reason="max_tokens")), g.ChatResult("hi", True))
        self.assertEqual(ai_anthropic.parse_response(answer([], "max_tokens")), g.ChatResult("", True))

    def test_no_tools_or_incomplete_unrecognized_response(self):
        for result in ({}, {"type": "error", "error": {"message": "private"}}, answer([], "end_turn"),
                       answer(reason="tool_use"), answer(reason="pause_turn"), answer(reason="refusal"),
                       answer([{"type": "tool_use", "name": "run"}]),
                       answer([{"type": "server_tool_use", "name": "web_search"}]),
                       answer([{"type": "text", "text": 1}]),
                       {**answer(), "role": "user"}):
            with self.subTest(result=result), self.assertRaises(g.AIError) as error:
                ai_anthropic.parse_response(result)
            self.assertNotIn("private", str(error.exception))

    def test_fixed_endpoint_and_explicit_key(self):
        with patch.object(g, "build_opener") as build:
            for url, key in (("https://other.example/v1", KEY), (BASE, None),
                             (BASE, "bad-key"), (BASE + "?secret=x", KEY)):
                with self.subTest(url=url, key=key):
                    with self.assertRaises(g.AIError):
                        p.chat_response("anthropic", MODEL, "hello", base_url=url, api_key_env=key)
                    with self.assertRaises(g.AIError):
                        p.list_models("anthropic", base_url=url, api_key_env=key)
            build.assert_not_called()

    def test_transport_refuses_wrong_endpoint_path_or_auth_conflict(self):
        with patch.dict("os.environ", {KEY: "fake-key"}), patch.object(g, "build_opener") as build:
            for url, path in (("https://other.example/v1", "models"), (BASE, "chat/completions")):
                with self.assertRaises(g.AIError):
                    g._request_json(url, path, api_key_env=KEY, anthropic=True)
            with self.assertRaises(g.AIError):
                g._request_json(BASE, "models", api_key_env=KEY, anthropic=True, gemini=True)
            build.assert_not_called()

    def test_no_key_cli_error_does_not_connect(self):
        with patch.dict("os.environ", {}, clear=True), patch.object(g, "build_opener") as build:
            output = io.StringIO()
            with redirect_stderr(output):
                self.assertEqual(cli.main(["ai-models", "--provider", "anthropic", "--api-key-env", KEY]), 1)
            self.assertIn("missing or invalid", output.getvalue())
            build.assert_not_called()

    def test_profile_saved_without_key_and_cli_dispatch(self):
        with tempfile.TemporaryDirectory() as root:
            store = ai_profiles.ProfileStore(root)
            with patch.object(ai_profiles, "ProfileStore", return_value=store), redirect_stdout(io.StringIO()):
                with patch.dict("os.environ", {}, clear=True), patch.object(g, "build_opener") as build:
                    self.assertEqual(cli.main(["ai-profile", "add", "claude", "--provider", "anthropic",
                                               "--model", MODEL, "--api-key-env", KEY]), 0)
                    build.assert_not_called()
                profile = store.get("claude")
                self.assertEqual((profile.provider, profile.base_url, profile.api_key_env), ("anthropic", BASE, KEY))
                value, req = self.request(lambda: cli.main(["ai", "--profile", "claude", "hello"]), answer())
                self.assertEqual(value, 0)
                self.assertEqual(req.full_url, BASE + "/messages")

    def test_context_reset_on_profile_switch(self):
        with tempfile.TemporaryDirectory() as root:
            store = ai_profiles.ProfileStore(root)
            store.add("claude", ai_profiles.AIProfile(MODEL, provider="anthropic", api_key_env=KEY))
            store.add("local", ai_profiles.AIProfile("qwen"))
            c = ai_conversation.Conversation("qwen")
            with patch.object(g, "conversation_response", return_value=g.ChatResult("old")):
                c.ask("private")
            c.switch_profile("claude", store)
            self.assertEqual(c.turn_count, 0)
            result, req = self.request(lambda: c.ask("new"), answer())
            self.assertTrue(result.retained)
            self.assertEqual(json.loads(req.data)["messages"], [{"role": "user", "content": "new"}])
            c.switch_profile("local", store)
            self.assertIsNone(c.api_key_env)
            self.assertEqual(c.turn_count, 0)

    def test_streaming_not_supported_and_failed_switch_preserves_target(self):
        with patch.object(g, "build_opener") as build:
            with self.assertRaises(g.AIError):
                p.stream_response("anthropic", MODEL, MESSAGES, on_text=lambda _: None, api_key_env=KEY)
            with tempfile.TemporaryDirectory() as root:
                store = ai_profiles.ProfileStore(root)
                store.add("claude", ai_profiles.AIProfile(MODEL, provider="anthropic", api_key_env=KEY))
                c = ai_conversation.Conversation("qwen", stream=True)
                with self.assertRaisesRegex(g.AIError, "without --stream"):
                    c.switch_profile("claude", store)
                self.assertEqual(c.model, "qwen")
            build.assert_not_called()

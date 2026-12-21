"""Offline tests of Gemini native REST transport and profile dispatch."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_gateway as g, ai_gemini, ai_providers as p, ai_profiles, ai_conversation

KEY = "GEMINI_API_KEY"
BASE = g.GEMINI_BASE_URL
MODEL = "gemini-example"
MESSAGES = [{"role": "user", "content": "hello"}]


def answer(parts=None, reason="STOP"):
    return {"candidates": [{"content": {"role": "model", "parts": parts if parts is not None else [{"text": "hi"}]},
                            "finishReason": reason}]}


class GeminiTests(unittest.TestCase):
    def request(self, action, result):
        with patch.dict("os.environ", {KEY: "fake-gemini-key"}, clear=True), patch.object(g, "build_opener") as build:
            opener = build.return_value.open
            opener.return_value = io.BytesIO(json.dumps(result).encode())
            value = action()
            opener.assert_called_once()
            return value, opener.call_args.args[0]

    def test_rest_request_and_key_header(self):
        messages = MESSAGES + [{"role": "assistant", "content": "old"}, {"role": "user", "content": "new"}]
        value, req = self.request(lambda: p.conversation_response("gemini", MODEL, messages,
                                                                  api_key_env=KEY, max_tokens=128), answer())
        self.assertEqual(value, g.ChatResult("hi"))
        self.assertEqual(req.full_url, BASE + "/models/" + MODEL + ":generateContent")
        self.assertEqual(req.get_header("X-goog-api-key"), "fake-gemini-key")
        self.assertIsNone(req.get_header("Authorization"))
        self.assertEqual(req.get_header("User-agent"), g.USER_AGENT)
        self.assertEqual(json.loads(req.data), {"contents": [
            {"role": "user", "parts": [{"text": "hello"}]},
            {"role": "model", "parts": [{"text": "old"}]},
            {"role": "user", "parts": [{"text": "new"}]},
        ], "generationConfig": {"maxOutputTokens": 128, "candidateCount": 1}})

    def test_model_listing_filters_generation_and_returns_first_page(self):
        values, req = self.request(lambda: p.list_models("gemini", api_key_env=KEY), {
            "models": [
                {"name": "models/z", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/a", "supportedGenerationMethods": ["generateContent", "countTokens"]},
                {"name": "models/embedding", "supportedGenerationMethods": ["embedContent"]},
            ], "nextPageToken": "not-followed"})
        self.assertEqual(values, ("a", "z"))
        self.assertEqual(req.full_url, BASE + "/models")
        self.assertIsNone(req.data)
        self.assertEqual(req.get_header("X-goog-api-key"), "fake-gemini-key")

    def test_model_list_errors(self):
        for result in ({}, {"error": {"message": "private"}, "models": []},
                       {"models": [{"name": "models/../x", "supportedGenerationMethods": ["generateContent"]}]},
                       {"models": [{"name": "models/a", "supportedGenerationMethods": "generateContent"}]}):
            with self.subTest(result=result), self.assertRaises(g.AIError):
                self.request(lambda: p.list_models("gemini", api_key_env=KEY), result)

    def test_text_and_thought_metadata(self):
        result = answer([{"text": "private thought", "thought": True},
                         {"text": "a\x1b[31m", "thoughtSignature": "opaque"},
                         {"text": "b"}])
        self.assertEqual(ai_gemini.parse_response(result), g.ChatResult("a[31mb"))

    def test_truncated_text_and_empty_truncation(self):
        self.assertEqual(ai_gemini.parse_response(answer([{"text": "partial"}], "MAX_TOKENS")),
                         g.ChatResult("partial", True))
        self.assertEqual(ai_gemini.parse_response({"candidates":[{"finishReason":"MAX_TOKENS"}]}),
                         g.ChatResult("", True))

    def test_bad_responses_never_expose_error_payload(self):
        for result in ({}, {"error": {"message": "private"}}, {"promptFeedback": {"blockReason": "SAFETY"}},
                       answer(reason="SAFETY"), answer(reason=None), answer([]),
                       answer([{"functionCall": {"name": "run"}}]), answer([{"inlineData": {}}]),
                       answer([{"text": "hi", "thought": "yes"}]), answer([{"text": "hi", "functionCall": {}}])):
            with self.subTest(result=result), self.assertRaises(g.AIError) as error:
                ai_gemini.parse_response(result)
            self.assertNotIn("private", str(error.exception))

    def test_fixed_endpoint_and_explicit_key(self):
        with patch.object(g, "build_opener") as build:
            for url, key in (("https://other.example/v1beta", KEY), (BASE, None),
                             (BASE, "bad-key"), (BASE + "?secret=x", KEY)):
                for action in (lambda: p.chat_response("gemini", MODEL, "hello", base_url=url, api_key_env=key),
                               lambda: p.list_models("gemini", base_url=url, api_key_env=key)):
                    with self.subTest(url=url, key=key), self.assertRaises(g.AIError):
                        action()
            build.assert_not_called()

    def test_invalid_model_path_stopped_before_network_or_save(self):
        with patch.object(g, "build_opener") as build:
            for model in ("../secret", "models/gemini", "gemini?key=x", "model%2fsecret", "a:other"):
                with self.subTest(model=model):
                    with self.assertRaises(g.AIError):
                        p.chat_response("gemini", model, "hello", api_key_env=KEY)
                    with self.assertRaises(g.AIError):
                        ai_profiles.AIProfile(model, api_key_env=KEY, provider="gemini")
            build.assert_not_called()

    def test_transport_cannot_send_google_key_to_custom_resource(self):
        with patch.dict("os.environ", {KEY: "fake-key"}), patch.object(g, "build_opener") as build:
            for url, path in (("https://other.example/v1beta", "models"),
                              (BASE, "models/../other:generateContent"), (BASE, "chat/completions")):
                with self.assertRaises(g.AIError):
                    g._request_json(url, path, api_key_env=KEY, gemini=True)
            build.assert_not_called()

    def test_missing_key_and_stream_rejected_offline(self):
        with patch.dict("os.environ", {}, clear=True), patch.object(g, "build_opener") as build:
            with self.assertRaisesRegex(g.AIError, "missing or invalid"):
                p.chat_response("gemini", MODEL, "hello", api_key_env=KEY)
            with self.assertRaises(g.AIError):
                p.stream_response("gemini", MODEL, MESSAGES, on_text=lambda _: None, api_key_env=KEY)
            with self.assertRaisesRegex(g.AIError, "without --stream"):
                ai_conversation.Conversation(MODEL, provider="gemini", api_key_env=KEY, stream=True)
            build.assert_not_called()

    def test_profile_roundtrip_and_cli(self):
        with tempfile.TemporaryDirectory() as root:
            store = ai_profiles.ProfileStore(root)
            with patch.object(ai_profiles, "ProfileStore", return_value=store), redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(["ai-profile", "add", "google", "--provider", "gemini",
                                           "--model", MODEL, "--api-key-env", KEY]), 0)
                profile = store.get("google")
                self.assertEqual((profile.provider, profile.base_url, profile.api_key_env), ("gemini", BASE, KEY))
                value, req = self.request(lambda: cli.main(["ai", "--profile", "google", "hello"]), answer())
                self.assertEqual(value, 0)
                self.assertEqual(req.full_url, BASE + "/models/" + MODEL + ":generateContent")

    def test_switch_to_gemini_clears_context_and_switch_back_drops_key(self):
        with tempfile.TemporaryDirectory() as root:
            store = ai_profiles.ProfileStore(root)
            store.add("google", ai_profiles.AIProfile(MODEL, api_key_env=KEY, provider="gemini"))
            store.add("local", ai_profiles.AIProfile("qwen"))
            c = ai_conversation.Conversation("qwen")
            with patch.object(g, "conversation_response", return_value=g.ChatResult("old")):
                c.ask("private")
            c.switch_profile("google", store)
            self.assertEqual(c.turn_count, 0)
            result, req = self.request(lambda: c.ask("new"), answer())
            self.assertTrue(result.retained)
            self.assertEqual(json.loads(req.data)["contents"], [{"role": "user", "parts": [{"text": "new"}]}])
            c.switch_profile("local", store)
            self.assertEqual(c.turn_count, 0)
            self.assertIsNone(c.api_key_env)
            self.assertEqual(c.base_url, g.DEFAULT_BASE_URL)

    def test_failed_stream_switch_preserves_target(self):
        with tempfile.TemporaryDirectory() as root:
            store = ai_profiles.ProfileStore(root)
            store.add("google", ai_profiles.AIProfile(MODEL, api_key_env=KEY, provider="gemini"))
            c = ai_conversation.Conversation("qwen", stream=True)
            with self.assertRaisesRegex(g.AIError, "without --stream"):
                c.switch_profile("google", store)
            self.assertEqual(c.provider, "compatible")
            self.assertEqual(c.model, "qwen")

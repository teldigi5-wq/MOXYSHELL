import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout, redirect_stderr

from moxyshell import cli
from moxyshell.services import ai_gateway as g, ai_providers as providers, ai_profiles, ai_conversation


BASE = providers.OPENAI_BASE_URL
OPTS = dict(base_url=BASE, api_key_env="OPENAI_API_KEY", timeout=30, max_tokens=4096)


def response(text="Hello", status="completed"):
    return {"status": status, "error": None, "output": [
        {"type": "reasoning", "summary": [{"text": "hidden reasoning"}]},
        {"type": "message", "role": "assistant", "status": status,
         "content": [{"type": "output_text", "text": text}]},
    ]}


class ProviderTests(unittest.TestCase):
    def test_openai_request_uses_responses_and_not_chat_completions(self):
        with patch.object(g, "_request_json", return_value=response("Hi\x1b[31m")) as request:
            reply = providers.chat_response("openai", "model", "hello", **OPTS)
        self.assertEqual(reply, g.ChatResult("Hi[31m"))
        request.assert_called_once_with(BASE, "responses", api_key_env="OPENAI_API_KEY",
                                        timeout=30, body={
            "model": "model", "input": [{"role": "user", "content": "hello"}],
            "max_output_tokens": 4096, "store": False, "stream": False, "tools": [],
        })

    def test_multiple_messages_and_refusal(self):
        result = response("one")
        result["output"].append({"type": "message", "role": "assistant", "content": [
            {"type": "refusal", "refusal": "two"}
        ]})
        self.assertEqual(providers.parse_openai_response(result), g.ChatResult("one\ntwo"))

    def test_truncation_and_empty_truncation(self):
        for text in ("partial", ""):
            result = response(text, "incomplete")
            result["incomplete_details"] = {"reason": "max_output_tokens"}
            self.assertEqual(providers.parse_openai_response(result), g.ChatResult(text, True))

    def test_reject_failed_or_nontext_results(self):
        results = [
            {}, {"status": "failed", "output": []}, response(""),
            {"status": "incomplete", "incomplete_details": {"reason": "content_filter"}, "output": []},
            {"status": "completed", "output": [{"type": "function_call"}]},
            {"status": "completed", "output": [{"type": "message", "role": "assistant",
                                                "content": [{"type": "output_image"}]}]},
        ]
        for result in results:
            with self.subTest(result=result), self.assertRaises(g.AIError):
                providers.parse_openai_response(result)

    def test_openai_endpoint_is_fixed_and_key_reference_required(self):
        with patch.object(g, "_request_json") as request:
            for base, key in (("https://other.example/v1", "KEY"), (BASE, None), (BASE, "bad-key-value")):
                with self.subTest(base=base, key=key), self.assertRaises(g.AIError):
                    providers.chat_response("openai", "m", "hello", base_url=base, api_key_env=key)
        request.assert_not_called()

    def test_missing_key_does_not_connect(self):
        with patch.dict("os.environ", {}, clear=True), patch.object(g, "build_opener") as opener:
            with self.assertRaisesRegex(g.AIError, "missing or invalid"):
                providers.chat_response("openai", "m", "hello", **OPTS)
        opener.assert_not_called()

    def test_model_listing_uses_same_endpoint(self):
        with patch.object(g, "list_models", return_value=("m",)) as request:
            self.assertEqual(providers.list_models("openai", base_url=BASE,
                                                 api_key_env="OPENAI_API_KEY", timeout=30), ("m",))
        request.assert_called_once_with(base_url=BASE, api_key_env="OPENAI_API_KEY", timeout=30)

    def test_streaming_rejected_without_network(self):
        with patch.object(g, "_request_json") as request:
            with self.assertRaises(g.AIError):
                providers.stream_response("openai", "m", [{"role": "user", "content": "hi"}],
                                          on_text=lambda x: None, **OPTS)
        request.assert_not_called()

    def test_explicit_provider_default_base(self):
        self.assertEqual(providers.resolve_endpoint("openai", None, "KEY"), BASE)
        self.assertEqual(providers.resolve_endpoint("compatible", None, None), g.DEFAULT_BASE_URL)

    def test_cli_openai_prompt_and_profile_exclusive(self):
        with patch.object(g, "_request_json", return_value=response()) as request, redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["ai", "--provider", "openai", "--model", "m",
                                      "--api-key-env", "OPENAI_API_KEY", "hello"]), 0)
        self.assertEqual(request.call_args.args, (BASE, "responses"))
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["ai", "--profile", "local", "--provider", "openai", "hello"])


class ProfilesAndConversations(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = ai_profiles.ProfileStore(self.tmp.name)

    def test_v1_and_v2_profiles_round_trip(self):
        self.store.add("local", ai_profiles.AIProfile("qwen"))
        self.store.add("cloud", ai_profiles.AIProfile("m", api_key_env="KEY", provider="openai"))
        for name, version in (("local", 1), ("cloud", 2)):
            data = json.loads((Path(self.tmp.name) / f"profile-{name}.json").read_text())
            self.assertEqual(data["version"], version)
        self.assertEqual(self.store.get("local").provider, "compatible")
        self.assertEqual(self.store.get("cloud").provider, "openai")
        self.assertEqual(self.store.get("cloud").base_url, BASE)

    def test_switch_provider_no_context_leak(self):
        self.store.add("cloud", ai_profiles.AIProfile("m", api_key_env="KEY", provider="openai"))
        c = ai_conversation.Conversation("local")
        with patch.object(g, "conversation_response", return_value=g.ChatResult("old")):
            c.ask("private")
        c.switch_profile("cloud", self.store)
        self.assertEqual(c.turn_count, 0)
        with patch.object(g, "_request_json", return_value=response()) as request:
            c.ask("new")
        self.assertEqual(request.call_args.kwargs["body"]["input"], [{"role": "user", "content": "new"}])
        self.assertEqual(c.provider, "openai")
        self.assertEqual(c.turn_count, 1)

    def test_streaming_switch_refused_preserving_old_target(self):
        self.store.add("cloud", ai_profiles.AIProfile("m", api_key_env="KEY", provider="openai"))
        c = ai_conversation.Conversation("local", stream=True)
        with self.assertRaisesRegex(g.AIError, "without --stream"):
            c.switch_profile("cloud", self.store)
        self.assertEqual(c.provider, "compatible")
        self.assertEqual(c.model, "local")

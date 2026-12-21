import io
import os
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout, redirect_stderr

from moxyshell.services import ai_conversation as conv, ai_gateway as gateway, ai_profiles


class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = ai_profiles.ProfileStore(self.temp.name)
        self.store.add("remote", ai_profiles.AIProfile(
            "cloud-model", "https://example.com/v1", "MOXY_REMOTE_KEY"))
        self.store.add("local", ai_profiles.AIProfile("local-model"))

    def test_profile_switch_clears_history_and_uses_new_credentials(self):
        c = conv.Conversation("old-model", api_key_env="OLD_KEY", stream=True,
                              timeout=120, max_tokens=4096, history_turns=2)
        callback = lambda text: None
        with patch.object(gateway, "stream_response", return_value=gateway.ChatResult("answer")) as stream:
            c.ask("private old context", on_text=callback)
            c.switch_profile("remote", self.store)
            self.assertEqual(c.turn_count, 0)
            c.ask("new question", on_text=callback)
        stream.assert_called_with("cloud-model", [{"role": "user", "content": "new question"}],
                                  on_text=callback, base_url="https://example.com/v1",
                                  api_key_env="MOXY_REMOTE_KEY", timeout=120, max_tokens=4096)
        self.assertEqual(c.profile_name, "remote")
        self.assertEqual(c.history_turns, 2)

    def test_switch_back_to_local_does_not_reuse_remote_key(self):
        c = conv.Conversation("local")
        c.switch_profile("remote", self.store)
        c.switch_profile("local", self.store)
        with patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("answer")) as chat:
            c.ask("hi")
        self.assertIsNone(chat.call_args.kwargs["api_key_env"])
        self.assertEqual(chat.call_args.kwargs["base_url"], gateway.DEFAULT_BASE_URL)

    def test_switch_failure_preserves_state(self):
        c = conv.Conversation("original")
        with patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("answer")):
            c.ask("original context")
        with self.assertRaises(gateway.AIError):
            c.switch_profile("missing", self.store)
        with self.assertRaises(gateway.AIError):
            c.switch_model("in\x1bvalid")
        self.assertEqual(c.model, "original")
        self.assertEqual(c.turn_count, 1)

    def test_model_switch_same_endpoint_no_network(self):
        c = conv.Conversation("old")
        c.switch_profile("remote", self.store)
        with patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("answer")):
            c.ask("old context")
        with patch.object(gateway, "_request_json") as network:
            c.switch_model("other-model")
        self.assertEqual(c.turn_count, 0)
        self.assertIsNone(c.profile_name)
        self.assertEqual(c.base_url, "https://example.com/v1")
        self.assertEqual(c.api_key_env, "MOXY_REMOTE_KEY")
        network.assert_not_called()

    def test_same_profile_also_resets_context(self):
        c = conv.Conversation("old")
        c.switch_profile("local", self.store)
        with patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("answer")):
            c.ask("old context")
        c.switch_profile("local", self.store)
        self.assertEqual(c.turn_count, 0)

    def test_discovery_only_current_endpoint_no_prompt(self):
        c = conv.Conversation("old", timeout=60)
        c.switch_profile("remote", self.store)
        with patch.object(gateway, "list_models", return_value=("a", "b")) as list_models:
            self.assertEqual(c.models(), ("a", "b"))
        list_models.assert_called_once_with(base_url="https://example.com/v1",
                                           api_key_env="MOXY_REMOTE_KEY", timeout=60)

    def test_info_and_status_offline_hide_secret_and_contents(self):
        c = conv.Conversation("old")
        c.switch_profile("remote", self.store)
        with patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("abc")):
            c.ask("private")
        with patch.dict(os.environ, {"MOXY_REMOTE_KEY": "super-secret"}), \
                patch.object(gateway, "_request_json") as network:
            info = c.info()
            status = c.status()
        self.assertIn("Profile: remote", info)
        self.assertIn("Model: cloud-model", info)
        self.assertIn("Retained turns: 1/8", status)
        self.assertIn("Retained text: 10/", status)
        self.assertNotIn("super-secret", info + status)
        self.assertNotIn("private", info + status)
        network.assert_not_called()

    def test_repl_controls_not_transmitted_and_escaped_slash(self):
        c = conv.Conversation("old")
        with patch("builtins.input", side_effect=[
            "/profiles", "/models", "/info", "/status", "/switch remote",
            "/model another", "/typo", "/help extra", "//path", "/exit",
        ]), patch.object(ai_profiles, "ProfileStore", return_value=self.store), \
                patch.object(gateway, "list_models", return_value=("listed",)) as models, \
                patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("ok")) as chat, \
                redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(conv.run(c), 0)
        models.assert_called_once()
        chat.assert_called_once()
        self.assertEqual(chat.call_args.args, ("another", [{"role": "user", "content": "/path"}]))
        self.assertEqual(chat.call_args.kwargs["base_url"], "https://example.com/v1")
        self.assertIn("Previous context cleared", output.getvalue())
        self.assertIn("listed", output.getvalue())
        self.assertIn("Unknown chat control", errors.getvalue())
        self.assertIn("Usage: /help", errors.getvalue())

    def test_repl_missing_switch_recovers(self):
        c = conv.Conversation("old")
        with patch("builtins.input", side_effect=["/switch", "/switch missing", "hello", "/exit"]), \
                patch.object(ai_profiles, "ProfileStore", return_value=self.store), \
                patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("ok")) as chat, \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(conv.run(c), 0)
        self.assertEqual(chat.call_args.args[0], "old")
        self.assertIn("Usage: /switch NAME", errors.getvalue())

    def test_interrupted_discovery_keeps_chat_open(self):
        c = conv.Conversation("old")
        with patch("builtins.input", side_effect=["/models", "hi", "/exit"]), \
                patch.object(gateway, "list_models", side_effect=KeyboardInterrupt), \
                patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("ok")) as chat, \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(conv.run(c), 0)
        chat.assert_called_once()
        self.assertIn("Chat control cancelled", errors.getvalue())

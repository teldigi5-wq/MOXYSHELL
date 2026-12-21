import io
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_conversation as conv, ai_gateway as gateway, ai_profiles


class ConversationTests(unittest.TestCase):
    def test_two_turns_send_only_explicit_context(self):
        conversation = conv.Conversation("local")
        with patch.object(gateway, "conversation_response", side_effect=[
            gateway.ChatResult("first answer"), gateway.ChatResult("second answer")
        ]) as call:
            conversation.ask("first question")
            conversation.ask("follow-up")
        self.assertEqual(call.call_args.args, ("local", [
            {"role": "user", "content": "first question"},
            {"role": "assistant", "content": "first answer"},
            {"role": "user", "content": "follow-up"},
        ]))
        self.assertEqual(conversation.turn_count, 2)

    def test_reset_erases_context(self):
        conversation = conv.Conversation("local")
        with patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("answer")) as call:
            conversation.ask("earlier")
            conversation.reset()
            conversation.ask("new")
        self.assertEqual(call.call_args.args[1], [{"role": "user", "content": "new"}])

    def test_turn_limit(self):
        conversation = conv.Conversation("local", history_turns=1)
        with patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("answer")) as call:
            for prompt in ("one", "two", "three"):
                conversation.ask(prompt)
        self.assertEqual(conversation.turn_count, 1)
        self.assertEqual(call.call_args.args[1][0]["content"], "two")
        self.assertEqual(len(call.call_args.args[1]), 3)

    def test_context_limit_evicts_whole_pairs(self):
        conversation = conv.Conversation("local")
        with patch.object(gateway, "MAX_CONTEXT_CHARS", 15), patch.object(
                gateway, "conversation_response", return_value=gateway.ChatResult("answer")) as call:
            conversation.ask("first")
            result = conversation.ask("second")
        self.assertEqual(result.omitted_turns, 1)
        self.assertEqual(call.call_args.args[1], [{"role": "user", "content": "second"}])

    def test_retained_history_is_bounded_after_response(self):
        conversation = conv.Conversation("local")
        with patch.object(gateway, "MAX_CONTEXT_CHARS", 15), patch.object(
                gateway, "conversation_response", return_value=gateway.ChatResult("answer")):
            conversation.ask("one")
            conversation.ask("two")
        self.assertEqual(conversation.turn_count, 1)

    def test_overlarge_response_not_retained(self):
        conversation = conv.Conversation("local")
        with patch.object(gateway, "MAX_CONTEXT_CHARS", 10), patch.object(
                gateway, "conversation_response", return_value=gateway.ChatResult("x" * 10)):
            reply = conversation.ask("prompt")
        self.assertFalse(reply.retained)
        self.assertEqual(conversation.turn_count, 0)

    def test_zero_history(self):
        conversation = conv.Conversation("local", history_turns=0)
        with patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("answer")) as call:
            conversation.ask("one")
            conversation.ask("two")
        self.assertEqual(conversation.turn_count, 0)
        self.assertEqual(call.call_args.args[1], [{"role": "user", "content": "two"}])

    def test_error_and_truncated_turn_do_not_change_history(self):
        conversation = conv.Conversation("local")
        with patch.object(gateway, "conversation_response", side_effect=[
            gateway.ChatResult("answer"), gateway.AIError("failed"), gateway.ChatResult("partial", True),
            gateway.ChatResult(""), gateway.ChatResult("final"),
        ]) as call:
            conversation.ask("one")
            with self.assertRaises(gateway.AIError):
                conversation.ask("failed")
            self.assertFalse(conversation.ask("truncated").retained)
            self.assertFalse(conversation.ask("empty").retained)
            self.assertEqual(conversation.turn_count, 1)
            conversation.ask("last")
        self.assertEqual([m["content"] for m in call.call_args.args[1]], ["one", "answer", "last"])

    def test_invalid_settings_and_prompts(self):
        for turns in (-1, 17, True):
            with self.assertRaises(gateway.AIError):
                conv.Conversation("local", history_turns=turns)
        with self.assertRaises(gateway.AIError):
            conv.Conversation("local", max_tokens=0)
        with self.assertRaises(gateway.AIError):
            conv.Conversation("local", base_url="http://remote.example/v1")
        conversation = conv.Conversation("local")
        with patch.object(gateway, "conversation_response") as call:
            for prompt in ("", " ", "x" * (gateway.MAX_PROMPT_CHARS + 1)):
                with self.assertRaises(gateway.AIError):
                    conversation.ask(prompt)
        call.assert_not_called()

    def test_gateway_rejects_invalid_conversation_before_network(self):
        with patch.object(gateway, "_request_json") as network:
            for messages in ([], [{"role": "system", "content": "x"}],
                             [{"role": "user", "content": "x", "extra": 1}],
                             [{"role": "user", "content": "x"}] * 2,
                             [{"role": "user", "content": "x" * (gateway.MAX_CONTEXT_CHARS + 1)}]):
                with self.subTest(messages=str(messages)[:80]), self.assertRaises(gateway.AIError):
                    gateway.conversation_response("local", messages)
        network.assert_not_called()


class InteractiveTests(unittest.TestCase):
    def test_repl_commands_never_sent_and_context_reset(self):
        conversation = conv.Conversation("local")
        with patch("builtins.input", side_effect=["/help", "one", "/reset", "two", "/exit"]), \
                patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("answer")) as call, \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(conv.run(conversation), 0)
        self.assertEqual(call.call_count, 2)
        self.assertEqual(call.call_args.args[1], [{"role": "user", "content": "two"}])
        self.assertEqual(conversation.turn_count, 0)
        self.assertIn("Conversation context cleared.", output.getvalue())

    def test_repl_recovers_after_error_and_eof(self):
        conversation = conv.Conversation("local")
        with patch("builtins.input", side_effect=["one", "two", EOFError]), \
                patch.object(gateway, "conversation_response", side_effect=[
                    gateway.AIError("offline"), gateway.ChatResult("echo not-executed", True)
                ]), redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(conv.run(conversation), 0)
        self.assertIn("echo not-executed", output.getvalue())
        self.assertIn("offline", errors.getvalue())
        self.assertIn("incomplete turn", errors.getvalue())
        self.assertEqual(conversation.turn_count, 0)

    def test_interrupt_ends_and_clears(self):
        conversation = conv.Conversation("local")
        with patch("builtins.input", side_effect=["one", KeyboardInterrupt]), \
                patch.object(gateway, "conversation_response", return_value=gateway.ChatResult("answer")), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(conv.run(conversation), 130)
        self.assertEqual(conversation.turn_count, 0)

    def test_non_interactive_refused(self):
        with patch.object(cli.native, "interactive_terminal", return_value=False), \
                patch.object(gateway, "_request_json") as network, redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["ai-chat", "--model", "local"]), 2)
        network.assert_not_called()

    def test_cli_with_profile(self):
        profile = ai_profiles.AIProfile("qwen", api_key_env="MOXY_KEY")
        with patch.object(cli.native, "interactive_terminal", return_value=True), \
                patch.object(ai_profiles.ProfileStore, "get", return_value=profile), \
                patch.object(conv, "run", return_value=0) as run:
            self.assertEqual(cli.main(["ai-chat", "--profile", "coder", "--history-turns", "2"]), 0)
        conversation = run.call_args.args[0]
        self.assertEqual(conversation.model, "qwen")
        self.assertEqual(conversation.history_turns, 2)
        self.assertEqual(conversation.api_key_env, "MOXY_KEY")

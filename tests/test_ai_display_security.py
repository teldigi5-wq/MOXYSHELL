"""Regression tests for the presentation boundary, not model content filtering."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_conversation, ai_gateway, ai_profiles, ai_providers


class AIDisplaySecurityTests(unittest.TestCase):
    def test_each_bidi_control_is_visible(self):
        for code in (0x061C, 0x200E, 0x200F, *range(0x202A, 0x202F),
                     *range(0x2066, 0x206A)):
            with self.subTest(code=code):
                self.assertEqual(ai_gateway.display_text("a" + chr(code) + "b"),
                                 f"a\\u{code:04x}b")

    def test_ordinary_multilingual_text_preserved(self):
        message = "සිංහල العربية עברית 中文 café 👩‍💻\n\t"
        self.assertEqual(ai_gateway.display_text(message), message)

    def test_existing_control_filter_still_applies(self):
        self.assertEqual(ai_gateway.display_text("a\x1b[31m\x9b\r\ud800\nb"),
                         "a[31m\nb")

    def test_buffered_cli_response(self):
        with patch.object(ai_providers, "chat_response",
                          return_value=ai_gateway.ChatResult("file\u202etxt")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(["ai", "--model", "local", "test"]), 0)
        self.assertEqual(output.getvalue(), "file\\u202etxt\n")

    def test_streamed_cli_response(self):
        def stream(*args, on_text, **kwargs):
            on_text("file")
            on_text("\u202e")
            on_text("txt")
            return ai_gateway.ChatResult("file\u202etxt")
        with patch.object(ai_providers, "stream_response", side_effect=stream), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(["ai", "--model", "local", "--stream", "test"]), 0)
        self.assertEqual(output.getvalue(), "file\\u202etxt\n")

    def test_chat_retains_original_data_but_displays_escape(self):
        response = ai_gateway.ChatResult("file\u202etxt")
        conversation = ai_conversation.Conversation("local")
        with patch.object(ai_providers, "conversation_response",
                          return_value=response) as provider, \
                patch("builtins.input", side_effect=["one", "two", "/exit"]), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ai_conversation.run(conversation), 0)
        self.assertNotIn("\u202e", output.getvalue())
        self.assertIn("AI > file\\u202etxt", output.getvalue())
        self.assertEqual(provider.call_args.args[2][1]["content"], response.text)

    def test_streaming_chat_escapes_each_chunk(self):
        def stream(*args, on_text, **kwargs):
            on_text("\u2066")
            on_text("answer\u2069")
            return ai_gateway.ChatResult("\u2066answer\u2069")
        conversation = ai_conversation.Conversation("local", stream=True)
        with patch.object(ai_providers, "stream_response", side_effect=stream), \
                patch("builtins.input", side_effect=["one", "/exit"]), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ai_conversation.run(conversation), 0)
        self.assertIn("AI > \\u2066answer\\u2069", output.getvalue())
        self.assertNotIn("\u2066", output.getvalue())

    def test_endpoint_display_escapes_bidi(self):
        url = "https://example.com/\u202e/v1"
        conversation = ai_conversation.Conversation("local", base_url=url)
        self.assertIn("https://example.com/\\u202e/v1", conversation.info())
        self.assertEqual(conversation.base_url, url)
        # Saved profiles already reject nonprintable URL characters.
        with self.assertRaises(ai_gateway.AIError):
            ai_profiles.AIProfile("local", url)

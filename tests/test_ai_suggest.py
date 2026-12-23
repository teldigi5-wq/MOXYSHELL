"""Offline command preview tests; no suggested command is ever executed."""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_gateway as g, ai_suggest as s, ai_providers as p, ai_profiles, native


def reply(command="Get-ChildItem", explanation="Lists entries.", risk="read-only"):
    return g.ChatResult(json.dumps({"command": command, "explanation": explanation, "risk": risk}))


class SuggestionTests(unittest.TestCase):
    def test_valid_preview_and_fenced_json(self):
        expected = s.Suggestion("Get-ChildItem", "Lists entries.", "read-only")
        self.assertEqual(s.parse_suggestion(reply()), expected)
        self.assertEqual(s.parse_suggestion(g.ChatResult("```json\n" + reply().text + "\n```")), expected)
        output = s.render(expected, "windows-powershell")
        self.assertIn("Windows PowerShell 5.1", output)
        self.assertIn("Not executed", output)
        self.assertIn("not independently verified", output)

    def test_refusal_without_command(self):
        result = s.parse_suggestion(reply(None, "Clarify the target.", "unknown"))
        self.assertIsNone(result.command)
        self.assertIn("No command proposed", s.render(result, "linux-bash"))

    def test_malformed_and_duplicate_json_rejected(self):
        for value in ("", "not json", "prefix " + reply().text, "[1]",
                      '{"command":"a","command":"b","explanation":"x","risk":"unknown"}',
                      '{"command":"a","explanation":"x","risk":"unknown","execute":true}'):
            with self.subTest(value=value), self.assertRaises(g.AIError):
                s.parse_suggestion(g.ChatResult(value))

    def test_invalid_fields_controls_and_limits(self):
        for value in (reply("a\nb"), reply("a\x1b[31m"), reply("a\u202e"),
                      reply("a" * 2049), reply(""), reply("a ", risk="unknown"),
                      reply(123), reply(explanation="x\nmore"), reply(explanation="x" * 2049),
                      reply(risk=[]), reply(risk="safe"), reply(None, risk="read-only"),
                      g.ChatResult("x" * 8193)):
            with self.subTest(value=value), self.assertRaises(g.AIError):
                s.parse_suggestion(value)

    def test_truncated_json_never_displayed(self):
        with self.assertRaises(g.AIError):
            s.parse_suggestion(g.ChatResult(reply().text, True))

    def test_target_mapping(self):
        for platform, label, target in (("win32", "Windows PowerShell", "windows-powershell"),
                                        ("win32", "Command Prompt", "windows-cmd"),
                                        ("win32", "PowerShell 7", "windows-pwsh"),
                                        ("linux", "Bash", "linux-bash"),
                                        ("linux", "Zsh", "linux-zsh"),
                                        ("linux", "PowerShell 7", "linux-pwsh"),
                                        ("linux", "POSIX sh", "linux-sh"),
                                        ("darwin", "Zsh", "macos-zsh"),
                                        ("darwin", "Bash", "macos-bash"),
                                        ("darwin", "PowerShell 7", "macos-pwsh"),
                                        ("darwin", "POSIX sh", "macos-sh")):
            with self.subTest(target=target), patch.dict(os.environ, {native.ACTIVE_SHELL_ENV: ""}), patch.object(s.sys, "platform", platform), patch.object(
                    native, "resolve_native_shell", return_value=native.NativeShell(label, ("private-path",))):
                self.assertEqual(s.detect_target(), target)

    def test_launcher_hint_takes_precedence_over_configured_default(self):
        with patch.object(s.sys, "platform", "win32"), patch.dict(os.environ, {
            native.ACTIVE_SHELL_ENV: "Command Prompt", "MOXYSHELL_NATIVE_SHELL": "powershell"
        }), patch.object(native, "resolve_native_shell") as resolve, patch.object(
            p, "chat_response", return_value=reply("cls", "Clears the screen.")
        ) as ask, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(["ai-suggest", "--model", "local", "Clear the screen"]), 0)
            resolve.assert_not_called()
            self.assertIn("Command Prompt (cmd.exe)", ask.call_args.args[2])
            self.assertIn("  cls", output.getvalue())
            self.assertIn("Not executed", output.getvalue())
            self.assertEqual(cli.main(["ai-suggest", "--model", "local", "--target", "linux-bash", "Clear the screen"]), 0)
            self.assertIn("Linux, using Bash", ask.call_args.args[2])

    def test_invalid_hint_falls_back_to_configured_family(self):
        with patch.object(s.sys, "platform", "linux"), patch.dict(os.environ, {
            native.ACTIVE_SHELL_ENV: "Command Prompt", "MOXYSHELL_NATIVE_SHELL": "zsh"
        }), patch.object(native, "resolve_native_shell", return_value=native.NativeShell("Zsh", ("/bin/zsh",))) as resolve:
            self.assertEqual(s.detect_target(), "linux-zsh")
            resolve.assert_called_once_with(choice="zsh")

    def test_prompt_contains_only_task_and_target_not_host_context(self):
        with patch.dict("os.environ", {"SECRET": "sensitive-secret"}):
            for target, (os_name, shell_name) in s.TARGETS.items():
                prompt = s.build_prompt('List "Python" files', target)
                self.assertIn(os_name, prompt)
                self.assertIn(shell_name, prompt)
                self.assertIn(json.dumps('List "Python" files'), prompt)
                self.assertNotIn("sensitive-secret", prompt)
                self.assertIn("preview only", prompt)
                self.assertIn("exactly a JSON object", prompt)

    def test_invalid_task_before_any_request(self):
        with patch.object(p, "chat_response") as ask:
            for task, target in (("", "linux-bash"), ("x" * 4097, "linux-bash"),
                                 ("a\x1b", "linux-bash"), ("hello", "unknown")):
                with self.assertRaises(g.AIError):
                    s.suggest("compatible", "local", task, target)
            ask.assert_not_called()

    def test_cli_preview_no_execution_or_extra_host_data(self):
        out = io.StringIO()
        with patch.object(p, "chat_response", return_value=reply("find . -name '*.py'")) as ask,                 patch.object(native, "launch_native") as launch,                 patch("subprocess.Popen") as popen, patch("os.execv") as execv,                 redirect_stdout(out):
            code = cli.main(["ai-suggest", "--model", "qwen", "--target", "linux-bash", "List Python files"])
        self.assertEqual(code, 0)
        self.assertIn("find . -name '*.py'", out.getvalue())
        self.assertIn("Not executed", out.getvalue())
        self.assertEqual(ask.call_args.args[:2], ("compatible", "qwen"))
        self.assertIn("List Python files", ask.call_args.args[2])
        launch.assert_not_called()
        popen.assert_not_called()
        execv.assert_not_called()

    def test_cli_profile_default_target(self):
        with tempfile.TemporaryDirectory() as root:
            store = ai_profiles.ProfileStore(root)
            store.add("local", ai_profiles.AIProfile("qwen"))
            with patch.object(ai_profiles, "ProfileStore", return_value=store),                     patch.object(s, "detect_target", return_value="windows-powershell") as detect,                     patch.object(p, "chat_response", return_value=reply()) as ask, redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(["ai-suggest", "--profile", "local", "List files"]), 0)
                detect.assert_called_once()
                self.assertIn("Windows PowerShell", ask.call_args.args[2])

    def test_cli_failure_does_not_print_unvalidated_command(self):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(p, "chat_response", return_value=g.ChatResult("arbitrary output")),                 redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(cli.main(["ai-suggest", "--model", "m", "--target", "linux-sh", "List files"]), 1)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("AI error", err.getvalue())
        self.assertNotIn("arbitrary output", err.getvalue())

    def test_cli_no_stream_or_profile_mixing(self):
        with redirect_stderr(io.StringIO()):
            for options in (["--model", "m", "--stream"], ["--profile", "local", "--model", "m"]):
                with self.assertRaises(SystemExit):
                    cli.main(["ai-suggest", *options, "hello"])

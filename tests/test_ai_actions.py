"""AI action selection is untrusted; local execution is explicit and bounded."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_actions as a, ai_gateway as g, ai_providers as p, native


def reply(action):
    return g.ChatResult(json.dumps({"action": action}))


class ActionTests(unittest.TestCase):
    def test_choices_and_refusal(self):
        for action in (*a.ACTIONS, None):
            with self.subTest(action=action), patch.object(p, "chat_response", return_value=reply(action)):
                self.assertEqual(a.choose("compatible", "model", "Task"), action)

    def test_fenced_json(self):
        with patch.object(p, "chat_response", return_value=g.ChatResult('```json\n{"action":"disk-space"}\n```')):
            self.assertEqual(a.choose("compatible", "m", "Disk"), "disk-space")

    def test_invalid_model_output(self):
        values = [reply("delete"), reply(["disk-space"]), reply("disk-space; whoami"), reply(1),
                  g.ChatResult('{"action":"disk-space","path":"/"}'),
                  g.ChatResult('{"action":null,"action":"disk-space"}'),
                  g.ChatResult('{"action":"disk-space"}', True),
                  g.ChatResult("unexpected"), g.ChatResult("x" * 1025)]
        for value in values:
            with self.subTest(value=value), patch.object(p, "chat_response", return_value=value):
                with self.assertRaises(g.AIError):
                    a.choose("compatible", "m", "Task")

    def test_prompt_does_not_read_local_context(self):
        with patch.object(p, "chat_response", return_value=reply(None)) as ask, \
                patch.object(a.Path, "cwd", side_effect=AssertionError("cwd read")), \
                patch.object(a.os, "scandir", side_effect=AssertionError("directory read")):
            a.choose("compatible", "m", "Show disk")
        self.assertIn("Show disk", ask.call_args.args[2])
        self.assertIn("disk-space", ask.call_args.args[2])

    def test_invalid_task_no_connection(self):
        with patch.object(p, "chat_response") as ask:
            for task in ("", " " * 10, "x" * 4097, "\x1b"):
                with self.assertRaises(g.AIError):
                    a.choose("compatible", "m", task)
            ask.assert_not_called()

    def test_cancel_never_executes(self):
        for approval in ("", "run", "yes", "RUN ", "NO"):
            with self.subTest(approval=approval), patch("builtins.input", return_value=approval), \
                    patch.object(a, "execute") as run, redirect_stdout(io.StringIO()):
                self.assertEqual(a.run("disk-space"), 0)
                run.assert_not_called()

    def test_eof_never_executes(self):
        with patch("builtins.input", side_effect=EOFError), patch.object(a, "execute") as run, redirect_stdout(io.StringIO()):
            self.assertEqual(a.run("disk-space"), 0)
            run.assert_not_called()

    def test_approval_previews_exact_scope_and_executes_once(self):
        with tempfile.TemporaryDirectory() as temp:
            output = io.StringIO()
            path = Path(temp)
            def approve(prompt):
                self.assertIn(ascii(str(path)), output.getvalue())
                self.assertIn(a.ACTIONS["disk-space"], output.getvalue())
                return "RUN"
            with patch.object(a.Path, "cwd", return_value=path), patch("builtins.input", side_effect=approve), \
                    patch.object(a, "execute", return_value="Free: 10 GiB") as run, redirect_stdout(output):
                self.assertEqual(a.run("disk-space"), 0)
            run.assert_called_once_with("disk-space", path)
            self.assertIn("Free: 10 GiB", output.getvalue())

    def test_null_proposal_no_approval(self):
        with patch("builtins.input") as ask, patch.object(a, "execute") as run, redirect_stdout(io.StringIO()):
            self.assertEqual(a.run(None), 0)
            ask.assert_not_called()
            run.assert_not_called()

    def test_actual_directory_read_is_bounded_and_nonrecursive(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "sample").mkdir()
            (path / "sample" / "private-content").write_text("secret")
            self.assertEqual(a.execute("list-directory", path), "'sample'")
            for i in range(101):
                (path / f"file-{i}").touch()
            result = a.execute("list-directory", path)
            self.assertEqual(len(result.splitlines()), 101)
            self.assertIn("additional entries omitted", result)
            self.assertNotIn("private-content", result)

    def test_hostile_names_escaped(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock
        scanner = MagicMock()
        scanner.__enter__.return_value = iter([SimpleNamespace(name="x\x1b\n\u202e")])
        with patch.object(a.os, "scandir", return_value=scanner):
            result = a.execute("list-directory", Path.cwd())
        self.assertEqual(result, ascii("x\x1b\n\u202e"))

    def test_real_disk_and_runtime_information(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertIn("Free:", a.execute("disk-space", Path(temp)))
        self.assertIn("Logical CPUs:", a.execute("runtime-info", None))

    def test_noninteractive_rejected_before_network(self):
        with patch.object(native, "interactive_terminal", return_value=False), \
                patch.object(p, "chat_response") as ask, redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["ai-action", "--model", "m", "Disk"]), 2)
            ask.assert_not_called()

    def test_cli_executes_once_no_shell_or_result_upload(self):
        out = io.StringIO()
        with patch.object(native, "interactive_terminal", return_value=True), \
                patch.object(p, "chat_response", return_value=reply("runtime-info")) as ask, \
                patch("builtins.input", return_value="RUN"), patch("subprocess.Popen") as popen, \
                patch("os.execv") as execv, redirect_stdout(out):
            self.assertEqual(cli.main(["ai-action", "--model", "m", "Show CPU count"]), 0)
            ask.assert_called_once()
            popen.assert_not_called()
            execv.assert_not_called()
            self.assertIn("Logical CPUs:", out.getvalue())

    def test_cli_rejects_stream_and_autoapproval(self):
        for flag in ("--stream", "--yes"):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(["ai-action", "--model", "m", flag, "Disk"])

    def test_interrupt_no_execution(self):
        with patch.object(native, "interactive_terminal", return_value=True), \
                patch.object(p, "chat_response", return_value=reply("disk-space")), \
                patch("builtins.input", side_effect=KeyboardInterrupt), patch.object(a, "execute") as run, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["ai-action", "--model", "m", "Disk"]), 130)
            run.assert_not_called()

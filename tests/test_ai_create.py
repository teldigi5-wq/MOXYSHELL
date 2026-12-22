"""Exclusive file creation: no model-controlled paths, no overwrite, explicit approval."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_create as c, ai_audit, ai_gateway as g, ai_providers as p, native, workspace_scope as w


def reply(content):
    return g.ChatResult(json.dumps({"content": content}))


class CreateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "docs").mkdir()
        self.scope = w.WorkspaceScope.prepare(self.root, "docs")
        self.path = self.scope.directory / "note.txt"

    def test_parse_exact_bytes(self):
        content = "Hello\nUnicode: café\t!"
        self.assertEqual(c.parse(reply(content)), content.encode("utf-8"))
        self.assertIsNone(c.parse(reply(None)))

    def test_parse_invalid(self):
        for result in (reply(""), reply("  "), reply("x\x1b"), reply("x\u202e"), reply("x\r"),
                       reply("é" * 4097), reply(7), g.ChatResult('{"content":"x","path":"x"}'),
                       g.ChatResult('{"content":"a","content":"b"}'), g.ChatResult(reply("x").text, True)):
            with self.subTest(result=result), self.assertRaises(g.AIError):
                c.parse(result)

    def test_bad_names(self):
        for name in ("../n.txt", "x/y.txt", "C:x.txt", ".hidden.txt", "CON.txt", "NUL.txt",
                     "test.exe", "x.py", "x.txt.", "x.txt:stream", "x.txt ", "a" * 65 + ".txt"):
            with self.subTest(name=name), self.assertRaises(g.AIError):
                c.validate_name(name)

    def test_disapproval_never_creates_file(self):
        for response in ("RUN", "", "create", "NO"):
            with patch("builtins.input", return_value=response), redirect_stdout(io.StringIO()):
                self.assertEqual(c.run(self.scope, "note.txt", b"hello"), 0)
            self.assertFalse(self.path.exists())

    def test_eof_and_null_do_not_create(self):
        with patch("builtins.input", side_effect=EOFError), redirect_stdout(io.StringIO()):
            self.assertEqual(c.run(self.scope, "note.txt", b"hello"), 0)
            self.assertEqual(c.run(self.scope, "note.txt", None), 0)
        self.assertFalse(self.path.exists())

    def test_preview_and_exact_bytes(self):
        out = io.StringIO()
        payload = "hello\nworld\t☺".encode("utf-8")
        def approve(_):
            self.assertFalse(self.path.exists())
            self.assertIn(ascii(str(self.path)), out.getvalue())
            self.assertIn(ascii("hello\n"), out.getvalue())
            self.assertIn(ascii("world\t☺"), out.getvalue())
            return "CREATE"
        with patch("builtins.input", side_effect=approve), redirect_stdout(out):
            self.assertEqual(c.run(self.scope, "note.txt", payload), 0)
        self.assertEqual(self.path.read_bytes(), payload)

    def test_existing_file_unchanged(self):
        self.path.write_bytes(b"original")
        with self.assertRaises(g.AIError):
            c.create(self.scope, "note.txt", b"new")
        self.assertEqual(self.path.read_bytes(), b"original")

    def test_file_arrives_during_approval(self):
        def approve(_):
            self.path.write_bytes(b"other writer")
            return "CREATE"
        with patch("builtins.input", side_effect=approve), redirect_stdout(io.StringIO()), self.assertRaises(g.AIError):
            c.run(self.scope, "note.txt", b"new")
        self.assertEqual(self.path.read_bytes(), b"other writer")

    def test_directory_replaced_during_approval(self):
        def approve(_):
            self.scope.directory.rename(self.root / "old-docs")
            self.scope.directory.mkdir()
            return "CREATE"
        with patch("builtins.input", side_effect=approve), redirect_stdout(io.StringIO()), self.assertRaises(g.AIError):
            c.run(self.scope, "note.txt", b"new")
        self.assertFalse(self.path.exists())
        self.assertFalse((self.root / "old-docs" / "note.txt").exists())

    def test_audited_creation(self):
        audit = ai_audit.AuditStore(self.root / "audit.sqlite3")
        with patch("builtins.input", return_value="CREATE"), redirect_stdout(io.StringIO()):
            self.assertEqual(c.run(self.scope, "note.txt", b"unique secret content", audit=audit), 0)
        self.assertEqual(audit.recent()[0][2:4], ("create-text-file", "completed"))
        self.assertNotIn(b"unique secret content", audit.path.read_bytes())
        self.assertNotIn(b"note.txt", audit.path.read_bytes())

    def test_audit_failure_blocks_creation(self):
        audit = ai_audit.AuditStore(self.root / "audit.sqlite3")
        with patch.object(audit, "start", side_effect=g.AIError("unavailable")), patch("builtins.input", return_value="CREATE"), redirect_stdout(io.StringIO()), self.assertRaises(g.AIError):
            c.run(self.scope, "note.txt", b"new", audit=audit)
        self.assertFalse(self.path.exists())

    def test_cli_only_task_sent_and_no_process_exec(self):
        with patch.object(native, "interactive_terminal", return_value=True), patch.object(p, "chat_response", return_value=reply("draft")) as ask, \
                patch("builtins.input", return_value="CREATE"), patch("subprocess.Popen") as popen, patch("os.execv") as execv, redirect_stdout(io.StringIO()):
            result = cli.main(["ai-create", "--model", "m", "--workspace", str(self.root), "--directory", "docs", "--filename", "note.txt", "Draft a note"])
        self.assertEqual(result, 0)
        self.assertEqual(self.path.read_bytes(), b"draft")
        ask.assert_called_once()
        self.assertNotIn(str(self.root), ask.call_args.args[2])
        self.assertNotIn("note.txt", ask.call_args.args[2])
        popen.assert_not_called()
        execv.assert_not_called()

    def test_noninteractive_and_existing_target_rejected_before_request(self):
        args = ["ai-create", "--model", "m", "--workspace", str(self.root), "--directory", "docs", "--filename", "note.txt", "Draft"]
        with patch.object(p, "chat_response") as ask, redirect_stderr(io.StringIO()):
            with patch.object(native, "interactive_terminal", return_value=False):
                self.assertEqual(cli.main(args), 2)
            self.path.write_bytes(b"original")
            with patch.object(native, "interactive_terminal", return_value=True):
                self.assertEqual(cli.main(args), 1)
            ask.assert_not_called()

    def test_no_autoapprove_or_stream(self):
        for flag in ("--yes", "--stream"):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(["ai-create", "--model", "m", "--workspace", str(self.root), "--filename", "note.txt", flag, "Draft"])

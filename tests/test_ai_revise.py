"""Source sharing and revised-copy creation require separate approvals."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_revise as r, ai_audit, ai_gateway as g, ai_providers as p, native, workspace_scope as w


def reply(content):
    return g.ChatResult(json.dumps({"content": content}))


class ReviseTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.scope = w.WorkspaceScope.prepare(self.root)
        self.source = self.root / "original.txt"
        self.original = b"Original text.\r\nKeep this.\n"
        self.source.write_bytes(self.original)
        self.destination = self.root / "revised.txt"

    def run_revision(self, audit=None):
        return r.run(self.scope, "original.txt", "revised.txt", "compatible", "model",
                     "Improve wording", audit=audit, base_url="http://127.0.0.1:11434/v1")

    def test_send_refused_no_request_or_write(self):
        with patch("builtins.input", return_value="NO"), patch.object(p, "chat_response") as ask, redirect_stdout(io.StringIO()):
            self.assertEqual(self.run_revision(), 0)
            ask.assert_not_called()
        self.assertFalse(self.destination.exists())

    def test_send_eof_no_request(self):
        with patch("builtins.input", side_effect=EOFError), patch.object(p, "chat_response") as ask, redirect_stdout(io.StringIO()):
            self.assertEqual(self.run_revision(), 0)
            ask.assert_not_called()

    def test_success_diff_and_original_unchanged(self):
        out = io.StringIO()
        revised = "Revised text.\nKeep this.\n"
        approvals = iter(("SEND", "CREATE"))
        def approve(_):
            self.assertFalse(self.destination.exists())
            if "DIFF PREVIEW" not in out.getvalue():
                self.assertIn("127.0.0.1:11434", out.getvalue())
                self.assertIn("Original text.", out.getvalue())
            else:
                self.assertIn("+" + ascii("Revised text.\n"), out.getvalue())
                self.assertIn("-" + ascii("Original text.\r\n"), out.getvalue())
            return next(approvals)
        with patch("builtins.input", side_effect=approve), patch.object(p, "chat_response", return_value=reply(revised)) as ask, redirect_stdout(out):
            self.assertEqual(self.run_revision(), 0)
        self.assertEqual(self.source.read_bytes(), self.original)
        self.assertEqual(self.destination.read_bytes(), revised.encode())
        ask.assert_called_once()
        req = ask.call_args.args[2]
        self.assertIn("Original text.", req)
        self.assertNotIn(str(self.root), req)
        self.assertNotIn("original.txt", req)
        self.assertNotIn("revised.txt", req)

    def test_create_refused_no_write(self):
        with patch("builtins.input", side_effect=["SEND", "NO"]), patch.object(p, "chat_response", return_value=reply("Revised")), redirect_stdout(io.StringIO()):
            self.assertEqual(self.run_revision(), 0)
        self.assertEqual(self.source.read_bytes(), self.original)
        self.assertFalse(self.destination.exists())

    def test_null_unchanged_or_malformed_result(self):
        for result in (reply(None), reply(self.original.decode().replace("\r\n", "\n")), g.ChatResult("bad")):
            with patch("builtins.input", side_effect=["SEND", "NO"]), patch.object(p, "chat_response", return_value=result), redirect_stdout(io.StringIO()):
                if result.text == "bad":
                    with self.assertRaises(g.AIError):
                        self.run_revision()
                else:
                    self.assertEqual(self.run_revision(), 0)
            self.assertFalse(self.destination.exists())
        self.source.write_bytes(b"unchanged\n")
        with patch("builtins.input", return_value="SEND") as approve, patch.object(p, "chat_response", return_value=reply("unchanged\n")), redirect_stdout(io.StringIO()):
            self.assertEqual(self.run_revision(), 0)
            approve.assert_called_once()

    def test_path_metadata_can_be_stale_but_handle_bytes_are_verified(self):
        real_lstat = Path.lstat
        def stale(path):
            info = real_lstat(path)
            if path == self.source:
                return SimpleNamespace(st_mode=info.st_mode, st_nlink=info.st_nlink,
                    st_file_attributes=getattr(info, "st_file_attributes", 0),
                    st_dev=info.st_dev, st_ino=info.st_ino, st_size=info.st_size + 9,
                    st_mtime_ns=info.st_mtime_ns - 1000000, st_ctime_ns=info.st_ctime_ns - 1000000)
            return info
        with patch.object(Path, "lstat", stale):
            snapshot = r.read_source(self.scope, "original.txt")
            self.assertEqual(snapshot.payload, self.original)

    def test_path_and_handle_identity_mismatch_rejected(self):
        real_lstat = Path.lstat
        def changed(path):
            info = real_lstat(path)
            if path == self.source:
                return SimpleNamespace(st_mode=info.st_mode, st_nlink=info.st_nlink,
                    st_file_attributes=getattr(info, "st_file_attributes", 0),
                    st_dev=info.st_dev, st_ino=info.st_ino + 1)
            return info
        with patch.object(Path, "lstat", changed), self.assertRaisesRegex(g.AIError, "Source changed before reading"):
            r.read_source(self.scope, "original.txt")

    def test_same_size_content_change_before_send_rejected(self):
        def approve(_):
            self.source.write_bytes(b"X" + self.original[1:])
            return "SEND"
        with patch("builtins.input", side_effect=approve), patch.object(p, "chat_response") as ask, redirect_stdout(io.StringIO()), self.assertRaises(g.AIError):
            self.run_revision()
        ask.assert_not_called()

    def test_source_changed_before_send_no_request(self):
        def approve(_):
            self.source.write_bytes(b"other")
            return "SEND"
        with patch("builtins.input", side_effect=approve), patch.object(p, "chat_response") as ask, redirect_stdout(io.StringIO()), self.assertRaises(g.AIError):
            self.run_revision()
        ask.assert_not_called()

    def test_source_changed_during_request_no_write(self):
        def respond(*args, **kwargs):
            self.source.write_bytes(b"other")
            return reply("Revised")
        with patch("builtins.input", return_value="SEND"), patch.object(p, "chat_response", side_effect=respond), redirect_stdout(io.StringIO()), self.assertRaises(g.AIError):
            self.run_revision()
        self.assertFalse(self.destination.exists())

    def test_source_changed_before_create_no_write(self):
        def approve(prompt):
            if prompt.startswith("Type SEND"):
                return "SEND"
            self.source.write_bytes(b"other")
            return "CREATE"
        with patch("builtins.input", side_effect=approve), patch.object(p, "chat_response", return_value=reply("Revised")), redirect_stdout(io.StringIO()), self.assertRaises(g.AIError):
            self.run_revision()
        self.assertFalse(self.destination.exists())

    def test_existing_destination_rejected_before_send(self):
        self.destination.write_bytes(b"original destination")
        with patch("builtins.input") as approve, patch.object(p, "chat_response") as ask, self.assertRaises(g.AIError):
            self.run_revision()
        approve.assert_not_called()
        ask.assert_not_called()
        self.assertEqual(self.destination.read_bytes(), b"original destination")

    def test_destination_created_during_approval_no_overwrite(self):
        def approve(prompt):
            if prompt.startswith("Type SEND"):
                return "SEND"
            self.destination.write_bytes(b"other writer")
            return "CREATE"
        with patch("builtins.input", side_effect=approve), patch.object(p, "chat_response", return_value=reply("Revised")), redirect_stdout(io.StringIO()), self.assertRaises(g.AIError):
            self.run_revision()
        self.assertEqual(self.destination.read_bytes(), b"other writer")

    def test_invalid_source_bytes(self):
        for payload in (b"", b"\xff", b"x\x1b", b"x\r", b"x"*8193):
            self.source.write_bytes(payload)
            with self.subTest(payload=payload[:10]), self.assertRaises(g.AIError):
                r.read_source(self.scope, "original.txt")

    def test_source_directory_or_traversal_rejected(self):
        (self.root / "folder.txt").mkdir()
        for name in ("folder.txt", "../original.txt", "missing.txt"):
            with self.assertRaises(g.AIError):
                r.read_source(self.scope, name)

    def test_audit_contains_no_source_or_destination_content(self):
        store = ai_audit.AuditStore(self.root / "audit.sqlite3")
        with patch("builtins.input", side_effect=["SEND", "CREATE"]), patch.object(p, "chat_response", return_value=reply("Unique revised content")), redirect_stdout(io.StringIO()):
            self.assertEqual(self.run_revision(audit=store), 0)
        self.assertEqual(store.recent()[0][2:4], ("revise-text-copy", "completed"))
        raw = store.path.read_bytes()
        for secret in (b"Original text.", b"Unique revised content", b"original.txt", b"revised.txt"):
            self.assertNotIn(secret, raw)

    def test_noninteractive_cli_before_request(self):
        args = ["ai-revise", "--model", "m", "--workspace", str(self.root), "--source", "original.txt", "--filename", "revised.txt", "Rewrite"]
        with patch.object(native, "interactive_terminal", return_value=False), patch.object(p, "chat_response") as ask, redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(args), 2)
        ask.assert_not_called()

    def test_cli_success(self):
        args = ["ai-revise", "--model", "m", "--workspace", str(self.root), "--source", "original.txt", "--filename", "revised.txt", "Rewrite"]
        with patch.object(native, "interactive_terminal", return_value=True), patch.object(p, "chat_response", return_value=reply("Revised")), patch("builtins.input", side_effect=["SEND", "CREATE"]), redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(args), 0)
        self.assertEqual(self.destination.read_bytes(), b"Revised")
        self.assertEqual(self.source.read_bytes(), self.original)

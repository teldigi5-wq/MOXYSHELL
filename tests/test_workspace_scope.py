"""Explicit filesystem scopes never come from a provider."""
import io
import stat
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_actions as a, ai_gateway as g, ai_providers as p, native, workspace_scope as w


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.target = self.root / "project" / "src"
        self.target.mkdir(parents=True)
        (self.target / "example.py").write_text("local contents")

    def test_root_and_nested_scope(self):
        self.assertEqual(w.WorkspaceScope.prepare(self.root).directory, self.root)
        for relative in ("project/src", "project\\src"):
            scope = w.WorkspaceScope.prepare(self.root, relative)
            self.assertEqual(scope.revalidate(), self.target)

    def test_reject_absolute_drive_traversal_and_ambiguous_names(self):
        for relative in ("/tmp", "\\Windows", "C:secret", "C:\\Windows", "../other",
                         "project/../src", "project//src", "project/./src", "", "project/",
                         "project/src.", "project/src ", "NUL", "file:stream", "x\x1b"):
            with self.subTest(relative=relative), self.assertRaises(g.AIError):
                w.WorkspaceScope.prepare(self.root, relative)

    def test_missing_and_nondirectory(self):
        for relative in ("missing", "project/src/example.py"):
            with self.assertRaises(g.AIError):
                w.WorkspaceScope.prepare(self.root, relative)
        with self.assertRaises(g.AIError):
            w.WorkspaceScope.prepare(self.root / "missing")

    def test_link_and_reparse_rejected(self):
        for mode, attrs in ((stat.S_IFLNK, 0), (stat.S_IFDIR, stat.FILE_ATTRIBUTE_REPARSE_POINT)):
            with patch.object(Path, "lstat", return_value=SimpleNamespace(st_mode=mode, st_file_attributes=attrs)):
                with self.assertRaises(g.AIError):
                    w._identity(self.target)

    def test_real_symlink_where_supported(self):
        import os
        if os.name == "nt":
            # Windows may require elevated privileges for symlink creation;
            # the reparse-point test above covers the denial on every platform.
            return
        alias = self.root / "alias"
        alias.symlink_to(self.target, target_is_directory=True)
        with self.assertRaises(g.AIError):
            w.WorkspaceScope.prepare(self.root, "alias")
        with self.assertRaises(g.AIError):
            w.WorkspaceScope.prepare(alias)

    def test_replacement_detected_after_approval(self):
        scope = w.WorkspaceScope.prepare(self.root, "project/src")
        def approve(_):
            self.target.rename(self.target.with_name("previous"))
            self.target.mkdir()
            return "RUN"
        with patch("builtins.input", side_effect=approve), patch.object(a, "execute") as execute, redirect_stdout(io.StringIO()):
            with self.assertRaises(g.AIError):
                a.run("list-directory", scope=scope)
            execute.assert_not_called()

    def test_scope_revalidated_before_preview_and_after_approval(self):
        scope = w.WorkspaceScope.prepare(self.root, "project/src")
        out = io.StringIO()
        with patch("builtins.input", return_value="RUN"), patch.object(a, "execute", return_value="local-result") as run, redirect_stdout(out):
            self.assertEqual(a.run("list-directory", scope=scope), 0)
        run.assert_called_once_with("list-directory", self.target)
        self.assertIn(ascii(str(self.root)), out.getvalue())
        self.assertIn(ascii(str(self.target)), out.getvalue())

    def test_runtime_action_rejected_in_workspace(self):
        scope = w.WorkspaceScope.prepare(self.root)
        with patch("builtins.input") as approve, patch.object(a, "execute") as execute:
            with self.assertRaises(g.AIError):
                a.run("runtime-info", scope=scope)
            approve.assert_not_called()
            execute.assert_not_called()

    def test_workspace_catalog_omits_runtime(self):
        with patch.object(p, "chat_response", return_value=g.ChatResult('{"action":"runtime-info"}')) as ask:
            with self.assertRaises(g.AIError):
                a.choose("compatible", "m", "List files", workspace_only=True)
        self.assertNotIn("runtime-info", ask.call_args.args[2])

    def test_cli_invalid_scope_before_request(self):
        with patch.object(native, "interactive_terminal", return_value=True), patch.object(p, "chat_response") as ask, redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["ai-action", "--model", "m", "--workspace", str(self.root), "--directory", "../outside", "List entries"]), 1)
            ask.assert_not_called()

    def test_directory_requires_workspace(self):
        with patch.object(native, "interactive_terminal", return_value=True), patch.object(p, "chat_response") as ask, redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                cli.main(["ai-action", "--model", "m", "--directory", "project", "List entries"])
            ask.assert_not_called()

    def test_cli_workspace_not_sent_and_output_stays_local(self):
        out = io.StringIO()
        with patch.object(native, "interactive_terminal", return_value=True), \
                patch.object(p, "chat_response", return_value=g.ChatResult('{"action":"list-directory"}')) as ask, \
                patch("builtins.input", return_value="RUN"), redirect_stdout(out):
            self.assertEqual(cli.main(["ai-action", "--model", "m", "--workspace", str(self.root),
                                      "--directory", "project/src", "List entries"]), 0)
        ask.assert_called_once()
        self.assertNotIn(str(self.root), ask.call_args.args[2])
        self.assertNotIn("project/src", ask.call_args.args[2])
        self.assertIn("example.py", out.getvalue())
        self.assertNotIn("local contents", out.getvalue())

"""Local opt-in audit lifecycle and privacy tests, no network calls."""
import io
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_actions as a, ai_audit as au, ai_gateway as g, ai_providers as p, native


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "audit.sqlite3"
        self.store = au.AuditStore(self.path)

    def test_read_missing_does_not_create(self):
        self.assertEqual(self.store.recent(), [])
        self.assertFalse(self.path.exists())

    def test_approval_and_completion(self):
        record = self.store.start("disk-space")
        self.assertEqual(self.store.recent()[0][2:], ("disk-space", "approved", None))
        self.store.finish(record, "completed")
        row = self.store.recent()[0]
        self.assertEqual(row[0], record)
        self.assertEqual(row[3], "completed")
        self.assertIsNotNone(row[4])
        with self.assertRaises(au.AuditError):
            self.store.finish(record, "failed")

    def test_retention_and_limit(self):
        with patch.object(au, "MAX_RECORDS", 3):
            ids = [self.store.start("runtime-info") for _ in range(5)]
        self.assertEqual([r[0] for r in self.store.recent()], ids[-3:][::-1])
        self.assertEqual(len(self.store.recent(1)), 1)
        for limit in (0, 101, -1, True):
            with self.assertRaises(au.AuditError):
                self.store.recent(limit)

    def test_no_sensitive_fields(self):
        self.store.start("disk-space")
        with closing(sqlite3.connect(self.path)) as db, db:
            fields = [r[1] for r in db.execute("PRAGMA table_info(action_events)")]
        self.assertEqual(fields, ["sequence", "record_id", "approved_at", "action", "status", "finished_at"])

    def test_cancel_and_refusal_never_create_log(self):
        with patch("builtins.input", return_value="NO"), redirect_stdout(io.StringIO()):
            self.assertEqual(a.run("disk-space", audit=self.store), 0)
            self.assertEqual(a.run(None, audit=self.store), 0)
        self.assertFalse(self.path.exists())

    def test_approval_record_written_before_execution(self):
        def operation(*args):
            self.assertEqual(self.store.recent()[0][3], "approved")
            return "secret-result"
        with patch("builtins.input", return_value="RUN"), patch.object(a, "execute", side_effect=operation), redirect_stdout(io.StringIO()):
            self.assertEqual(a.run("runtime-info", audit=self.store), 0)
        self.assertEqual(self.store.recent()[0][3], "completed")
        self.assertNotIn(b"secret-result", self.path.read_bytes())

    def test_audit_start_failure_prevents_execution(self):
        with patch("builtins.input", return_value="RUN"), patch.object(self.store, "start", side_effect=au.AuditError("unavailable")), \
                patch.object(a, "execute") as execute, redirect_stdout(io.StringIO()):
            with self.assertRaises(au.AuditError):
                a.run("runtime-info", audit=self.store)
            execute.assert_not_called()

    def test_action_failure_recorded(self):
        with patch("builtins.input", return_value="RUN"), patch.object(a, "execute", side_effect=OSError("secret")), redirect_stdout(io.StringIO()):
            with self.assertRaises(g.AIError):
                a.run("disk-space", audit=self.store)
        self.assertEqual(self.store.recent()[0][3], "failed")
        self.assertNotIn(b"secret", self.path.read_bytes())

    def test_interrupt_recorded(self):
        with patch("builtins.input", return_value="RUN"), patch.object(a, "execute", side_effect=KeyboardInterrupt), redirect_stdout(io.StringIO()):
            with self.assertRaises(KeyboardInterrupt):
                a.run("runtime-info", audit=self.store)
        self.assertEqual(self.store.recent()[0][3], "interrupted")

    def test_completion_failure_does_not_retry(self):
        out = io.StringIO()
        with patch("builtins.input", return_value="RUN"), patch.object(a, "execute", return_value="result") as execute, \
                patch.object(self.store, "finish", side_effect=au.AuditError("unavailable")), redirect_stdout(out):
            with self.assertRaisesRegex(g.AIError, "Action completed"):
                a.run("runtime-info", audit=self.store)
            execute.assert_called_once()
        self.assertIn("result", out.getvalue())
        self.assertEqual(self.store.recent()[0][3], "approved")

    def test_bad_file_and_invalid_rows_rejected(self):
        self.path.write_text("not sqlite")
        with self.assertRaises(au.AuditError):
            self.store.recent()
        self.path.unlink()
        self.store.start("runtime-info")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE action_events SET action=?", ("\x1b[1m",))
        with self.assertRaises(au.AuditError):
            self.store.recent()

    def test_database_handles_released_after_success_and_failure(self):
        record = self.store.start("runtime-info")
        self.store.finish(record, "completed")
        self.assertEqual(self.store.recent()[0][3], "completed")
        with self.assertRaises(au.AuditError):
            self.store.finish(record, "failed")
        # On Windows, unlink fails if any SQLite connection remains open.
        self.path.unlink()
        self.assertFalse(self.path.exists())

    def test_cli_view_offline(self):
        self.store.start("list-directory")
        out = io.StringIO()
        with patch.object(au, "AuditStore", return_value=self.store), patch.object(p, "chat_response") as ask, redirect_stdout(out):
            self.assertEqual(cli.main(["ai-audit", "--limit", "1"]), 0)
            ask.assert_not_called()
        self.assertIn("list-directory", out.getvalue())
        self.assertIn("outcome unknown", out.getvalue())

    def test_cli_audit_is_opt_in(self):
        for enabled in (False, True):
            with patch.object(au, "AuditStore", return_value=self.store) as store, \
                    patch.object(native, "interactive_terminal", return_value=True), \
                    patch.object(p, "chat_response", return_value=g.ChatResult('{"action":"runtime-info"}')) as ask, \
                    patch("builtins.input", return_value="RUN"), redirect_stdout(io.StringIO()):
                args = ["ai-action", "--model", "m"] + (["--audit"] if enabled else []) + ["CPU"]
                self.assertEqual(cli.main(args), 0)
                self.assertEqual(store.call_count, int(enabled))
                ask.assert_called_once()
            self.assertEqual(self.path.exists(), enabled)

    def test_invalid_cli_limit(self):
        with patch.object(au, "AuditStore", return_value=self.store), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["ai-audit", "--limit", "101"]), 1)
        self.assertFalse(self.path.exists())

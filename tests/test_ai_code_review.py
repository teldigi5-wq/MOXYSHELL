"""Code review trusts neither the selected file nor the model response."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_code_review as review, ai_gateway as g, ai_providers as p
from moxyshell.services import ai_profiles, native


class CodeReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.folder = self.root / "src"
        self.folder.mkdir()
        self.source = self.folder / "sample.py"
        self.original = b"def add(a, b):\r\n    return a - b\r\n"
        self.source.write_bytes(self.original)
        self.options = dict(base_url=g.DEFAULT_BASE_URL, api_key_env=None, timeout=30, max_tokens=1024)
        self.out = io.StringIO()

    def run_review(self, source="src/sample.py", question="Review this function", **overrides):
        return review.run(self.root, source, p.COMPATIBLE, "coder", question,
                          **{**self.options, **overrides})

    def test_review_shares_only_selected_snapshot_after_send(self):
        (self.folder / "unrelated.py").write_text("not selected", encoding="utf-8")
        def approve(_):
            self.assertIn("return a - b", self.out.getvalue())
            self.assertIn("Review this function", self.out.getvalue())
            self.assertIn("127.0.0.1:11434", self.out.getvalue())
            ask.assert_not_called()
            return "SEND"
        with patch("builtins.input", side_effect=approve), patch.object(
            p, "chat_response", return_value=g.ChatResult("Line 2: use addition.")
        ) as ask, redirect_stdout(self.out):
            self.assertEqual(self.run_review(), 0)
        ask.assert_called_once()
        prompt = ask.call_args.args[2]
        data = json.loads(prompt.split("Input: ", 1)[1])
        self.assertEqual(data, {"source": self.original.decode(), "question": "Review this function"})
        self.assertNotIn("sample.py", prompt)
        self.assertNotIn(str(self.root), prompt)
        self.assertNotIn("not selected", prompt)
        self.assertEqual(self.source.read_bytes(), self.original)
        self.assertIn("unverified advice", self.out.getvalue())
        self.assertEqual(sorted(x.name for x in self.folder.iterdir()), ["sample.py", "unrelated.py"])

    def test_cancel_and_eof_never_contact_model(self):
        for approval in ("", "send", "NO", EOFError()):
            with patch("builtins.input", side_effect=[approval]), patch.object(p, "chat_response") as ask, redirect_stdout(self.out):
                self.assertEqual(self.run_review(), 0)
            ask.assert_not_called()

    def test_remote_and_key_endpoints_refused_before_reading(self):
        for options in ({"base_url": "https://example.com/v1"},
                        {"base_url": "http://localhost:11434/v1"},
                        {"api_key_env": "REVIEW_KEY"}):
            with self.subTest(options=options), patch.object(review.ai_revise, "_read_snapshot") as read, patch.object(p, "chat_response") as ask:
                with self.assertRaises(g.AIError):
                    self.run_review(**options)
                read.assert_not_called()
                ask.assert_not_called()

    def test_supported_literal_loopback_addresses(self):
        for url in ("http://127.0.0.1:11434/v1", "http://[::1]:11434/v1"):
            options = {**self.options, "base_url": url}
            self.assertEqual(review.local_endpoint(p.COMPATIBLE, "coder", options), url)

    def test_invalid_or_sensitive_paths_rejected(self):
        for path in ("../sample.py", "/sample.py", "C:\\sample.py", "src/../sample.py",
                     "src//sample.py", "src/.env", ".git/config.py", "src/credentials.py",
                     "src/private-key.py", "src/secret.ts", "src/sample.json", "src/CON.py",
                     "src/sample.py:stream", "src/"):
            with self.subTest(path=path), patch.object(review.ai_revise, "_read_snapshot") as read:
                with self.assertRaises(g.AIError):
                    self.run_review(source=path)
                read.assert_not_called()

    def test_invalid_source_data_refused(self):
        for raw in (b"", b"\xff", b"x\x1b", b"x" * 8193, b"x\r"):
            self.source.write_bytes(raw)
            with self.subTest(raw=raw[:5]), patch.object(p, "chat_response") as ask:
                with self.assertRaises(g.AIError):
                    self.run_review()
                ask.assert_not_called()

    def test_secret_tripwires_do_not_print_or_share_values(self):
        candidates = [b'password = "synthetic-test-value"', b"-----BEGIN PRIVATE KEY-----",
                      b"ghp_" + b"x" * 30, b"api_key = 'demo-only-secret'"]
        for raw in candidates:
            self.source.write_bytes(raw)
            with self.subTest(raw=raw[:9]), patch.object(p, "chat_response") as ask, redirect_stdout(self.out):
                with self.assertRaisesRegex(g.AIError, "Possible credential"):
                    self.run_review()
                ask.assert_not_called()
                self.assertNotIn(raw.decode(), self.out.getvalue())
        self.source.write_bytes(self.original)
        with patch.object(p, "chat_response") as ask, self.assertRaises(g.AIError):
            self.run_review(question='password = "synthetic-test-value"')
        ask.assert_not_called()

    def test_source_changed_after_preview_refused(self):
        def approve(_):
            self.source.write_bytes(self.original.replace(b"-", b"+"))
            return "SEND"
        with patch("builtins.input", side_effect=approve), patch.object(p, "chat_response") as ask, redirect_stdout(self.out):
            with self.assertRaisesRegex(g.AIError, "changed since preview"):
                self.run_review()
            ask.assert_not_called()

    def test_source_changed_during_inference_warns(self):
        def respond(*args, **kwargs):
            self.source.write_bytes(b"changed")
            return g.ChatResult("Advice for earlier source")
        err = io.StringIO()
        with patch("builtins.input", return_value="SEND"), patch.object(p, "chat_response", side_effect=respond), redirect_stdout(self.out), redirect_stderr(err):
            self.assertEqual(self.run_review(), 0)
        self.assertIn("earlier snapshot", err.getvalue())

    def test_untrusted_output_and_truncation(self):
        err = io.StringIO()
        with patch("builtins.input", return_value="SEND"), patch.object(
            p, "chat_response", return_value=g.ChatResult("text\x1b\u202e", truncated=True)
        ), redirect_stdout(self.out), redirect_stderr(err):
            self.assertEqual(self.run_review(), 0)
        self.assertNotIn("\x1b", self.out.getvalue())
        self.assertIn("\\u202e", self.out.getvalue())
        self.assertIn("incomplete review", err.getvalue())

    def test_connection_failure_does_not_write_or_retry(self):
        with patch("builtins.input", return_value="SEND"), patch.object(
            p, "chat_response", side_effect=g.AIError("Could not connect")
        ) as ask, redirect_stdout(self.out), redirect_stderr(io.StringIO()), self.assertRaisesRegex(g.AIError, "Could not connect"):
            self.run_review()
        ask.assert_called_once()
        self.assertEqual(self.source.read_bytes(), self.original)

    def test_noninteractive_cli_never_reads_source_or_contacts_model(self):
        args = ["ai-review", "src/sample.py", "--workspace", str(self.root), "--model", "coder"]
        with patch.object(native, "interactive_terminal", return_value=False), patch.object(
            review, "run"
        ) as run, redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(args), 2)
        run.assert_not_called()

    def test_cli_saved_local_profile(self):
        args = ["ai-review", "src/sample.py", "--workspace", str(self.root), "--profile", "coder"]
        profile = ai_profiles.AIProfile("test-model")
        with patch.object(native, "interactive_terminal", return_value=True), patch.object(
            ai_profiles.ProfileStore, "get", return_value=profile
        ), patch("builtins.input", return_value="SEND"), patch.object(
            p, "chat_response", return_value=g.ChatResult("Review")
        ) as ask, redirect_stdout(self.out):
            self.assertEqual(cli.main(args), 0)
        self.assertEqual(ask.call_args.args[:2], (p.COMPATIBLE, "test-model"))
        self.assertEqual(ask.call_args.kwargs["timeout"], 120)

    def test_existing_revision_reader_still_restricts_txt(self):
        scope = review.WorkspaceScope.prepare(self.root, "src")
        with self.assertRaises(g.AIError):
            review.ai_revise.read_source(scope, "sample.py")


if __name__ == "__main__":
    unittest.main()

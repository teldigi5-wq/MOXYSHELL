"""Bounded multi-file context and model reference validation."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_code_review as review, ai_gateway as g, ai_providers as p, native


class EvidenceReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.primary = self.root / "main.py"
        self.primary.write_bytes(b"def add(a, b):\n    return a - b\n")
        self.test_file = self.root / "test_main.py"
        self.test_file.write_bytes(b"def test_add():\n    assert add(1, 2) == 3\n")
        self.extra = self.root / "other.py"
        self.extra.write_bytes(b"# unrelated file\n")
        self.options = dict(base_url=g.DEFAULT_BASE_URL, api_key_env=None, timeout=30, max_tokens=2048)
        self.out = io.StringIO()
        self.question = "Review correctness and existing tests"
        self.reply = {"findings": [{"text": "The implementation subtracts; the selected test expects addition.",
                                    "references": [{"file": 1, "line": 2}, {"file": 2, "line": 2}]}],
                      "limitations": "Tests were not executed."}

    def run_review(self, context=("test_main.py",), question=None):
        return review.run(self.root, "main.py", p.COMPATIBLE, "coder", question or self.question,
                          context=context, **self.options)

    def result(self, data=None):
        return g.ChatResult(json.dumps(self.reply if data is None else data))

    def test_selected_context_and_citations(self):
        def approve(_):
            self.assertIn("Source [1] (primary)", self.out.getvalue())
            self.assertIn("Source [2] (context)", self.out.getvalue())
            self.assertIn("assert add(1, 2) == 3", self.out.getvalue())
            ask.assert_not_called()
            return "SEND"
        with patch("builtins.input", side_effect=approve), patch.object(
            p, "chat_response", return_value=self.result()
        ) as ask, redirect_stdout(self.out):
            self.assertEqual(self.run_review(), 0)
        prompt = ask.call_args.args[2]
        data = json.loads(prompt.split("Input: ", 1)[1])
        self.assertEqual(data["question"], self.question)
        self.assertEqual([file["id"] for file in data["files"]], [1, 2])
        self.assertEqual(data["files"][0]["role"], "primary")
        self.assertEqual(data["files"][1]["role"], "context")
        self.assertEqual(data["files"][1]["numbered_source"],
                         "1: def test_add():\n2:     assert add(1, 2) == 3\n")
        schema = ask.call_args.kwargs["response_schema"]
        self.assertEqual(schema["required"], ["findings", "limitations"])
        ref = schema["properties"]["findings"]["items"]["properties"]["references"]["items"]
        self.assertEqual(ref["properties"]["file"]["enum"], [1, 2])
        self.assertEqual(ref["properties"]["line"]["maximum"], 2)
        self.assertFalse(ref["additionalProperties"])
        self.assertNotIn("unrelated file", prompt)
        self.assertNotIn(str(self.root), prompt)
        self.assertNotIn("test_main.py", prompt)
        self.assertIn("Never claim tests are absent across a project", prompt)
        self.assertIn("[1:2] [2:2]", self.out.getvalue())
        self.assertIn("not factual support", self.out.getvalue())
        self.assertEqual(self.primary.read_bytes(), b"def add(a, b):\n    return a - b\n")

    def test_endpoint_failure_never_retries_or_falls_back(self):
        err = io.StringIO()
        with patch("builtins.input", return_value="SEND"), patch.object(
            p, "chat_response", side_effect=g.AIError("HTTP 400")
        ) as ask, redirect_stdout(self.out), redirect_stderr(err):
            with self.assertRaisesRegex(g.AIError, "HTTP 400"):
                self.run_review()
        ask.assert_called_once()
        self.assertIn("JSON schema responses", err.getvalue())

    def test_model_error_diagnostic_does_not_echo_response(self):
        selected = review.read_sources(self.root, "main.py", ["test_main.py"])
        with self.assertRaisesRegex(g.AIError, "invalid or duplicate-key JSON") as error:
            review.parse_review(g.ChatResult("untrusted model response"), selected)
        self.assertNotIn("untrusted model response", str(error.exception))

    def test_three_files_allowed_and_input_order_preserved(self):
        selected = review.read_sources(self.root, "main.py", ["other.py", "test_main.py"])
        self.assertEqual([file.name for file in selected], ["main.py", "other.py", "test_main.py"])

    def test_excess_context_rejected_before_reading(self):
        with patch.object(review.ai_revise, "_read_snapshot") as read, self.assertRaisesRegex(g.AIError, "at most two"):
            self.run_review(context=("a.py", "b.py", "c.py"))
        read.assert_not_called()

    def test_duplicates_refused(self):
        for context in (("main.py",), ("test_main.py", "test_main.py")):
            with self.subTest(context=context), patch.object(p, "chat_response") as ask:
                with self.assertRaisesRegex(g.AIError, "only once"):
                    self.run_review(context=context)
                ask.assert_not_called()

    def test_total_budget_refused_before_preview(self):
        self.primary.write_bytes(b"x" * 8192)
        self.test_file.write_bytes(b"x" * 8192)
        self.extra.write_bytes(b"x")
        with patch("builtins.input") as approval, patch.object(p, "chat_response") as ask, redirect_stdout(self.out):
            with self.assertRaisesRegex(g.AIError, "16384"):
                self.run_review(context=("test_main.py", "other.py"))
            approval.assert_not_called()
            ask.assert_not_called()
        self.assertEqual(self.out.getvalue(), "")

    def test_prompt_budget_refused_even_within_byte_budget(self):
        self.test_file.write_bytes(b"x\n" * 4096)
        with patch("builtins.input") as approval, patch.object(p, "chat_response") as ask, redirect_stdout(self.out):
            with self.assertRaisesRegex(g.AIError, "prompt limit"):
                self.run_review()
            approval.assert_not_called()
            ask.assert_not_called()

    def test_invalid_context_refuses_all_before_preview(self):
        for name in ("../outside.py", "missing.py", ".git/config.py"):
            with self.subTest(name=name), patch("builtins.input") as approval, patch.object(p, "chat_response") as ask, redirect_stdout(self.out):
                with self.assertRaises(g.AIError):
                    self.run_review(context=(name,))
                approval.assert_not_called()
                ask.assert_not_called()
        self.assertEqual(self.out.getvalue(), "")

    def test_sensitive_context_refuses_all_before_preview(self):
        self.test_file.write_bytes(b'password = "synthetic-placeholder"')
        with patch("builtins.input") as approval, patch.object(p, "chat_response") as ask, redirect_stdout(self.out):
            with self.assertRaisesRegex(g.AIError, "Possible credential"):
                self.run_review()
            approval.assert_not_called()
            ask.assert_not_called()
        self.assertEqual(self.out.getvalue(), "")

    def test_cancel_before_send(self):
        with patch("builtins.input", return_value=""), patch.object(p, "chat_response") as ask, redirect_stdout(self.out):
            self.assertEqual(self.run_review(), 0)
        ask.assert_not_called()

    def test_context_changed_after_preview(self):
        def approve(_):
            self.test_file.write_bytes(b"changed")
            return "SEND"
        with patch("builtins.input", side_effect=approve), patch.object(p, "chat_response") as ask, redirect_stdout(self.out):
            with self.assertRaisesRegex(g.AIError, "changed since preview"):
                self.run_review()
            ask.assert_not_called()

    def test_context_changed_during_request(self):
        def respond(*args, **kwargs):
            self.test_file.write_bytes(b"changed")
            return self.result()
        err = io.StringIO()
        with patch("builtins.input", return_value="SEND"), patch.object(p, "chat_response", side_effect=respond), redirect_stdout(self.out), redirect_stderr(err):
            self.assertEqual(self.run_review(), 0)
        self.assertIn("earlier snapshot", err.getvalue())

    def test_invalid_references_rejected_without_rendering_any_findings(self):
        for refs in ([], [{"file": 3, "line": 1}], [{"file": 2, "line": 3}],
                     [{"file": True, "line": 1}], [{"file": 1, "line": False}],
                     [{"file": 1, "line": 0}], [{"file": 1, "line": 1}, {"file": 1, "line": 1}],
                     [{"file": "1", "line": 1}], [{"file": 1, "line": 1, "extra": "x"}]):
            result = self.result({"findings": [{"text": "Do not render this", "references": refs}],
                                  "limitations": "None visible"})
            out = io.StringIO()
            with self.subTest(refs=refs), patch("builtins.input", return_value="SEND"), patch.object(
                p, "chat_response", return_value=result
            ), redirect_stdout(out), self.assertRaisesRegex(g.AIError, "reference schema"):
                self.run_review()
            self.assertNotIn("Do not render this", out.getvalue())

    def test_malformed_duplicate_or_truncated_output_rejected(self):
        selected = review.read_sources(self.root, "main.py", ["test_main.py"])
        for result in (g.ChatResult("not JSON"), g.ChatResult('{"findings":[],"findings":[],"limitations":"x"}'),
                       g.ChatResult(json.dumps(self.reply), truncated=True),
                       self.result({"findings": [], "limitations": ""}),
                       self.result({"findings": [], "limitations": "text\ntext"}),
                       g.ChatResult("x" * (review.MAX_REVIEW_CHARS + 1))):
            with self.subTest(text=result.text[:30]), self.assertRaises(g.AIError):
                review.parse_review(result, selected)

    def test_model_cannot_insert_unchecked_inline_references(self):
        selected = review.read_sources(self.root, "main.py", ["test_main.py"])
        for data in ({"findings": [], "limitations": "See [99:99]"},
                     {"findings": [{"text": "See [99:99]", "references": [{"file": 1, "line": 1}]}],
                      "limitations": "Only selected files"}):
            with self.assertRaises(g.AIError):
                review.parse_review(self.result(data), selected)

    def test_empty_review_does_not_claim_correctness(self):
        with patch("builtins.input", return_value="SEND"), patch.object(
            p, "chat_response", return_value=self.result({"findings": [], "limitations": "Only selected files reviewed"})
        ), redirect_stdout(self.out):
            self.assertEqual(self.run_review(), 0)
        self.assertIn("does not establish code correctness", self.out.getvalue())

    def test_json_fence_supported(self):
        selected = review.read_sources(self.root, "main.py", ["test_main.py"])
        result = g.ChatResult("```json\n" + json.dumps(self.reply) + "\n```")
        self.assertEqual(review.parse_review(result, selected), (self.reply["findings"], self.reply["limitations"]))

    def test_repeated_cli_context(self):
        args = ["ai-review", "main.py", "--workspace", str(self.root), "--model", "coder",
                "--context", "test_main.py", "--context", "other.py"]
        with patch.object(native, "interactive_terminal", return_value=True), patch.object(
            review, "run", return_value=0
        ) as run:
            self.assertEqual(cli.main(args), 0)
        self.assertEqual(run.call_args.kwargs["context"], ["test_main.py", "other.py"])


if __name__ == "__main__":
    unittest.main()

"""Bounded, selected-source research; no implicit AI or link traversal."""
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import web_info as w, web_research as r, web_search as s

A = w.SearchResult("First", "https://example.test/one", "Python guide")
B = w.SearchResult("Second", "https://another.test/two", "Python reference")
C = w.SearchResult("Third", "https://third.test/three", "Python news")


class ResearchTests(unittest.TestCase):
    def test_selection_validation(self):
        self.assertEqual(r._selection("2, 1", 3), [2, 1])
        self.assertEqual(r._selection("", 3), [])
        for value in ("0", "4", "1,1", "1,2,3,4", "all", "1;2", "1," ):
            with self.subTest(value=value), self.assertRaises(w.WebError):
                r._selection(value, 3)

    def test_only_selected_sources_and_public_connector(self):
        unsafe = w.SearchResult("Skip", "https://example.test/track?key=x", "skip")
        with patch("builtins.input", return_value="2,1"), patch.object(
            w, "_request", side_effect=[("text/plain", "Python reference"), ("text/html", "<p>Python guide</p>")]
        ) as req, patch.object(w.ai_providers, "chat_response") as ai, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(r.run("Python", [unsafe, A, B, C, A], provider="Wikipedia", timeout=15), 0)
            self.assertEqual([call.args[1:4] for call in req.call_args_list],
                             [("another.test", 443, "/two"), ("example.test", 443, "/one")])
            self.assertTrue(all(call.kwargs["connect"] is r.crawl._public_connect for call in req.call_args_list))
            ai.assert_not_called()
        self.assertIn("Retrieved 2/2", out.getvalue())
        self.assertNotIn("track?key=x", out.getvalue())
        self.assertIn("unverified", out.getvalue())

    def test_cancel_invalid_or_empty_no_page_reads(self):
        for choice in ("", "1,1", "5"):
            with self.subTest(choice=choice), patch("builtins.input", return_value=choice), patch.object(
                r, "_read"
            ) as read, redirect_stdout(io.StringIO()):
                if choice:
                    with self.assertRaises(w.WebError):
                        r.run("Python", [A], provider="Wikipedia", timeout=15)
                else:
                    self.assertEqual(r.run("Python", [A], provider="Wikipedia", timeout=15), 0)
                read.assert_not_called()
        with patch("builtins.input") as prompt, patch.object(r, "_read") as read, redirect_stdout(io.StringIO()):
            self.assertEqual(r.run("Python", [], provider="Wikipedia", timeout=15), 0)
            prompt.assert_not_called()
            read.assert_not_called()

    def test_failure_keeps_success_and_all_failure_nonzero(self):
        with patch("builtins.input", return_value="1,2"), patch.object(
            r, "_read", side_effect=[w.WebError("unavailable"), w.Page(B.url, "Python reference", True)]
        ), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(r.run("Python", [A, B], provider="Wikipedia", timeout=15), 0)
        self.assertIn("Unavailable:", out.getvalue())
        self.assertIn("Retrieved 1/2", out.getvalue())
        self.assertIn("truncated", out.getvalue())
        with patch("builtins.input", return_value="1"), patch.object(
            r, "_read", side_effect=w.WebError("unavailable")
        ), redirect_stdout(io.StringIO()):
            self.assertEqual(r.run("Python", [A], provider="Wikipedia", timeout=15), 1)

    def test_cli_dispatch_interactive_and_preflight(self):
        with patch.object(cli.native, "interactive_terminal", return_value=True), patch.object(
            s, "wikipedia", return_value=[A]
        ) as search, patch("builtins.input", return_value=""), redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["web-research", "Python"]), 0)
            search.assert_called_once_with("Python", limit=5, timeout=30)
        with patch.object(cli.native, "interactive_terminal", return_value=False), patch.object(
            s, "wikipedia"
        ) as search, redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["web-research", "Python"]), 1)
            search.assert_not_called()
        with patch.object(cli.native, "interactive_terminal", return_value=True), patch.object(
            s, "wikipedia"
        ) as search, redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["web-research", "Python", "--timeout", "31"]), 1)
            search.assert_not_called()

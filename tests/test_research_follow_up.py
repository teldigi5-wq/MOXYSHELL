"""The optional second research round cannot silently send or fetch data."""
import io
import json
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_gateway as g, ai_profiles, research_synthesis as s
from moxyshell.services import web_info as w, web_research as r, web_search

PROFILE = ai_profiles.AIProfile("local-model")
A = w.SearchResult("First", "https://example.test/one", "Python guide")
B = w.SearchResult("Second", "https://another.test/two", "Python history")
DUPLICATE = w.SearchResult("Duplicate", "https://EXAMPLE.test:443/one", "duplicate")
QUERY = "Python history"


def response(ids, suggestion=None):
    data = {"claims": [{"text": "Python evidence.", "sources": ids}], "limitations": "Excerpts only."}
    if suggestion is not None:
        data["follow_up_query"] = suggestion
    return g.ChatResult(json.dumps(data))


class FollowUpTests(unittest.TestCase):
    def run_session(self, choices, *, suggestions=QUERY, extra=(DUPLICATE, B), answers=None):
        if answers is None:
            answers = [response([1], suggestions), response([1, 2])]
        with patch.object(cli.native, "interactive_terminal", return_value=True), patch.object(
            ai_profiles.ProfileStore, "get", return_value=PROFILE
        ), patch.object(web_search, "wikipedia", side_effect=[[A], list(extra)]) as search, patch(
            "builtins.input", side_effect=choices
        ), patch.object(r, "_read", side_effect=lambda url, timeout: w.Page(url, "Python history and guide", False)) as read, patch.object(
            s.ai_providers, "chat_response", side_effect=answers
        ) as ai, redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            status = cli.main(["web-research", "Python", "--ai-profile", "local", "--follow-up"])
        return status, search, read, ai, out.getvalue(), err.getvalue()

    def test_two_rounds_preserve_original_question_and_source_ids(self):
        status, search, read, ai, out, err = self.run_session(["1", "SEND", "SEARCH", "2", "SEND"])
        self.assertEqual(status, 0, err)
        self.assertEqual([c.args[0] for c in search.call_args_list], ["Python", QUERY])
        self.assertEqual([c.args[0] for c in read.call_args_list], [A.url, B.url])
        self.assertEqual(ai.call_count, 2)
        final_prompt = ai.call_args.args[2]
        self.assertIn('"question": "Python"', final_prompt)
        self.assertIn('"id": 1', final_prompt)
        self.assertIn('"id": 2', final_prompt)
        self.assertNotIn("example.test", final_prompt)
        self.assertIn("Exact query to send (escaped): " + ascii(QUERY), out)
        self.assertIn("Python evidence. [1] [2]", out)
        self.assertIn("Source [2]: " + ascii(B.url), out)

    def test_each_approval_is_independent(self):
        for choices, counts in ((["1", ""], (1, 1, 0)),
                                (["1", "SEND", "search"], (1, 1, 1)),
                                (["1", "SEND", "SEARCH", ""], (2, 1, 1)),
                                (["1", "SEND", "SEARCH", "2", ""], (2, 2, 1)),
                                (["1", "SEND", EOFError], (1, 1, 1))):
            with self.subTest(choices=choices):
                status, search, read, ai, _, err = self.run_session(choices)
                self.assertEqual(status, 0, err)
                self.assertEqual((search.call_count, read.call_count, ai.call_count), counts)

    def test_empty_or_repeated_query_does_not_search(self):
        for suggestion in ("", "  ", " PYTHON "):
            with self.subTest(suggestion=suggestion):
                status, search, _, ai, _, err = self.run_session(["1", "SEND"], suggestions=suggestion)
                self.assertEqual(status, 0, err)
                self.assertEqual(search.call_count, 1)
                self.assertEqual(ai.call_count, 1)

    def test_invalid_suggestion_never_searches(self):
        for suggestion in ("https://example.test", "query\nother", "x" * 241, "!!!", 12):
            with self.subTest(suggestion=suggestion):
                status, search, _, _, _, err = self.run_session(["1", "SEND"], suggestions=suggestion)
                self.assertEqual(status, 1)
                self.assertEqual(search.call_count, 1)
                self.assertIn("citation schema", err)

    def test_no_new_sources_keeps_first_answer(self):
        status, search, read, ai, out, err = self.run_session(["1", "SEND", "SEARCH"], extra=[DUPLICATE])
        self.assertEqual(status, 0, err)
        self.assertEqual((search.call_count, read.call_count, ai.call_count), (2, 1, 1))
        self.assertIn("initial answer remains", out)

    def test_second_round_cannot_reference_unretrieved_id(self):
        status, search, _, ai, out, err = self.run_session(
            ["1", "SEND", "SEARCH", "2", "SEND"], answers=[response([1], QUERY), response([3])])
        self.assertEqual(status, 1)
        self.assertEqual((search.call_count, ai.call_count), (2, 2))
        self.assertNotIn("Python evidence. [3]", out)
        self.assertIn("citation schema", err)

    def test_requires_profile_before_search(self):
        with patch.object(cli.native, "interactive_terminal", return_value=True), patch.object(
            web_search, "wikipedia"
        ) as search, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(["web-research", "Python", "--follow-up"]), 1)
            search.assert_not_called()
            self.assertIn("requires --ai-profile", err.getvalue())

    def test_second_round_number_range_and_budget(self):
        self.assertEqual(r._selection("11,20,12", 10, offset=10), [11, 20, 12])
        for selection in ("1", "10", "21", "11,12,13,14", "11,11"):
            with self.subTest(selection=selection), self.assertRaises(w.WebError):
                r._selection(selection, 10, offset=10)

    def test_failed_source_not_retried_or_citable(self):
        failed = w.SearchResult("Failed", "https://failed.test/", "Python")
        with patch("builtins.input", side_effect=["1,2", "SEND", "SEARCH", "3", "SEND"]), patch.object(
            r, "_read", side_effect=[w.Page(A.url, "Python", False), w.WebError("Failed"), w.Page(B.url, "Python history", False)]
        ) as read, patch.object(s.ai_providers, "chat_response", side_effect=[response([1], QUERY), response([2, 3])]), redirect_stdout(io.StringIO()):
            with self.assertRaises(w.WebError):
                r.run("Python", [A, failed], provider="Wikipedia", timeout=15, ai_profile=PROFILE,
                      ai_settings=s.options(PROFILE, 15), follow_up_search=lambda _: [failed, B])
            self.assertEqual([c.args[0] for c in read.call_args_list], [A.url, failed.url, B.url])

    def test_searxng_reuses_explicit_endpoint_and_budget(self):
        endpoint = "http://127.0.0.1:8080"
        with patch.object(cli.native, "interactive_terminal", return_value=True), patch.object(
            ai_profiles.ProfileStore, "get", return_value=PROFILE
        ), patch.object(w, "search", side_effect=[[A], [B]]) as search, patch.object(web_search, "wikipedia") as wiki, patch(
            "builtins.input", side_effect=["1", "SEND", "SEARCH", "2", "SEND"]
        ), patch.object(r, "_read", side_effect=[w.Page(A.url, "Python", False), w.Page(B.url, "Python history", False)]), patch.object(
            s.ai_providers, "chat_response", side_effect=[response([1], QUERY), response([1, 2])]
        ), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(["web-research", "Python", "--endpoint", endpoint, "--limit", "3", "--timeout", "15", "--ai-profile", "local", "--follow-up"]), 0)
            self.assertEqual(search.call_count, 2)
            search.assert_called_with(QUERY, endpoint, limit=3, timeout=15)
            wiki.assert_not_called()
            self.assertIn("Search destination: " + ascii(endpoint), out.getvalue())

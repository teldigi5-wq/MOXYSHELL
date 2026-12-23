"""Research synthesis validates references and requires explicit sharing."""
import io
import json
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_gateway as g, ai_profiles, research_synthesis as s
from moxyshell.services import web_info as w, web_research as r, web_search

PROFILE = ai_profiles.AIProfile("local-model")
EVIDENCE = [(2, "https://example.test/one", "Python guide", False),
            (4, "https://another.test/two", "Python reference", True)]
VALID = {"claims": [{"text": "Python is documented.", "sources": [2, 4]}],
         "limitations": "Excerpts only."}


class ResearchSynthesisTests(unittest.TestCase):
    def test_strict_citation_schema(self):
        claims, limitations = s.parse(g.ChatResult(json.dumps(VALID)), {2, 4})
        self.assertEqual(claims, VALID["claims"])
        self.assertEqual(limitations, VALID["limitations"])
        self.assertEqual(s.parse(g.ChatResult('{"claims":[],"limitations":"Not enough evidence."}'), {2}), ([], "Not enough evidence."))
        for ids in ([], [1], [True], [2, 2], ["2"], [2, 99]):
            with self.subTest(ids=ids), self.assertRaises(w.WebError):
                s.parse(g.ChatResult(json.dumps({"claims": [{"text": "Claim", "sources": ids}], "limitations": ""})), {2, 4})
        for text in ("Claim [99]", "Claim https://invented.test", "Claim\nother"):
            with self.subTest(text=text), self.assertRaises(w.WebError):
                s.parse(g.ChatResult(json.dumps({"claims": [{"text": text, "sources": [2]}], "limitations": ""})), {2, 4})
        for raw in ('{"claims":[],"limitations":""}', '{"claims":[],"claims":[],"limitations":"x"}',
                    '{"claims":[],"limitations":"x","tool":"execute"}', 'not JSON'):
            with self.subTest(raw=raw), self.assertRaises(w.WebError):
                s.parse(g.ChatResult(raw), {2})
        with self.assertRaises(w.WebError):
            s.parse(g.ChatResult(json.dumps(VALID), truncated=True), {2, 4})

    def test_cancel_never_sends(self):
        for choice in ("", "send", "SEND "):
            with self.subTest(choice=choice), patch("builtins.input", return_value=choice), patch.object(
                s.ai_providers, "chat_response"
            ) as ai, redirect_stdout(io.StringIO()) as out:
                self.assertEqual(s.run("Python", EVIDENCE, PROFILE, s.options(PROFILE, 30)), 0)
                ai.assert_not_called()
                self.assertIn("No AI request sent", out.getvalue())

    def test_approved_prompt_only_contains_displayed_evidence(self):
        with patch("builtins.input", return_value="SEND"), patch.object(
            s.ai_providers, "chat_response", return_value=g.ChatResult(json.dumps(VALID))
        ) as ai, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(s.run("Python", EVIDENCE, PROFILE, s.options(PROFILE, 30)), 0)
            prompt = ai.call_args.args[2]
            self.assertIn("Python guide", prompt)
            self.assertIn("Python reference", prompt)
            self.assertNotIn("example.test", prompt)
            self.assertNotIn("another.test", prompt)
            self.assertIn(ascii(prompt), out.getvalue())
        self.assertIn("Python is documented. [2] [4]", out.getvalue())
        self.assertIn("Source [4]", out.getvalue())
        self.assertIn("not factual support", out.getvalue())

    def test_cli_optional_synthesis_and_failed_source_not_citable(self):
        results = [w.SearchResult("One", EVIDENCE[0][1], "guide"), w.SearchResult("Two", EVIDENCE[1][1], "reference")]
        answer = g.ChatResult(json.dumps({"claims": [{"text": "Claim", "sources": [2]}], "limitations": ""}))
        with patch.object(cli.native, "interactive_terminal", return_value=True), patch.object(
            ai_profiles.ProfileStore, "get", return_value=PROFILE
        ), patch.object(web_search, "wikipedia", return_value=results), patch("builtins.input", side_effect=["1,2", "SEND"]), patch.object(
            r, "_read", side_effect=[w.Page(results[0].url, "Python guide", False), w.WebError("Unavailable")]
        ), patch.object(s.ai_providers, "chat_response", return_value=answer) as ai, redirect_stdout(
            io.StringIO()
        ) as out, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(["web-research", "Python", "--ai-profile", "local"]), 1)
            ai.assert_called_once()
            self.assertIn("Retrieved 1/2", out.getvalue())
            self.assertNotIn("MOXYSHELL AI RESEARCH -", out.getvalue())
            self.assertIn("citation schema", err.getvalue())

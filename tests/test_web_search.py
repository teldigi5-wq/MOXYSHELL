import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from moxyshell import cli
from moxyshell.services import web_info as w, web_search as s


class WikipediaTests(unittest.TestCase):
    def test_fixed_endpoint_and_safe_snippet(self):
        entries = [
            {"ns": 0, "title": "Python (programming language)", "pageid": 1,
             "snippet": '<span class="searchmatch">Python</span> &amp; tools<script>bad</script>'},
            {"ns": 0, "title": "Duplicate", "pageid": 1},
            {"ns": 1, "title": "Talk", "pageid": 2},
            {"ns": 0, "title": "bad\x1b", "pageid": 3},
            {"ns": 0, "title": "Unicode café", "pageid": 4, "snippet": "safe"},
        ]
        raw = json.dumps({"query": {"search": entries}})
        with patch.object(w, "_request", return_value=("application/json", raw)) as request:
            results = s.wikipedia("Python & tools", limit=2)
        args, options = request.call_args
        self.assertEqual(args[:3], ("https", "en.wikipedia.org", 443))
        self.assertEqual(parse_qs(urlsplit(args[3]).query)["srsearch"], ["Python & tools"])
        self.assertIn("github.com/teldigi5-wq/MOXYSHELL", options["user_agent"])
        self.assertEqual(results[0].snippet, "Python & tools")
        self.assertEqual(results[0].url, "https://en.wikipedia.org/wiki/Python_%28programming_language%29")
        self.assertEqual(results[1].url, "https://en.wikipedia.org/wiki/Unicode_caf%C3%A9")

    def test_bad_envelope(self):
        for raw in ('{}', '{"error":{"code":"bad"}}', '{"query":{"search":null}}', '{"query":{},"query":{}}'):
            with self.subTest(raw=raw), patch.object(w, "_request", return_value=("application/json", raw)):
                with self.assertRaises(w.WebError):
                    s.wikipedia("Python")

    def test_empty_results_and_limits(self):
        with patch.object(w, "_request", return_value=("application/json", '{"query":{"search":[]}}')) as req:
            self.assertEqual(s.wikipedia("Python"), [])
            for limit in (0, 11, True):
                with self.assertRaises(w.WebError):
                    s.wikipedia("Python", limit=limit)
            self.assertEqual(req.call_count, 1)

    def test_provider_cli(self):
        with patch.object(s, "wikipedia", return_value=[]) as wiki, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(["web-search", "Python", "--provider", "wikipedia"]), 0)
            self.assertIn("Wikipedia", out.getvalue())
            wiki.assert_called_once_with("Python", limit=5, timeout=30)
        with patch.object(s, "wikipedia") as wiki, patch.object(w, "search") as searx, redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["web-search", "Python", "--provider", "wikipedia", "--endpoint", "https://example.test"]), 1)
            self.assertEqual(cli.main(["web-search", "Python", "--provider", "searxng"]), 1)
            wiki.assert_not_called()
            searx.assert_not_called()


    def test_default_and_legacy_endpoint_selection(self):
        with patch.object(s, "wikipedia", return_value=[]) as wiki, \
                patch.object(w, "search", return_value=[]) as searx, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(["web-search", "Python"]), 0)
            wiki.assert_called_once_with("Python", limit=5, timeout=30)
            searx.assert_not_called()
            self.assertIn("Wikipedia", output.getvalue())
            self.assertEqual(cli.main(["web-search", "Python", "--endpoint", "http://127.0.0.1:8888"]), 0)
            searx.assert_called_once_with("Python", "http://127.0.0.1:8888", limit=5, timeout=30)
            self.assertEqual(wiki.call_count, 1)

    def test_provider_failure_no_auto_fallback_or_retry(self):
        with patch.object(s, "wikipedia", side_effect=w.WebError("HTTP 429")) as wiki, \
                patch.object(w, "search") as searx, redirect_stderr(io.StringIO()) as error:
            self.assertEqual(cli.main(["web-search", "Python"]), 1)
            self.assertIn("429", error.getvalue())
            wiki.assert_called_once()
            searx.assert_not_called()

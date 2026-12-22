"""Multi-index offline search, exact FTS candidate parity and fallback."""
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import web_crawl as c, web_info as w, web_indexes as indexes, web_fts as fts


class MultiIndexTests(unittest.TestCase):
    def test_candidate_parity(self):
        pages = [{"text": text} for text in ("caf\u00e9 Python", "PYTHONISTA", "a_b OR", "a b", "Stra\u00dfe")]
        for query, expected in (("Python", {0}), ("CAF\u00c9", {0}), ("a_b OR", {2}), ("strasse", {4})):
            with self.subTest(query=query):
                actual = fts._fts_candidates(pages, c._query_terms(query, 5))
                if actual is None:
                    self.skipTest("FTS5 unavailable in this Python build")
                self.assertEqual(actual, expected)

    def test_search_all_deduplicates_and_matches_fallback(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(c.time, "sleep"):
            store = indexes.ManagedIndexes(tmp)
            for url, body in (("https://example.test/", "Python old guide"),
                              ("https://another.test/", "Python documentation"),
                              ("https://example.test/", "Python new guide")):
                with patch.object(c, "_get", side_effect=[("text/plain", "User-agent: *\nDisallow: /private\n"), ("text/plain", body)]):
                    store.build(url)
            with patch.object(c, "_get") as get:
                result = store.search_all("Python")
                with patch.object(fts, "sqlite3", None):
                    fallback = store.search_all("Python")
                get.assert_not_called()
            self.assertIn("Indexes: 3 | Unique pages: 2", result)
            self.assertIn("Python new guide", result)
            self.assertIn("Python documentation", result)
            self.assertNotIn("Python old guide", result)
            self.assertEqual(result.splitlines()[2:], fallback.splitlines()[2:])
            self.assertIn("exact Python fallback", fallback)
            with patch.object(fts, "MAX_CORPUS_BYTES", 1):
                with self.assertRaisesRegex(w.WebError, "resource budget"):
                    store.search_all("Python")
            with patch.object(indexes.Path, "home", return_value=Path(tmp)), redirect_stdout(io.StringIO()) as output:
                self.assertEqual(cli.main(["search-local", "Python", "--all"]), 0)
                self.assertIn("Unique pages: 2", output.getvalue())
            path = next((Path(tmp) / ".moxyshell" / "web-indexes").glob("*.json"))
            path.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(w.WebError, "could not be searched"):
                store.search_all("Python")

    def test_selection_flags_conflict(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            cli.main(["search-local", "Python", "--all", "--index", "index.json"])
        self.assertEqual(error.exception.code, 2)

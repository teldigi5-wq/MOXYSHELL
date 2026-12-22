"""Multi-index offline search, exact FTS candidate parity and fallback."""
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from uuid import UUID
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
            start = datetime(2026, 1, 1, tzinfo=timezone.utc)
            for offset, (url, body) in enumerate((("https://example.test/", "Python old guide"),
                              ("https://another.test/", "Python documentation"),
                              ("https://example.test/", "Python new guide"))):
                stamp = start + timedelta(seconds=offset)
                with patch.object(c, "datetime", wraps=datetime) as clock, \
                        patch.object(indexes, "datetime", wraps=datetime) as name_clock, \
                        patch.object(c, "_get", side_effect=[("text/plain", "User-agent: *\nDisallow: /private\n"), ("text/plain", body)]):
                    clock.now.return_value = name_clock.now.return_value = stamp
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

    def test_equal_clock_values_use_stable_filename_tie_break(self):
        stamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as tmp, patch.object(c.time, "sleep"), \
                patch.object(c, "datetime", wraps=datetime) as clock, \
                patch.object(indexes, "datetime", wraps=datetime) as name_clock, \
                patch.object(indexes, "uuid4", side_effect=[UUID(int=2), UUID(int=1)]):
            clock.now.return_value = name_clock.now.return_value = stamp
            store = indexes.ManagedIndexes(tmp)
            for body in ("Python tie winner", "Python other snapshot"):
                with patch.object(c, "_get", side_effect=[("text/plain", "User-agent: *\nDisallow: /private\n"), ("text/plain", body)]):
                    store.build("https://example.test/")
            scope = store._scope(create=False)
            names = store._names(scope)
            self.assertEqual(len(names), 2)
            terms = c._query_terms("Python", 5)
            result = store.search_all("Python")
            self.assertIn("Unique pages: 1", result)
            self.assertIn("Python tie winner", result)
            self.assertNotIn("Python other snapshot", result)
            self.assertEqual(result, fts.search(scope, list(reversed(names)), terms, limit=5))
            self.assertIn("Python tie winner", store.search("Python"))

    def test_selection_flags_conflict(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            cli.main(["search-local", "Python", "--all", "--index", "index.json"])
        self.assertEqual(error.exception.code, 2)

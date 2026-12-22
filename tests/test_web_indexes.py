"""Simple commands, explicitly local index storage and bounded discovery."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import web_crawl as c, web_info as w, web_indexes as indexes
from moxyshell.services.ai_gateway import AIError

ROOT = "https://example.test/"
ROBOTS = ("text/plain", "User-agent: *\nDisallow: /private\n")


class ManagedIndexTests(unittest.TestCase):
    def test_simple_cli_build_and_offline_search(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(indexes.Path, "home", return_value=Path(tmp)), \
                patch.object(c.time, "sleep"), redirect_stdout(io.StringIO()) as output:
            with patch.object(c, "_get", side_effect=[ROBOTS, ("text/plain", "Python documentation")]) as get:
                self.assertEqual(cli.main(["web-crawl", "example.test"]), 0)
                self.assertEqual([call.args[0] for call in get.call_args_list],
                                 [ROOT + "robots.txt", ROOT])
            with patch.object(c, "_get") as get:
                self.assertEqual(cli.main(["search-local", "Python"]), 0)
                get.assert_not_called()
            self.assertIn("Managed index:", output.getvalue())
            self.assertIn("Python documentation", output.getvalue())
            paths = list((Path(tmp) / ".moxyshell" / "web-indexes").glob("*.json"))
            self.assertEqual(len(paths), 1)
            self.assertTrue(indexes._NAME.fullmatch(paths[0].name))

    def test_missing_local_index_never_creates_directory(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(indexes.Path, "home", return_value=Path(tmp)), \
                patch.object(c, "_get") as get, redirect_stderr(io.StringIO()) as error:
            self.assertEqual(cli.main(["search-local", "Python"]), 1)
            self.assertIn("web-crawl", error.getvalue())
            self.assertFalse((Path(tmp) / ".moxyshell").exists())
            get.assert_not_called()

    def test_unique_indexes_newest_selection_and_explicit_old_file(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as tmp, patch.object(c.time, "sleep"), \
                patch.object(indexes, "datetime", wraps=datetime) as clock:
            clock.now.side_effect = (start, start + timedelta(seconds=1))
            store = indexes.ManagedIndexes(tmp)
            with patch.object(c, "_get", side_effect=[ROBOTS, ("text/plain", "Python old guide")]):
                store.build(ROOT)
            directory = Path(tmp) / ".moxyshell" / "web-indexes"
            first = next(directory.glob("*.json"))
            original = first.read_bytes()
            with patch.object(c, "_get", side_effect=[ROBOTS, ("text/plain", "Python new guide")]):
                store.build(ROOT)
            self.assertEqual(len(list(directory.glob("*.json"))), 2)
            self.assertEqual(first.read_bytes(), original)
            self.assertIn("Python new guide", store.search("Python"))
            self.assertIn("Python old guide", c.search(first, "Python"))

    def test_ignores_unmanaged_index_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = indexes.ManagedIndexes(tmp)
            scope = store._scope(create=True)
            (scope.directory / "unrelated.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(w.WebError, "No managed web index"):
                store.search("Python")

    def test_managed_storage_cap_no_automatic_deletion_or_network(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(c.time, "sleep"):
            store = indexes.ManagedIndexes(tmp)
            with patch.object(c, "_get", side_effect=[ROBOTS, ("text/plain", "Python")]):
                store.build(ROOT)
            with patch.object(indexes, "MAX_MANAGED_INDEXES", 1), patch.object(c, "_get") as get:
                with self.assertRaisesRegex(w.WebError, "storage is full"):
                    store.build(ROOT)
                get.assert_not_called()
            self.assertIn("Python", store.search("Python"))

    def test_directory_collision_refuses_before_crawl(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".moxyshell"
            path.write_text("untouched", encoding="utf-8")
            with patch.object(c, "_get") as get, self.assertRaises(AIError):
                indexes.ManagedIndexes(tmp).build(ROOT)
            self.assertEqual(path.read_text(encoding="utf-8"), "untouched")
            get.assert_not_called()

    def test_discovery_cap_and_no_unbounded_directory_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = indexes.ManagedIndexes(tmp)
            scope = store._scope(create=True)
            for name in ("a.txt", "b.txt"):
                (scope.directory / name).write_text("", encoding="utf-8")
            with patch.object(indexes, "MAX_DIRECTORY_ENTRIES", 1), self.assertRaisesRegex(w.WebError, "too many entries"):
                store.search("Python")

    def test_bare_host_and_invalid_input(self):
        self.assertEqual(c.cli_url("example.test/path"), ROOT+"path")
        for value in ("localhost", "http://example.test/", "//example.test/", "example.test/?secret=1", "user@example.test"):
            with self.subTest(value=value), self.assertRaises(w.WebError):
                c.cli_url(value)

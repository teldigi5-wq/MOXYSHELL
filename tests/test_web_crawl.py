import io
import json
import socket
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import web_crawl as c, web_info as w

ROOT = "https://example.test"
ROBOTS = ("text/plain", "User-agent: *\nDisallow: /private\n")


class CrawlTests(unittest.TestCase):
    def test_same_origin_bounded_no_ai(self):
        html = '<p>Python tutorial</p><a href="/next">next</a><a href="/private">private</a><a href="/next#x">dup</a><a href="https://external.test">external</a><a href="/?secret=1">query</a><a rel="nofollow" href="/skip">skip</a><script><a href="/hidden">hidden</a></script>'
        with patch.object(c, "_get", side_effect=[ROBOTS, ("text/html", html), ("text/plain", "Python networking")]) as get, patch.object(c.time, "sleep"):
            data, counts = c.crawl(ROOT, max_pages=5)
        self.assertEqual(counts, (2, 0, 1))
        self.assertEqual([p["url"] for p in data["pages"]], [ROOT+"/", ROOT+"/next"])
        self.assertEqual([call.args[0] for call in get.call_args_list], [ROOT+"/robots.txt", ROOT+"/", ROOT+"/next"])

    def test_page_budget_and_depth(self):
        with patch.object(c, "_get", side_effect=[ROBOTS, ("text/html", '<a href="/next">next</a>')]) as get, patch.object(c.time, "sleep"):
            data, counts = c.crawl(ROOT, max_pages=1, depth=2)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(counts[0], 1)

    def test_reject_complex_or_unavailable_robots(self):
        for rules in ("User-agent: *\nDisallow: /*.zip", "User-agent: *\nCrawl-delay: 2", "User-agent: *\nDisallow: /"):
            with self.subTest(rules=rules), patch.object(c, "_get", return_value=("text/plain", rules)) as get:
                with self.assertRaises(w.WebError):
                    c.crawl(ROOT)
                self.assertEqual(get.call_count, 1)
        with patch.object(c, "_get", side_effect=w.WebError("HTTP 404")) as get:
            with self.assertRaises(w.WebError):
                c.crawl(ROOT)
            self.assertEqual(get.call_count, 1)

    def test_unrelated_agents_do_not_block_generic_crawl(self):
        # Regression: unrelated crawler groups disallow the root.
        policy = ("User-agent: OtherCrawler\nUser-agent: AnotherCrawler\nDisallow: /\n"
                  "User-agent: *\nDisallow: /private\n")
        with patch.object(c, "_get", side_effect=[("text/plain", policy), ("text/plain", "Python")]) as get, patch.object(c.time, "sleep"):
            data, counts = c.crawl(ROOT)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(len(data["pages"]), 1)
        self.assertEqual(counts, (1, 0, 0))

    def test_matching_groups_combined_and_wildcard_fallback(self):
        policy = ("User-agent: *\nDisallow: /\n"
                  "User-agent: MOXYSHELL\nDisallow: /one\n"
                  "User-agent: moxyshell\nDisallow: /two\n"
                  "User-agent: Other\nDisallow: /*.zip\nCrawl-delay: 5\n")
        with patch.object(c, "_get", return_value=("text/plain", policy)):
            allowed = c._robots(ROOT, 10)
        self.assertTrue(allowed(ROOT + "/"))
        self.assertFalse(allowed(ROOT + "/one"))
        self.assertFalse(allowed(ROOT + "/two"))

    def test_seed_denied_no_index_and_clear_missing_index_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.json"
            policy = ("text/plain", "User-agent: *\nDisallow: /\n")
            with patch.object(c, "_get", return_value=policy) as get:
                with self.assertRaisesRegex(w.WebError, "seed is disallowed"):
                    c.build(ROOT, path)
                self.assertEqual(get.call_count, 1)
            self.assertFalse(path.exists())
            with self.assertRaisesRegex(w.WebError, "does not exist"):
                c.search(path, "python")

    def test_relevant_complex_rules_fail_closed(self):
        for rule in ("Disallow: /*.zip", "Crawl-delay: 2", "Disallow: /%61", "Disallow: bad"):
            with self.subTest(rule=rule), patch.object(c, "_get", return_value=("text/plain", "User-agent: MoxyShell\n" + rule)):
                with self.assertRaises(w.WebError):
                    c._robots(ROOT, 10)

    def test_unsafe_network_resolution(self):
        for ip in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "224.0.0.1", "100.64.0.1"):
            records = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443)),
                       (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))]
            with patch.object(c.socket, "getaddrinfo", return_value=records), patch.object(c.socket, "create_connection") as connect:
                with self.assertRaises(w.WebError):
                    c._public_connect(("example.test", 443), 5)
                connect.assert_not_called()

    def test_connect_pinned_numeric_address(self):
        with patch.object(c.socket, "getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))]), patch.object(c.socket, "create_connection") as connect:
            self.assertIs(c._public_connect(("example.test", 443), 5), connect.return_value)
            args = connect.call_args.args
            self.assertEqual(args[0], ("8.8.8.8", 443))
            self.assertGreater(args[1], 0)
            self.assertLessEqual(args[1], 5)
            self.assertIsNone(args[2])
            self.assertEqual(connect.call_count, 1)

    def test_validated_address_fallback_and_shared_budget(self):
        records = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))
                   for ip in ("8.8.8.8", "1.1.1.1")]
        with patch.object(c.socket, "getaddrinfo", return_value=records), \
                patch.object(c.socket, "create_connection", side_effect=[TimeoutError(), "connected"]) as connect, \
                patch.object(c.time, "monotonic", side_effect=[0, 0, 2]):
            self.assertEqual(c._public_connect(("example.test", 443), 5), "connected")
            self.assertEqual([call.args for call in connect.call_args_list],
                             [(("8.8.8.8", 443), 2.5, None), (("1.1.1.1", 443), 3.0, None)])

    def test_failed_page_report_and_index_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.json"
            html = '<p>Python resource</p><a href="/bad">Broken</a>'
            with patch.object(c, "_get", side_effect=[ROBOTS, ("text/html", html),
                              w.WebError("HTTP 404")]), patch.object(c.time, "sleep"):
                result = c.build(ROOT, path)
            self.assertIn("failed 1", result)
            self.assertIn(ROOT + "/bad", result)
            self.assertIn("HTTP 404", result)
            self.assertIn("Python resource", c.search(path, "Python"))

    def test_navigation_still_available_for_link_discovery(self):
        html = '<nav><a href="/docs">Documentation</a></nav><main>Python</main>'
        with patch.object(c, "_get", side_effect=[ROBOTS, ("text/html", html),
                          ("text/plain", "Python documentation")]), patch.object(c.time, "sleep"):
            data, counts = c.crawl(ROOT)
        self.assertEqual(data["pages"][0]["text"], "Python")
        self.assertEqual(data["pages"][1]["url"], ROOT + "/docs")

    def test_redirect_uses_final_source_and_relative_links(self):
        html = '<main>Python docs <a href="guide">Guide</a></main>'
        with patch.object(c, "_get", side_effect=[ROBOTS, w.WebRedirect(301, "/docs/"),
                          ("text/html", html), ("text/plain", "Python documentation")]) as get, \
                patch.object(c.time, "sleep") as pause:
            data, counts = c.crawl(ROOT)
        self.assertEqual(counts, (2, 0, 0))
        self.assertEqual([p["url"] for p in data["pages"]], [ROOT+"/docs/", ROOT+"/docs/guide"])
        self.assertEqual([call.args[0] for call in get.call_args_list],
                         [ROOT+"/robots.txt", ROOT+"/", ROOT+"/docs/", ROOT+"/docs/guide"])
        self.assertEqual(pause.call_count, 3)
        self.assertFalse(get.call_args_list[0].kwargs.get("report_redirect", False))
        self.assertTrue(all(call.kwargs["report_redirect"] for call in get.call_args_list[1:]))

    def test_redirect_refuses_unsafe_or_disallowed_destinations_without_request(self):
        targets = ("http://example.test/next", "https://other.test/next", "//example.test/next",
                   "https://example.test:8443/next", "https://user@example.test/next",
                   "https://127.0.0.1/", "/private", "/a/../next", "/%2e/next", "/next?q=x",
                   "/next#fragment", "/bad\\path", "/bad path", "https:next", "/bad\x1b")
        for location in targets:
            with self.subTest(location=location), patch.object(c, "_get", side_effect=[
                    ROBOTS, w.WebRedirect(301, location)]) as get, patch.object(c.time, "sleep"):
                with self.assertRaises(w.WebError):
                    c.crawl(ROOT)
                self.assertEqual(get.call_count, 2)

    def test_redirect_loop_and_hop_limit(self):
        cases = (([w.WebRedirect(301, "/one"), w.WebRedirect(302, "/")], "loop", 3),
                 ([w.WebRedirect(302, f"/hop{i}") for i in range(c.MAX_REDIRECTS + 1)],
                  "hop limit", c.MAX_REDIRECTS + 2))
        for redirects, message, count in cases:
            with self.subTest(message=message), patch.object(c, "_get", side_effect=[ROBOTS] + redirects) as get, \
                    patch.object(c.time, "sleep"):
                with self.assertRaisesRegex(w.WebError, message):
                    c.crawl(ROOT)
                self.assertEqual(get.call_count, count)

    def test_redirect_time_budget_refuses_before_second_request(self):
        with patch.object(c, "_get", side_effect=w.WebRedirect(301, "/next")) as get, \
                patch.object(c.time, "monotonic", side_effect=[0, 4]), patch.object(c.time, "sleep") as pause:
            with self.assertRaisesRegex(w.WebError, "time budget"):
                c._fetch_page(ROOT+"/", ROOT, lambda _: True, 5)
            self.assertEqual(get.call_count, 1)
            pause.assert_not_called()

    def test_redirect_uses_remaining_timeout_after_delay(self):
        with patch.object(c, "_get", side_effect=[w.WebRedirect(302, "/next"),
                          ("text/plain", "docs")]) as get, \
                patch.object(c.time, "monotonic", side_effect=[0, 1, 2]), patch.object(c.time, "sleep"):
            self.assertEqual(c._fetch_page(ROOT+"/", ROOT, lambda _: True, 5),
                             (ROOT+"/next", "text/plain", "docs"))
        self.assertEqual([call.args[1] for call in get.call_args_list], [5, 3])

    def test_redirect_deduplicates_final_source_and_preserves_partial_index(self):
        html = '<main>Python <a href="/alias">alias</a><a href="/docs">docs</a><a href="/bad">bad</a></main>'
        responses = [ROBOTS, ("text/html", html), w.WebRedirect(301, "/docs"),
                     ("text/plain", "Python documentation"), w.WebRedirect(301, "https://other.test/")]
        diagnostics = []
        with patch.object(c, "_get", side_effect=responses) as get, patch.object(c.time, "sleep"):
            data, counts = c.crawl(ROOT, diagnostics=diagnostics)
        self.assertEqual(counts, (3, 1, 0))
        self.assertEqual([p["url"] for p in data["pages"]], [ROOT+"/", ROOT+"/docs"])
        self.assertEqual(get.call_count, 5)
        self.assertEqual(diagnostics[0][0], ROOT+"/bad")
        self.assertIn("outside", diagnostics[0][1])

    def test_robots_redirect_remains_fail_closed(self):
        with patch.object(c, "_get", side_effect=w.WebError("HTTP 301; redirects are not followed")) as get:
            with self.assertRaises(w.WebError):
                c.crawl(ROOT)
            get.assert_called_once_with(ROOT+"/robots.txt", 15, "text/plain")

    def test_invalid_seeds(self):
        with patch.object(c, "_get") as get:
            for url in ("http://example.test", ROOT+"?secret=1", ROOT+":444/", ROOT+"/%2e", ROOT+"/../x", ROOT+"/#a"):
                with self.subTest(url=url), self.assertRaises(w.WebError):
                    c.crawl(url)
            get.assert_not_called()

    def test_build_and_offline_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"demo.json"
            with patch.object(c, "_get", side_effect=[ROBOTS, ("text/plain", "Python virtual environments")]), patch.object(c.time, "sleep"):
                self.assertIn("Indexed 1 pages", c.build(ROOT, path))
            before = path.read_bytes()
            with patch.object(c, "_get") as get:
                self.assertIn("Python virtual environments", c.search(path, "python"))
                self.assertIn("No matching pages", c.search(path, "unmatched"))
                with self.assertRaises(w.WebError):
                    c.build(ROOT, path)
                get.assert_not_called()
            self.assertEqual(path.read_bytes(), before)

    def test_invalid_index_and_safe_display(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"demo.json"
            for data in ({"schema_version": True, "pages": []},
                         {"schema_version": 1, "pages": [{"url": ROOT, "text": "x"*6001, "truncated": False}]},
                         {"schema_version": 1, "pages": [{"url": "file:///etc/passwd", "text": "python", "truncated": False}]}):
                data["retrieved_utc"] = "2026-01-01T00:00:00+00:00"
                path.write_text(json.dumps(data), encoding="utf8")
                with self.assertRaises(w.WebError):
                    c.search(path, "python")
            path.write_text(json.dumps({"schema_version": 1, "retrieved_utc": "2026-01-01T00:00:00+00:00", "pages": [{"url": ROOT, "text": "python\x1b", "truncated": False}]}), encoding="utf8")
            self.assertNotIn("\x1b", c.search(path, "python"))

    def test_local_ranking_prefers_coverage_and_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.json"
            pages = [
                {"url": ROOT+"/a", "text": "Python " * 90, "truncated": False},
                {"url": ROOT+"/b", "text": "Python\n" + "navigation " * 100
                 + "Python documentation explains virtual environments.", "truncated": False},
                {"url": ROOT+"/c", "text": "Pythons are snakes", "truncated": False},
            ]
            path.write_text(json.dumps({"schema_version": 1, "retrieved_utc": "2026-01-01T00:00:00+00:00", "pages": pages}), encoding="utf8")
            result = c.search(path, "python documentation")
            self.assertLess(result.index(ROOT+"/b"), result.index(ROOT+"/a"))
            self.assertIn("Python documentation explains virtual environments.", result)
            self.assertIn("2/2 query terms", result)
            self.assertNotIn(ROOT+"/c", result)

    def test_cli_dispatch(self):
        with patch.object(c, "build", return_value="ok") as build, redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["web-crawl", ROOT, "--output", "demo.json"]), 0)
            build.assert_called_once_with(ROOT, "demo.json", max_pages=5, depth=1, timeout=15)
        with patch.object(c, "search", side_effect=w.WebError("bad")), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["search-local", "python", "--index", "demo.json"]), 1)

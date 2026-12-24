"""Update discovery stays bounded and read-only, even with hostile metadata."""
import http.client
import io
import json
import time
import unittest
from contextlib import redirect_stdout, redirect_stderr
from email.message import Message
from unittest.mock import patch, MagicMock

from moxyshell import cli
from moxyshell.services import update_check as updates


def release(version, *, draft=False, preview=False, assets=None):
    return {"tag_name": "v" + version, "draft": draft, "prerelease": preview,
            "assets": [] if assets is None else assets}


class Response:
    def __init__(self, body, status=200, headers=(), chunked=False):
        self.status = status
        self.chunked = chunked
        self.body = io.BytesIO(body)
        self.headers = Message()
        for name, value in headers:
            self.headers[name] = value

    def read1(self, count):
        return self.body.read(count)


class UpdateCheckTests(unittest.TestCase):
    def test_version_ordering_numeric_and_precedence(self):
        versions = ["0.1.9", "0.1.10", "0.2.0a1", "0.2.0b1", "0.2.0b10",
                    "0.2.0rc1", "0.2.0", "1.0.0"]
        self.assertEqual(sorted(reversed(versions), key=updates.version_key), versions)
        for invalid in ("v1.0.0", "01.2.3", "1.0", "1.0.0b01", "1.0.0+local", "1.0.0\n",
                        "1.0.0/evil", "1234567890.0.0"):
            with self.subTest(invalid=invalid), self.assertRaises(updates.UpdateError):
                updates.version_key(invalid)

    def test_default_excludes_drafts_and_previews(self):
        data = [release("0.1.9"), release("0.1.10"), release("0.2.0b1"),
                release("1.0.0", draft=True), release("0.9.0", preview=True)]
        self.assertEqual(updates.select_release(data).version, "0.1.10")
        self.assertEqual(updates.select_release(data, include_prerelease=True).version, "0.9.0")

    def test_preview_tag_without_preview_flag_is_still_excluded(self):
        self.assertIsNone(updates.select_release([release("0.2.0rc1")]))
        self.assertTrue(updates.select_release([release("0.2.0rc1")], include_prerelease=True).prerelease)

    def test_invalid_tag_is_never_rendered_or_opened(self):
        data = [release("1.0.0\x1b[31m"), release("1.0.0/redirect"), release("0.1.0")]
        self.assertEqual(updates.select_release(data).version, "0.1.0")

    def test_no_eligible_release(self):
        self.assertIsNone(updates.select_release([]))
        self.assertIn("No eligible published release", updates.render(None))

    def test_release_list_shape_and_duplicates(self):
        for data in ({}, [None], [{"draft": "false"}], [release("1.0.0")] * 2,
                     [release("0.1.0")] * 31):
            with self.subTest(data=str(data)[:40]), self.assertRaises(updates.UpdateError):
                updates.select_release(data)

    def test_asset_digest_and_fixed_link(self):
        name = "moxyshell-0.2.0-py3-none-any.whl"
        digest = "a" * 64
        asset = {"name": name, "state": "uploaded", "digest": "sha256:" + digest,
                 "browser_download_url": "https://untrusted.example/unsafe"}
        record = release("0.2.0", assets=[asset])
        record["html_url"] = "https://untrusted.example"
        record["body"] = "untrusted terminal content"
        selected = updates.select_release([record])
        self.assertEqual(selected.sha256, digest)
        output = updates.render(selected, current="0.1.0")
        self.assertIn(name, output)
        self.assertIn(digest, output)
        self.assertIn(updates.RELEASES + "/tag/v0.2.0", output)
        self.assertNotIn("untrusted", output)
        self.assertIn("Newer published release available", output)
        self.assertIn("not independently authenticated", output)

    def test_missing_digest_is_not_a_verified_wheel(self):
        asset = {"name": "moxyshell-1.0.0-py3-none-any.whl", "state": "uploaded"}
        selected = updates.select_release([release("1.0.0", assets=[asset])])
        self.assertIsNone(selected.sha256)
        self.assertIn("not available", updates.render(selected))

    def test_unuploaded_and_unrelated_assets_ignored(self):
        selected = updates.select_release([release("1.0.0", assets=[
            {"name": "moxyshell-1.0.0-py3-none-any.whl", "state": "new"},
            {"name": "different.whl", "state": "uploaded"}
        ])])
        self.assertIsNone(selected.wheel)

    def test_malformed_or_duplicate_matching_digest_rejected(self):
        asset = {"name": "moxyshell-1.0.0-py3-none-any.whl", "state": "uploaded", "digest": "sha256:bad"}
        with self.assertRaisesRegex(updates.UpdateError, "digest"):
            updates.select_release([release("1.0.0", assets=[asset])])
        with self.assertRaisesRegex(updates.UpdateError, "Ambiguous"):
            updates.select_release([release("1.0.0", assets=[asset, asset])])

    def test_current_and_development_ahead_messages(self):
        selected = updates.select_release([release("0.1.0")])
        self.assertIn("matches", updates.render(selected, current="0.1.0"))
        self.assertIn("Running version is newer", updates.render(selected, current="0.2.0b1"))

    def test_bounded_response(self):
        deadline = time.monotonic() + 10
        self.assertEqual(updates._read_response(Response(b"[]", headers=[("Content-Length", "2")]), deadline), [])
        for response in (Response(b"[]", status=302), Response(b"[]", status=429),
                         Response(b"[]", headers=[("Content-Length", "3")]),
                         Response(b"[]", headers=[("Content-Length", "2"), ("Content-Length", "2")]),
                         Response(b"[]", headers=[("Content-Encoding", "gzip")]),
                         Response(b"[]", headers=[("Transfer-Encoding", "chunked")]),
                         Response(b'{"x":1,"x":2}'), Response(b"not-json"), Response(b"\xff")):
            with self.subTest(status=response.status), self.assertRaises(updates.UpdateError):
                updates._read_response(response, deadline)
        with patch.object(updates, "MAX_BYTES", 2):
            for response in (Response(b"[ ]"), Response(b"[]", headers=[("Content-Length", "3")])):
                with self.assertRaisesRegex(updates.UpdateError, "size limit"):
                    updates._read_response(response, deadline)
        with self.assertRaisesRegex(updates.UpdateError, "time budget"):
            updates._read_response(Response(b"[]"), time.monotonic()-1)

    def test_fetch_fixed_destination_no_credentials_or_redirects(self):
        connection = MagicMock()
        response = Response(b"[]")
        connection.getresponse.return_value.__enter__.return_value = response
        with patch.object(updates.http.client, "HTTPSConnection", return_value=connection) as connect:
            self.assertEqual(updates.fetch_releases(), [])
        connect.assert_called_once_with(updates.HOST, 443, timeout=updates.TIMEOUT)
        method, target = connection.request.call_args.args
        self.assertEqual((method, target), ("GET", updates.TARGET))
        headers = connection.request.call_args.kwargs["headers"]
        self.assertNotIn("Authorization", headers)
        self.assertNotIn("Cookie", headers)
        connection.close.assert_called_once()

    def test_network_error_is_safe(self):
        connection = MagicMock()
        connection.request.side_effect = OSError("sensitive detail")
        with patch.object(updates.http.client, "HTTPSConnection", return_value=connection):
            with self.assertRaisesRegex(updates.UpdateError, "Could not contact") as err:
                updates.fetch_releases()
        self.assertNotIn("sensitive detail", str(err.exception))
        connection.close.assert_called_once()

    def test_cli_only_contacts_when_explicit(self):
        with patch.object(updates, "fetch_releases", return_value=[release("0.1.0")]) as fetch:
            with redirect_stdout(io.StringIO()):
                for args in (["--version"], ["--help"], ["check-updates", "--help"]):
                    with self.assertRaises(SystemExit):
                        cli.main(args)
                fetch.assert_not_called()
                self.assertEqual(cli.main(["check-updates"]), 0)
                self.assertEqual(cli.main(["check-updates", "--include-prerelease"]), 0)
            self.assertEqual(fetch.call_count, 2)

    def test_cli_failure_returns_nonzero(self):
        with patch.object(updates, "fetch_releases", side_effect=updates.UpdateError("Unavailable")), redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(["check-updates"]), 1)
            self.assertIn("Unavailable", err.getvalue())


if __name__ == "__main__":
    unittest.main()

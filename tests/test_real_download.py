"""Offline transport fixtures exercise real local staging and publication."""
import hashlib
import http.client
import io
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from email.message import Message
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import real_download as d

URL = "https://example.test/files/data.txt?version=1"
DATA = b"example payload\n"
DIGEST = hashlib.sha256(DATA).hexdigest()


class Response(io.BytesIO):
    def __init__(self, data=DATA, headers=None, status=200):
        super().__init__(data)
        self.status = status
        self.headers = Message()
        for key, value in ([("Content-Length", str(len(data)))] if headers is None else headers):
            self.headers[key] = value
        self.chunked = self.headers.get("Transfer-Encoding", "").lower() == "chunked"


class DownloadTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.output = self.root / "download.txt"

    def transfer(self, response=None, **options):
        if response is None:
            response = Response()
        with patch.object(d.http.client, "HTTPSConnection") as factory:
            conn = factory.return_value
            conn.getresponse.return_value = response
            result = d.retrieve(URL, self.output, **options)
            factory.assert_called_once_with("example.test", 443, timeout=30)
            args, kwargs = conn.request.call_args
            self.assertEqual(args, ("GET", "/files/data.txt?version=1"))
            self.assertEqual(kwargs["headers"]["Accept-Encoding"], "identity")
            self.assertNotIn("Authorization", kwargs["headers"])
            conn.close.assert_called_once()
            return result

    def assert_no_file(self):
        self.assertEqual(list(self.root.iterdir()), [])

    def test_success_binary_exact_hash_and_progress(self):
        updates = []
        result = self.transfer(sha256=DIGEST.upper(), progress=lambda *args: updates.append(args))
        self.assertEqual(self.output.read_bytes(), DATA)
        self.assertEqual(result.sha256, DIGEST)
        self.assertEqual(result.size, len(DATA))
        self.assertEqual(updates[-1][:2], (len(DATA), len(DATA)))
        self.assertEqual(list(self.root.iterdir()), [self.output])

    def test_binary_without_expected_hash(self):
        data = bytes(range(256)) * 300
        result = self.transfer(Response(data))
        self.assertEqual(result.sha256, hashlib.sha256(data).hexdigest())
        self.assertEqual(self.output.read_bytes(), data)

    def test_empty_response(self):
        self.assertEqual(self.transfer(Response(b"")).size, 0)
        self.assertEqual(self.output.read_bytes(), b"")

    def test_chunked_body(self):
        self.transfer(Response(headers=[("Transfer-Encoding", "chunked")]))
        self.assertEqual(self.output.read_bytes(), DATA)

    def test_eof_delimited_with_expected_hash(self):
        self.transfer(Response(headers=[]), sha256=DIGEST)
        self.assertEqual(self.output.read_bytes(), DATA)

    def test_unframed_without_hash_rejected(self):
        with self.assertRaisesRegex(d.DownloadError, "Unframed"):
            self.transfer(Response(headers=[]))
        self.assert_no_file()

    def test_hash_mismatch(self):
        with self.assertRaisesRegex(d.DownloadError, "SHA-256 mismatch"):
            self.transfer(sha256="0" * 64)
        self.assert_no_file()

    def test_short_response(self):
        with self.assertRaisesRegex(d.DownloadError, "Incomplete"):
            self.transfer(Response(headers=[("Content-Length", "100")]))
        self.assert_no_file()

    def test_declared_oversize_and_unknown_oversize(self):
        for response in (Response(headers=[("Content-Length", str(d.MIB + 1))]),
                         Response(b"x" * (d.MIB + 1), headers=[("Transfer-Encoding", "chunked")])):
            with self.subTest(response=response), self.assertRaisesRegex(d.DownloadError, "exceeds"):
                self.transfer(response, max_mib=1)
            self.assert_no_file()

    def test_invalid_response_headers(self):
        for headers in (
            [("Content-Length", "1"), ("Content-Length", "1")],
            [("Content-Length", "-1")],
            [("Content-Length", "1, 1")],
            [("Transfer-Encoding", "chunked"), ("Content-Length", "1")],
            [("Transfer-Encoding", "gzip")],
            [("Content-Encoding", "gzip")],
        ):
            with self.subTest(headers=headers), self.assertRaises(d.DownloadError):
                self.transfer(Response(headers=headers))
            self.assert_no_file()

    def test_redirect_partial_and_error_status(self):
        for status in (206, 301, 302, 307, 404, 500):
            with self.subTest(status=status), self.assertRaisesRegex(d.DownloadError, "only 200"):
                self.transfer(Response(status=status))
            self.assert_no_file()

    def test_invalid_inputs_before_network(self):
        with patch.object(d.http.client, "HTTPSConnection") as factory:
            for url in ("http://example.test/", "file:///tmp/file", "https://user:pass@example.test",
                        "https://example.test/#", "https://example.test/\n", "https://example.test:0/",
                        "https://example.test//bad", "https://example.test:99999/"):
                with self.subTest(url=url), self.assertRaises(d.DownloadError):
                    d.retrieve(url, self.output)
            for options in ({"sha256": "bad"}, {"max_mib": 0}, {"max_mib": 513},
                            {"deadline": float("nan")}, {"timeout": 121}):
                with self.subTest(options=options), self.assertRaises(d.DownloadError):
                    d.retrieve(URL, self.output, **options)
            for path in (self.root / "CON.txt", self.root / "missing" / "data.txt",
                         self.root / "name with spaces.txt"):
                with self.subTest(path=path), self.assertRaises(d.DownloadError):
                    d.retrieve(URL, path)
            factory.assert_not_called()
        self.assert_no_file()

    def test_existing_file_never_fetches(self):
        self.output.write_bytes(b"original")
        with patch.object(d.http.client, "HTTPSConnection") as factory, self.assertRaises(d.DownloadError):
            d.retrieve(URL, self.output)
        factory.assert_not_called()
        self.assertEqual(self.output.read_bytes(), b"original")

    def test_racing_destination_never_replaced(self):
        def progress(*args):
            self.output.write_bytes(b"other writer")
        with self.assertRaisesRegex(d.DownloadError, "already exists"):
            self.transfer(progress=progress)
        self.assertEqual(self.output.read_bytes(), b"other writer")
        self.assertEqual(list(self.root.iterdir()), [self.output])

    def test_no_hard_link_fallback(self):
        with patch.object(d.os, "link", side_effect=OSError), self.assertRaisesRegex(d.DownloadError, "hard links"):
            self.transfer()
        self.assert_no_file()

    def test_cancelled_mid_transfer(self):
        def interrupt(*args):
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.transfer(progress=interrupt)
        self.assert_no_file()

    def test_socket_failure(self):
        class Broken(Response):
            def read1(self, n):
                raise http.client.IncompleteRead(b"partial")
        with self.assertRaises(d.DownloadError):
            self.transfer(Broken())
        self.assert_no_file()

    def test_time_budget(self):
        with patch.object(d.time, "monotonic", side_effect=[0, 0, 301]):
            with self.assertRaisesRegex(d.DownloadError, "deadline"):
                self.transfer()
        self.assert_no_file()

    def test_cli_success_and_failure(self):
        with patch.object(d.http.client, "HTTPSConnection") as factory:
            factory.return_value.getresponse.return_value = Response()
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(["download", URL, "--output", str(self.output),
                                          "--sha256", DIGEST]), 0)
            self.assertIn("Expected checksum matched", out.getvalue())
            with redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(["download", URL, "--output", str(self.output)]), 1)
            factory.assert_called_once()

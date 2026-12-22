import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from moxyshell.core.shell import MoxyShell
from moxyshell.services.state import StateStore


class StateJsonLimitsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = StateStore(Path(temp.name) / "state.json")
        self.shell = MoxyShell()

    def put(self, data):
        self.store.path.write_bytes(json.dumps(data).encode("utf-8"))

    def assert_rejected_unchanged(self, data):
        self.put(data)
        before = self.store.capture(self.shell)
        with self.assertRaises(ValueError):
            self.store.load(self.shell)
        after = self.store.capture(self.shell)
        self.assertEqual(before["filesystem"], after["filesystem"])
        self.assertEqual(before["session"], after["session"])

    def test_excessive_depth_rejected_before_decoder(self):
        n = self.store.MAX_JSON_DEPTH + 1
        self.store.path.write_bytes(b"[" * n + b"0" + b"]" * n)
        with patch("moxyshell.services.state.json.loads") as decoder:
            with self.assertRaisesRegex(ValueError, "JSON depth"):
                self.store.read()
            decoder.assert_not_called()

    def test_dense_array_rejected_before_decoder(self):
        n = self.store.MAX_JSON_STRUCTURE
        self.store.path.write_bytes(b"[" + b"0," * n + b"0]")
        with patch("moxyshell.services.state.json.loads") as decoder:
            with self.assertRaisesRegex(ValueError, "JSON structure"):
                self.store.read()
            decoder.assert_not_called()

    def test_dense_object_rejected_before_decoder(self):
        self.store.path.write_bytes(b"{" + b'"a":0,' * self.store.MAX_JSON_STRUCTURE + b'"z":0}')
        with patch("moxyshell.services.state.json.loads") as decoder:
            with self.assertRaisesRegex(ValueError, "JSON structure"):
                self.store.read()
            decoder.assert_not_called()

    def test_structure_inside_strings_does_not_count(self):
        payload = ('"\\\\[]{}:, \u2603 ' * (self.store.MAX_JSON_STRUCTURE // 4))
        self.shell.fs.write_file("/notes.txt", payload)
        self.store.save(self.shell)
        restored = MoxyShell()
        self.store.load(restored)
        self.assertEqual(restored.fs.read_file("/notes.txt"), payload)

    def test_even_odd_backslash_parity(self):
        for n in range(1, 9):
            with self.subTest(n=n):
                raw = json.dumps({"key": "\\" * n + '"' + "[" * 150}).encode()
                self.store._check_json_structure(raw)
                # An even run of JSON backslashes leaves closing quote active.
                raw = json.dumps("\\" * n).encode() + b"," + b"[" * 150
                with self.assertRaisesRegex(ValueError, "JSON depth"):
                    self.store._check_json_structure(raw)

    def test_maximum_valid_depth_roundtrip(self):
        path = "/" + "/".join(["deep"] * self.store.MAX_DEPTH)
        self.shell.fs.mkdir(path, parents=True)
        self.store.save(self.shell)
        restored = MoxyShell()
        self.store.load(restored)
        self.assertTrue(restored.fs.is_directory(path))

    def test_structural_budget_covers_full_node_and_alias_counts(self):
        data = self.store.capture(self.shell)
        root = data["filesystem"]
        directory = {"name": "", "type": "directory", "children": [],
                     "created_at": root["created_at"], "modified_at": root["modified_at"]}
        root["children"] = [
            dict(directory, name=f"d{i}") for i in range(self.store.MAX_NODES - 1)
        ]
        data["session"]["aliases"] = {
            f"a{i}": "ls" for i in range(self.store.MAX_ALIASES)
        }
        self.put(data)
        self.store.load(self.shell)
        self.assertEqual(len(self.shell.fs.root.children), self.store.MAX_NODES - 1)
        self.assertEqual(len(self.shell.session.aliases), self.store.MAX_ALIASES)

    def test_nonstandard_constants_rejected(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value):
                self.store.path.write_text('{"version":' + value + "}", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Invalid workspace snapshot"):
                    self.store.read()

    def test_unknown_top_level_field_rejected(self):
        data = self.store.capture(self.shell)
        data["extra"] = []
        self.assert_rejected_unchanged(data)

    def test_unknown_session_field_rejected(self):
        data = self.store.capture(self.shell)
        data["session"]["history"] = ["private"]
        self.assert_rejected_unchanged(data)

    def test_unknown_node_field_rejected(self):
        data = self.store.capture(self.shell)
        data["filesystem"]["children"][0]["unexpected"] = 1
        self.assert_rejected_unchanged(data)

    def test_unencodable_alias_rejected(self):
        data = self.store.capture(self.shell)
        data["session"]["aliases"]["bad"] = "echo \ud800"
        self.assert_rejected_unchanged(data)

    def test_fsync_failure_preserves_previous_snapshot(self):
        self.store.save(self.shell)
        previous = self.store.path.read_bytes()
        self.shell.fs.write_file("/new.txt", "changed")
        with patch("moxyshell.services.state.os.fsync", side_effect=OSError("disk error")):
            with self.assertRaises(OSError):
                self.store.save(self.shell)
        self.assertEqual(self.store.path.read_bytes(), previous)
        self.assertEqual(list(self.store.path.parent.glob(".moxy-state-*")), [])


if __name__ == "__main__":
    unittest.main()

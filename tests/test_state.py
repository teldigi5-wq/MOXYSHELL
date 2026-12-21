import json
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from moxyshell.core.shell import MoxyShell
from moxyshell.services.state import StateStore


class StateStoreTests(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(self.directory.cleanup)

        self.path = (
            Path(self.directory.name)
            / "state.json"
        )

        self.store = StateStore(self.path)

        self.shell = MoxyShell()

    def populate(self):

        self.shell.execute(
            "mkdir -p /projects/demo/src"
        )

        self.shell.execute("cd /projects/demo")

        self.shell.fs.write_file(
            "/projects/demo/notes.txt",
            "Hello Mozilla \u2764 \u03a9"
        )

        self.shell.execute("alias ll ls")

        self.shell.execute("theme midnight")

    def write_snapshot(self, data):

        self.path.write_text(
            json.dumps(data),
            encoding="utf-8"
        )

    def reject_snapshot(self, data):

        self.write_snapshot(data)

        before = self.store.capture(self.shell)

        with self.assertRaises(ValueError):

            self.store.load(self.shell)

        after = self.store.capture(self.shell)

        self.assertEqual(
            before["filesystem"],
            after["filesystem"]
        )

        self.assertEqual(
            before["session"],
            after["session"]
        )

    def test_01_missing_snapshot(self):

        self.assertFalse(self.store.exists())

        with self.assertRaises(FileNotFoundError):

            self.store.load(self.shell)

    def test_02_filesystem_round_trip(self):

        self.populate()

        self.store.save(self.shell)

        restored = MoxyShell()

        self.store.load(restored)

        self.assertEqual(
            restored.fs.tree("/"),
            self.shell.fs.tree("/")
        )

        self.assertEqual(
            restored.fs.read_file(
                "/projects/demo/notes.txt"
            ),
            "Hello Mozilla \u2764 \u03a9"
        )

    def test_03_metadata_preservation(self):

        self.populate()

        before = self.shell.fs.stat(
            "/projects/demo/notes.txt"
        )

        self.store.save(self.shell)

        restored = MoxyShell()

        self.store.load(restored)

        self.assertEqual(
            restored.fs.stat(
                "/projects/demo/notes.txt"
            ),
            before
        )

    def test_04_filesystem_identity(self):

        self.populate()

        self.store.save(self.shell)

        restored = MoxyShell()

        original = restored.fs

        self.store.load(restored)

        self.assertIs(restored.fs, original)

        restored.execute("touch restored.txt")

        self.assertTrue(
            original.is_file(
                "/projects/demo/restored.txt"
            )
        )

    def test_05_session_preferences(self):

        self.populate()

        self.store.save(self.shell)

        restored = MoxyShell()

        self.store.load(restored)

        self.assertEqual(
            restored.session.theme,
            "midnight"
        )

        self.assertEqual(
            restored.execute("pwd"),
            "/projects/demo"
        )

        self.assertEqual(
            restored.session.aliases,
            {"ll": "ls"}
        )

        self.assertIn(
            "notes.txt",
            restored.execute("ll")
        )

    def test_06_history_privacy(self):

        self.shell.execute(
            'echo "Private command content"'
        )

        self.store.save(self.shell)

        data = self.store.read()

        self.assertNotIn(
            "history",
            data["session"]
        )

        self.assertNotIn(
            "Private command content",
            self.path.read_text(
                encoding="utf-8"
            )
        )

        restored = MoxyShell()

        restored.execute("pwd")

        self.store.load(restored)

        self.assertEqual(
            restored.session.get_history(),
            ["pwd"]
        )

    def test_07_fresh_session_isolation(self):

        self.populate()

        self.store.save(self.shell)

        another = MoxyShell()

        self.assertFalse(
            another.fs.exists("/projects/demo")
        )

        self.assertEqual(
            another.session.aliases,
            {}
        )

        self.assertEqual(
            another.session.theme,
            "ember"
        )

    def test_08_snapshot_replacement(self):

        self.populate()

        self.store.save(self.shell)

        self.shell.fs.write_file(
            "/projects/demo/notes.txt",
            "Updated content"
        )

        self.store.save(self.shell)

        restored = MoxyShell()

        self.store.load(restored)

        self.assertEqual(
            restored.fs.read_file(
                "/projects/demo/notes.txt"
            ),
            "Updated content"
        )

    def test_09_atomic_failure_preserves_save(self):

        self.populate()

        self.store.save(self.shell)

        previous = self.path.read_bytes()

        self.shell.execute("touch additional.txt")

        with patch(
            'moxyshell.services.state.os.replace',
            side_effect=OSError("Write failure")
        ):

            with self.assertRaises(OSError):

                self.store.save(self.shell)

        self.assertEqual(
            self.path.read_bytes(),
            previous
        )

    def test_10_temporary_file_cleanup(self):

        self.populate()

        self.store.save(self.shell)

        with patch(
            'moxyshell.services.state.os.replace',
            side_effect=OSError("Write failure")
        ):

            with self.assertRaises(OSError):

                self.store.save(self.shell)

        self.assertEqual(
            list(
                self.path.parent.glob(
                    ".moxy-state-*"
                )
            ),
            []
        )

    def test_11_invalid_json(self):

        self.path.write_text(
            "{invalid-json",
            encoding="utf-8"
        )

        with self.assertRaises(ValueError):

            self.store.load(self.shell)

    def test_12_duplicate_json_keys(self):

        self.path.write_text(
            '{"version": 1, "version": 2}',
            encoding="utf-8"
        )

        with self.assertRaises(ValueError):

            self.store.read()

    def test_13_unsupported_version(self):

        for version in (0, 2, 999, True, "1"):

            with self.subTest(version=version):

                data = self.store.capture(
                    self.shell
                )

                data["version"] = version

                self.reject_snapshot(data)

    def test_14_unknown_format(self):

        data = self.store.capture(self.shell)

        data["format"] = "UNKNOWN"

        self.reject_snapshot(data)

    def test_15_root_must_be_directory(self):

        data = self.store.capture(self.shell)

        data["filesystem"]["type"] = "file"

        data["filesystem"]["content"] = "invalid"

        self.reject_snapshot(data)

    def test_16_invalid_node_names(self):

        for name in (
            "",
            ".",
            "..",
            "../escape",
            "a/b",
            "a\\b",
            "bad\x00name"
        ):

            with self.subTest(name=name):

                data = self.store.capture(
                    self.shell
                )

                data["filesystem"]["children"][0][
                    "name"
                ] = name

                self.reject_snapshot(data)

    def test_17_duplicate_directory_entries(self):

        data = self.store.capture(self.shell)

        children = data["filesystem"]["children"]

        children.append(children[0])

        self.reject_snapshot(data)

    def test_18_invalid_timestamps(self):

        for timestamp in (
            "",
            "invalid",
            "2026-12-21T00:00:00",
            None
        ):

            with self.subTest(timestamp=timestamp):

                data = self.store.capture(
                    self.shell
                )

                data["filesystem"][
                    "created_at"
                ] = timestamp

                self.reject_snapshot(data)

    def test_19_invalid_theme(self):

        data = self.store.capture(self.shell)

        data["session"]["theme"] = "unknown"

        self.reject_snapshot(data)

    def test_20_alias_validation(self):

        for aliases in (
            {"ls": "echo replaced"},
            {"bad name": "ls"},
            {"ll": ""},
            {"ll": None}
        ):

            with self.subTest(aliases=aliases):

                data = self.store.capture(
                    self.shell
                )

                data["session"]["aliases"] = aliases

                self.reject_snapshot(data)

    def test_21_invalid_working_directory(self):

        for cwd in (
            "/nonexistent",
            "projects",
            "/projects/../",
            "/system/version.txt"
        ):

            with self.subTest(cwd=cwd):

                data = self.store.capture(
                    self.shell
                )

                data["session"][
                    "current_directory"
                ] = cwd

                self.reject_snapshot(data)

    def test_22_filesystem_depth_limit(self):

        self.shell.fs.mkdir(
            "/projects/a/b/c/d/e",
            parents=True
        )

        data = self.store.capture(self.shell)

        with patch.object(
            self.store,
            "MAX_DEPTH",
            3
        ):

            with self.assertRaises(ValueError):

                self.store.validate(
                    data,
                    self.shell
                )

            with self.assertRaises(ValueError):

                self.store.capture(self.shell)

    def test_23_filesystem_node_limit(self):

        data = self.store.capture(self.shell)

        with patch.object(
            self.store,
            "MAX_NODES",
            2
        ):

            with self.assertRaises(ValueError):

                self.store.validate(
                    data,
                    self.shell
                )

            with self.assertRaises(ValueError):

                self.store.capture(self.shell)

    def test_24_snapshot_read_size_limit(self):

        self.path.write_bytes(
            b"x" * 1025
        )

        with patch.object(
            self.store,
            "MAX_SIZE",
            1024
        ):

            with self.assertRaises(ValueError):

                self.store.read()

    def test_25_snapshot_save_size_limit(self):

        self.populate()

        self.store.save(self.shell)

        previous = self.path.read_bytes()

        with patch.object(
            self.store,
            "MAX_SIZE",
            100
        ):

            with self.assertRaises(ValueError):

                self.store.save(self.shell)

        self.assertEqual(
            self.path.read_bytes(),
            previous
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

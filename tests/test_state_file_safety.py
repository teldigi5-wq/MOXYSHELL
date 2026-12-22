"""Snapshot path/handle checks, independent of the AI workspace file APIs."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from moxyshell.core.shell import MoxyShell
from moxyshell.services.state import StateStore


def metadata(info, **updates):
    fields = ("st_mode", "st_nlink", "st_dev", "st_ino", "st_size",
              "st_mtime_ns", "st_ctime_ns", "st_file_attributes")
    values = {name: getattr(info, name, 0) for name in fields}
    values.update(updates)
    return SimpleNamespace(**values)


class StateFileSafetyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "state.json"
        self.store = StateStore(self.path)
        self.shell = MoxyShell()
        self.store.save(self.shell)

    def test_nonordinary_path_rejected_before_open(self):
        original = self.path.lstat()
        for mode in (stat.S_IFDIR, stat.S_IFIFO, stat.S_IFCHR, stat.S_IFLNK):
            with self.subTest(mode=mode):
                with patch.object(Path, "lstat", return_value=metadata(original, st_mode=mode)), \
                        patch("moxyshell.services.state.os.open") as opener:
                    with self.assertRaisesRegex(ValueError, "ordinary single-link"):
                        self.store.read()
                    opener.assert_not_called()

    def test_reparse_point_rejected(self):
        info = metadata(self.path.lstat(), st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
        with patch.object(Path, "lstat", return_value=info):
            for operation in (self.store.read, self.store.exists, lambda: self.store.save(self.shell)):
                with self.assertRaisesRegex(ValueError, "ordinary single-link"):
                    operation()

    def test_actual_hardlink_rejected_without_modifying_target(self):
        other = self.path.with_name("linked.json")
        os.link(self.path, other)
        original = other.read_bytes()
        with self.assertRaises(ValueError):
            self.store.read()
        with self.assertRaises(ValueError):
            self.store.save(self.shell)
        self.assertEqual(other.read_bytes(), original)
        self.assertEqual(self.path.read_bytes(), original)

    def test_directory_destination_rejected(self):
        self.path.unlink()
        self.path.mkdir()
        with self.assertRaises(ValueError):
            self.store.exists()
        with self.assertRaises(ValueError):
            self.store.save(self.shell)
        self.assertTrue(self.path.is_dir())

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX FIFO only")
    def test_actual_fifo_rejected_without_opening(self):
        self.path.unlink()
        os.mkfifo(self.path)
        with patch("moxyshell.services.state.os.open") as opener:
            with self.assertRaises(ValueError):
                self.store.read()
            opener.assert_not_called()
        with self.assertRaises(ValueError):
            self.store.save(self.shell)
        self.assertTrue(stat.S_ISFIFO(self.path.lstat().st_mode))

    def test_handle_identity_mismatch(self):
        info = metadata(self.path.stat(), st_ino=self.path.stat().st_ino + 1)
        with patch("moxyshell.services.state.os.fstat", return_value=info):
            with self.assertRaisesRegex(ValueError, "before reading"):
                self.store.read()

    def test_handle_changed_during_read(self):
        info = self.path.stat()
        changed = metadata(info, st_mtime_ns=info.st_mtime_ns + 1)
        with patch("moxyshell.services.state.os.fstat", side_effect=[info, changed]):
            with self.assertRaisesRegex(ValueError, "while reading"):
                self.store.read()

    def test_path_changed_during_read(self):
        info = self.path.lstat()
        changed = metadata(info, st_ino=info.st_ino + 1)
        with patch.object(Path, "lstat", side_effect=[info, changed]):
            with self.assertRaisesRegex(ValueError, "while reading"):
                self.store.read()

    def test_path_and_handle_timestamps_can_differ(self):
        info = self.path.stat()
        handle = metadata(info, st_mtime_ns=info.st_mtime_ns + 1)
        with patch("moxyshell.services.state.os.fstat", return_value=handle):
            self.assertEqual(self.store.read()["format"], "MOXYSHELL_STATE")

    def test_file_growth_rejected_before_read(self):
        info = metadata(self.path.stat(), st_size=self.store.MAX_SIZE + 1)
        with patch("moxyshell.services.state.os.fstat", return_value=info):
            with self.assertRaisesRegex(ValueError, "too large"):
                self.store.read()

    def test_destination_appears_during_save(self):
        self.path.unlink()
        sync = os.fsync

        def concurrent_write(fd):
            sync(fd)
            self.path.write_bytes(b"independent writer")

        with patch("moxyshell.services.state.os.fsync", side_effect=concurrent_write):
            with self.assertRaisesRegex(ValueError, "destination changed"):
                self.store.save(self.shell)
        self.assertEqual(self.path.read_bytes(), b"independent writer")
        self.assertEqual(list(self.path.parent.glob(".moxy-state-*")), [])

    def test_destination_modified_during_save(self):
        sync = os.fsync

        def concurrent_write(fd):
            sync(fd)
            self.path.write_bytes(b"independent writer")

        with patch("moxyshell.services.state.os.fsync", side_effect=concurrent_write):
            with self.assertRaisesRegex(ValueError, "destination changed"):
                self.store.save(self.shell)
        self.assertEqual(self.path.read_bytes(), b"independent writer")
        self.assertEqual(list(self.path.parent.glob(".moxy-state-*")), [])

    def test_rejected_load_keeps_live_workspace(self):
        before = self.store.capture(self.shell)
        info = metadata(self.path.stat(), st_nlink=2)
        with patch("moxyshell.services.state.os.fstat", return_value=info):
            with self.assertRaises(ValueError):
                self.store.load(self.shell)
        after = self.store.capture(self.shell)
        self.assertEqual(before["filesystem"], after["filesystem"])
        self.assertEqual(before["session"], after["session"])


if __name__ == "__main__":
    unittest.main()

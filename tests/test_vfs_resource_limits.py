"""Regression coverage for live virtual-tree depth and download history bounds."""
import unittest
from unittest.mock import patch

from moxyshell.core.limits import MAX_DOWNLOAD_HISTORY, MAX_VFS_DEPTH
from moxyshell.core.shell import MoxyShell
from moxyshell.services.download import DownloadEngine
from moxyshell.services.state import StateStore
from moxyshell.vfs.filesystem import VirtualFileSystem


def path(depth):
    return "/" + "/".join(["d"] * depth)


class ResourceLimitTests(unittest.TestCase):
    def setUp(self):
        self.fs = VirtualFileSystem()

    def test_depth_compatible_with_snapshot(self):
        self.assertEqual(StateStore.MAX_DEPTH, MAX_VFS_DEPTH)
        self.fs.mkdir(path(MAX_VFS_DEPTH), parents=True)
        self.assertTrue(self.fs.is_directory(path(MAX_VFS_DEPTH)))
        self.assertIn("d/", self.fs.tree())

    def test_mkdir_over_depth_no_partial_creation(self):
        with self.assertRaisesRegex(ValueError, "depth"):
            self.fs.mkdir(path(MAX_VFS_DEPTH + 1), parents=True)
        self.assertFalse(self.fs.exists("/d"))

    def test_file_depth_boundary(self):
        parent = path(MAX_VFS_DEPTH - 1)
        self.fs.mkdir(parent, parents=True)
        self.fs.write_file(parent + "/file", "text")
        self.assertEqual(self.fs.read_file(parent + "/file"), "text")
        self.fs.mkdir(parent + "/child")
        with self.assertRaisesRegex(ValueError, "depth"):
            self.fs.touch(parent + "/child/file")

    def test_relative_depth_and_normalization(self):
        cwd = path(MAX_VFS_DEPTH)
        self.fs.mkdir(cwd, parents=True)
        self.assertEqual(self.fs.normalize_path("../d", cwd), cwd)
        with self.assertRaisesRegex(ValueError, "depth"):
            self.fs.mkdir("child", cwd)

    def test_recursive_copy_rejected_before_mutation(self):
        self.fs.mkdir("/source/child", parents=True)
        self.fs.write_file("/source/child/file", "original")
        dst = path(MAX_VFS_DEPTH - 1)
        self.fs.mkdir(dst, parents=True)
        with self.assertRaisesRegex(ValueError, "depth"):
            self.fs.copy("/source", dst + "/clone", recursive=True)
        self.assertEqual(self.fs.list_directory(dst), [])
        self.assertEqual(self.fs.read_file("/source/child/file"), "original")

    def test_recursive_move_rejected_before_mutation(self):
        self.fs.mkdir("/source/child", parents=True)
        self.fs.write_file("/source/child/file", "original")
        dst = path(MAX_VFS_DEPTH - 1)
        self.fs.mkdir(dst, parents=True)
        with self.assertRaisesRegex(ValueError, "depth"):
            self.fs.move("/source", dst + "/moved")
        self.assertEqual(self.fs.list_directory(dst), [])
        self.assertEqual(self.fs.read_file("/source/child/file"), "original")

    def test_recursive_copy_move_at_limit(self):
        self.fs.mkdir("/source/child", parents=True)
        self.fs.write_file("/source/child/file", "original")
        dst = path(MAX_VFS_DEPTH - 3)
        self.fs.mkdir(dst, parents=True)
        self.fs.copy("/source", dst + "/clone", recursive=True)
        self.fs.move("/source", dst + "/moved")
        self.assertEqual(self.fs.read_file(dst + "/clone/child/file"), "original")
        self.assertEqual(self.fs.read_file(dst + "/moved/child/file"), "original")
        self.assertFalse(self.fs.exists("/source"))

    def test_shell_rejects_over_depth_and_recovers(self):
        shell = MoxyShell()
        result = shell.execute("mkdir -p " + path(MAX_VFS_DEPTH + 1))
        self.assertTrue(result.startswith("Error:"))
        self.assertFalse(shell.fs.exists("/d"))
        self.assertEqual(shell.execute("echo ready"), "ready")

    def test_history_evicts_oldest(self):
        engine = DownloadEngine(seed=1, sleeper=lambda _: None, clock=lambda: 0)
        for i in range(MAX_DOWNLOAD_HISTORY + 2):
            engine.simulate(f"item-{i}.txt", 0.1)
        records = engine.get_history()
        self.assertEqual(len(records), MAX_DOWNLOAD_HISTORY)
        self.assertEqual(records[0].filename, "item-2.txt")
        self.assertEqual(records[-1].filename, f"item-{MAX_DOWNLOAD_HISTORY + 1}.txt")
        records.clear()
        self.assertEqual(len(engine.get_history()), MAX_DOWNLOAD_HISTORY)
        engine.clear_history()
        self.assertEqual(engine.get_history(), [])

    def test_cancelled_records_share_same_budget(self):
        with patch("moxyshell.services.download.MAX_DOWNLOAD_HISTORY", 2):
            engine = DownloadEngine(seed=1, sleeper=lambda _: None, clock=lambda: 0)
        engine.simulate("complete.txt", 0.1)
        for i in range(2):
            engine.simulate(f"cancel-{i}.txt", 25, on_progress=lambda _: engine.cancel())
        self.assertEqual([r.filename for r in engine.get_history()],
                         ["cancel-0.txt", "cancel-1.txt"])
        self.assertTrue(all(r.cancelled for r in engine.get_history()))

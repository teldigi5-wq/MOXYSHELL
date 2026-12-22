"""Virtual resource growth must be approved before any filesystem mutation."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from moxyshell.core.limits import MAX_VFS_BYTES, MAX_VFS_NODES
from moxyshell.core.shell import MoxyShell
from moxyshell.services.state import StateStore
from moxyshell.vfs import filesystem as vfs


class CapacityTests(unittest.TestCase):
    def setUp(self):
        self.fs = vfs.VirtualFileSystem()
        self.initial_nodes, self.initial_bytes = self.fs.capacity_used()

    def byte_limit(self, extra):
        return patch.object(vfs, "MAX_VFS_BYTES", self.initial_bytes + extra)

    def node_limit(self, extra):
        return patch.object(vfs, "MAX_VFS_NODES", self.initial_nodes + extra)

    def test_default_limits_match_snapshot(self):
        self.assertEqual(MAX_VFS_NODES, StateStore.MAX_NODES)
        self.assertEqual(MAX_VFS_BYTES, 16 * 1024 * 1024)
        self.assertEqual(self.initial_nodes, 8)
        self.assertGreater(self.initial_bytes, 0)

    def test_exact_utf8_name_and_content_budget(self):
        with self.byte_limit(6):
            self.fs.write_file("/é", "中x")
            self.assertEqual(self.fs.capacity_used()[1], self.initial_bytes + 6)
            with self.assertRaisesRegex(ValueError, "storage"):
                self.fs.append_file("/é", "x")
            self.assertEqual(self.fs.read_file("/é"), "中x")

    def test_over_budget_new_write_and_append_leave_no_entry(self):
        with self.byte_limit(4):
            for operation in (self.fs.write_file, self.fs.append_file):
                with self.assertRaisesRegex(ValueError, "storage"):
                    operation("/file", "x")
                self.assertFalse(self.fs.exists("/file"))
        self.assertEqual(self.fs.capacity_used(), (self.initial_nodes, self.initial_bytes))

    def test_overwrite_and_append_rejection_preserve_content_and_timestamp(self):
        with self.byte_limit(5):
            node = self.fs.write_file("/f", "1234")
            before = node.modified_at
            for method, payload in ((self.fs.append_file, "5"), (self.fs.write_file, "12345")):
                with self.assertRaisesRegex(ValueError, "storage"):
                    method("/f", payload)
                self.assertEqual(node.content, "1234")
                self.assertEqual(node.modified_at, before)

    def test_shrinking_and_deletion_free_capacity(self):
        with self.byte_limit(6):
            self.fs.write_file("/f", "12345")
            self.fs.write_file("/f", "1")
            self.fs.write_file("/g", "123")
            self.assertEqual(self.fs.capacity_used()[1], self.initial_bytes + 6)
            self.fs.remove("/g")
            self.fs.append_file("/f", "2345")
            self.assertEqual(self.fs.read_file("/f"), "12345")

    def test_node_limit_touch_and_write(self):
        with self.node_limit(1):
            self.fs.touch("/one")
            self.fs.write_file("/one", "still writable")
            for method, args in ((self.fs.touch, ("/two",)),
                                 (self.fs.mkdir, ("/two",)),
                                 (self.fs.write_file, ("/two", "data"))):
                with self.assertRaisesRegex(ValueError, "nodes"):
                    method(*args)
                self.assertFalse(self.fs.exists("/two"))
            self.fs.remove("/one")
            self.fs.mkdir("/two")
            self.assertTrue(self.fs.is_directory("/two"))

    def test_mkdir_chain_preflight_nodes_and_bytes(self):
        before = self.fs.root.modified_at
        with self.node_limit(2):
            with self.assertRaisesRegex(ValueError, "nodes"):
                self.fs.mkdir("/a/b/c", parents=True)
        with self.byte_limit(2):
            with self.assertRaisesRegex(ValueError, "storage"):
                self.fs.mkdir("/a/b/c", parents=True)
        self.assertFalse(self.fs.exists("/a"))
        self.assertEqual(self.fs.root.modified_at, before)

    def test_copy_tree_rejection_atomic_and_exact_budget(self):
        self.fs.mkdir("/a")
        self.fs.write_file("/a/f", "123")
        count, size = self.fs.capacity_used()
        with patch.object(vfs, "MAX_VFS_NODES", count + 1):
            with self.assertRaisesRegex(ValueError, "nodes"):
                self.fs.copy("/a", "/b", recursive=True)
        with patch.object(vfs, "MAX_VFS_BYTES", size + 4):
            with self.assertRaisesRegex(ValueError, "storage"):
                self.fs.copy("/a", "/b", recursive=True)
        self.assertFalse(self.fs.exists("/b"))
        with patch.object(vfs, "MAX_VFS_BYTES", size + 5), patch.object(vfs, "MAX_VFS_NODES", count + 2):
            self.fs.copy("/a", "/b", recursive=True)
            self.assertEqual(self.fs.capacity_used(), (count + 2, size + 5))
        self.assertEqual(self.fs.read_file("/b/f"), "123")

    def test_rename_accounts_for_utf8_bytes_and_moves_at_node_limit(self):
        self.fs.write_file("/a", "x")
        count, size = self.fs.capacity_used()
        with patch.object(vfs, "MAX_VFS_BYTES", size), patch.object(vfs, "MAX_VFS_NODES", count):
            with self.assertRaisesRegex(ValueError, "storage"):
                self.fs.move("/a", "/é")
            self.assertTrue(self.fs.exists("/a"))
            self.assertFalse(self.fs.exists("/é"))
            self.fs.move("/a", "/b")
            self.assertEqual(self.fs.capacity_used(), (count, size))
            self.assertEqual(self.fs.read_file("/b"), "x")

    def test_invalid_unicode_rejected_without_mutation(self):
        with self.assertRaises(UnicodeError):
            self.fs.write_file("/f", "\ud800")
        with self.assertRaises(UnicodeError):
            self.fs.touch("/\ud800")
        self.assertEqual(self.fs.capacity_used(), (self.initial_nodes, self.initial_bytes))

    def test_pipeline_redirection_rejected_without_overwrite(self):
        shell = MoxyShell()
        shell.fs.write_file("/f", "a")
        _, size = shell.fs.capacity_used()
        with patch.object(vfs, "MAX_VFS_BYTES", size):
            output = shell.execute("echo long > /f")
            self.assertTrue(output.startswith("Error:"))
            self.assertEqual(shell.fs.read_file("/f"), "a")

    def test_restore_rejects_over_capacity_and_preserves_active_state(self):
        current = MoxyShell()
        source = MoxyShell()
        source.fs.write_file("/large", "x" * 100)
        with tempfile.TemporaryDirectory() as directory:
            store = StateStore(Path(directory) / "state.json")
            store.save(source)
            before = store.capture(current)
            with self.byte_limit(10):
                with self.assertRaisesRegex(ValueError, "storage"):
                    store.load(current)
            after = store.capture(current)
            self.assertEqual(before["filesystem"], after["filesystem"])
            self.assertEqual(before["session"], after["session"])

import unittest

from dataclasses import FrozenInstanceError
from unittest.mock import patch

from moxyshell.services.mozkit.engine import MozKitEngine
from moxyshell.vfs.filesystem import VirtualFileSystem


class MozKitEngineTests(unittest.TestCase):

    def setUp(self):

        self.fs = VirtualFileSystem()
        self.engine = MozKitEngine(self.fs)

    def test_01_preset_catalog(self):

        self.assertEqual(
            self.engine.preset_count,
            3
        )

        self.assertEqual(
            [p.name for p in self.engine.list_presets()],
            ["developer", "opensource", "security"]
        )

    def test_02_preset_lookup(self):

        preset = self.engine.get_preset(" DEVELOPER ")

        self.assertEqual(preset.name, "developer")
        self.assertEqual(preset.file_count, 3)

        self.assertEqual(
            preset.workspace_path,
            "/projects/mozkit-developer"
        )

    def test_03_invalid_presets(self):

        for name in (
            "",
            "missing",
            "../developer",
            "/developer",
            "bad name"
        ):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.engine.get_preset(name)

        with self.assertRaises(TypeError):
            self.engine.get_preset(None)

    def test_04_filename_validation(self):

        for filename in (
            "README.md",
            "main.py",
            ".gitignore"
        ):
            self.assertEqual(
                self.engine._validate_filename(filename),
                filename
            )

        for filename in (
            "",
            ".",
            "..",
            "../secret.txt",
            "/secret.txt",
            "C:\\Windows",
            "bad\x00name",
            "a" * 81
        ):
            with self.subTest(filename=filename):
                with self.assertRaises(ValueError):
                    self.engine._validate_filename(filename)

    def test_05_preset_immutability(self):

        preset = self.engine.get_preset("developer")

        with self.assertRaises(FrozenInstanceError):
            preset.title = "Modified"

        self.assertIsInstance(preset.files, tuple)

    def test_06_plan_has_no_side_effects(self):

        before = self.fs.tree("/")

        plan = self.engine.plan("developer")

        self.assertEqual(plan["file_count"], 3)
        self.assertTrue(plan["simulation"])
        self.assertFalse(plan["already_exists"])

        self.assertEqual(
            self.fs.tree("/"),
            before
        )

    def test_07_developer_provisioning(self):

        result = self.engine.apply("developer")

        self.assertEqual(
            result["status"],
            "completed"
        )

        self.assertEqual(result["files_created"], 3)

        root = result["destination"]

        for name in (
            "README.md",
            "main.py",
            ".gitignore"
        ):
            self.assertTrue(
                self.fs.is_file(f"{root}/{name}")
            )

        self.assertIn(
            "Hello, Mozilla!",
            self.fs.read_file(f"{root}/main.py")
        )

    def test_08_all_presets(self):

        for preset in self.engine.list_presets():

            result = self.engine.apply(preset.name)

            for filename, content in preset.files:

                path = (
                    result["destination"]
                    + "/"
                    + filename
                )

                self.assertEqual(
                    self.fs.read_file(path),
                    content
                )

    def test_09_preserve_existing_workspace(self):

        result = self.engine.apply("developer")

        path = (
            result["destination"] + "/main.py"
        )

        self.fs.write_file(
            path,
            "User modified content"
        )

        with self.assertRaises(FileExistsError):
            self.engine.apply("developer")

        self.assertEqual(
            self.fs.read_file(path),
            "User modified content"
        )

        self.assertTrue(
            self.engine.plan("developer")["already_exists"]
        )

    def test_10_rollback_after_partial_write(self):

        original_write = self.fs.write_file

        written = []

        def fail_after_first(path, content):

            if written:
                raise OSError(
                    "Simulated write failure"
                )

            result = original_write(path, content)
            written.append(path)

            return result

        with patch.object(
            self.fs,
            "write_file",
            side_effect=fail_after_first
        ):

            with self.assertRaises(OSError):
                self.engine.apply("developer")

        self.assertEqual(len(written), 1)

        self.assertFalse(
            self.fs.exists("/projects/mozkit-developer")
        )

    def test_11_interruption_rollback(self):

        with patch.object(
            self.fs,
            "write_file",
            side_effect=KeyboardInterrupt
        ):
            with self.assertRaises(KeyboardInterrupt):
                self.engine.apply("security")

        self.assertFalse(
            self.fs.exists("/projects/mozkit-security")
        )

    def test_12_missing_projects_directory(self):

        self.fs.remove(
            "/projects",
            recursive=True
        )

        with self.assertRaises(NotADirectoryError):
            self.engine.apply("developer")

        self.assertFalse(
            self.fs.exists("/projects")
        )

    def test_13_filesystem_isolation(self):

        self.engine.apply("opensource")

        another = VirtualFileSystem()

        self.assertFalse(
            another.exists(
                "/projects/mozkit-opensource"
            )
        )

    def test_14_simulation_information(self):

        info = self.engine.info()

        self.assertEqual(info["presets"], 3)
        self.assertEqual(info["configuration"], "TOML")

        self.assertFalse(info["network_required"])

        self.assertFalse(
            info["physical_packages_installed"]
        )

        self.assertIn(
            "Mozilla-Campus-Club-of-SLIIT",
            info["source"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

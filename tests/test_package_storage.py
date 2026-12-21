import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from moxyshell.services.state import StateStore


class PackageStorageTests(unittest.TestCase):

    def test_01_default_storage_path(self):

        expected = (
            Path.home()
            / ".moxyshell"
            / "state.json"
        )

        self.assertEqual(
            StateStore.DEFAULT_PATH,
            expected
        )

    def test_02_default_store(self):

        self.assertEqual(
            StateStore().path,
            StateStore.DEFAULT_PATH
        )

    def test_03_explicit_path_preserved(self):

        with TemporaryDirectory() as directory:

            path = Path(directory) / "custom.json"

            store = StateStore(path)

            self.assertEqual(store.path, path)

    def test_04_constructor_has_no_side_effects(self):

        with TemporaryDirectory() as directory:

            path = (
                Path(directory)
                / "missing"
                / "state.json"
            )

            StateStore(path)

            self.assertFalse(path.exists())
            self.assertFalse(path.parent.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)

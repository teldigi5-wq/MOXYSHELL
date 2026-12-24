"""Offline upgrade gate preflight checks; no installed user state is touched."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from moxyshell.services import upgrade_verification as upgrade


class UpgradeVerificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / upgrade.ALPHA_NAME
        self.source.write_bytes(b"synthetic wheel")
        self.destination = self.root / "staged.whl"

    def test_verified_copy_identical_bytes(self):
        expected = hashlib.sha256(self.source.read_bytes()).hexdigest()
        upgrade.verified_copy(self.source, self.destination, expected)
        self.assertEqual(self.source.read_bytes(), self.destination.read_bytes())
        self.assertEqual(upgrade.digest(self.destination), expected)

    def test_checksum_mismatch_writes_nothing(self):
        with self.assertRaisesRegex(upgrade.UpgradeError, "checksum mismatch"):
            upgrade.verified_copy(self.source, self.destination, "0" * 64)
        self.assertFalse(self.destination.exists())

    def test_oversize_writes_nothing(self):
        with patch.object(upgrade.integrity, "MAX_ARCHIVE", 2):
            with self.assertRaisesRegex(upgrade.UpgradeError, "size limit"):
                upgrade.verified_copy(self.source, self.destination, "0" * 64)
        self.assertFalse(self.destination.exists())

    def test_verified_copy_wont_overwrite_existing(self):
        self.destination.write_bytes(b"original")
        expected = hashlib.sha256(self.source.read_bytes()).hexdigest()
        with self.assertRaises(FileExistsError):
            upgrade.verified_copy(self.source, self.destination, expected)
        self.assertEqual(self.destination.read_bytes(), b"original")

    def test_environment_strips_overrides_and_redirects_home(self):
        original = {"Path": "os-path", "HOME": "real-home", "USERPROFILE": "real-home",
                    "pythonpath": "foreign", "PYTHONOPTIMIZE": "1", "PIP_INDEX_URL": "example",
                    "MOXYSHELL_STATE": "foreign", "VIRTUAL_ENV": "old", "APPDATA": "real-data"}
        env = upgrade.isolated_env(self.root, original)
        for key in ("pythonpath", "PYTHONOPTIMIZE", "PIP_INDEX_URL", "MOXYSHELL_STATE", "VIRTUAL_ENV"):
            self.assertNotIn(key, env)
        self.assertEqual(env["HOME"], str(self.root))
        self.assertEqual(env["USERPROFILE"], str(self.root))
        self.assertEqual(env["APPDATA"], str(self.root / "appdata"))
        self.assertEqual(env["PIP_NO_INDEX"], "1")
        self.assertEqual(env["Path"], "os-path")
        self.assertEqual(original["HOME"], "real-home")

    def test_wrong_alpha_filename_refuses_before_verification(self):
        with patch.object(upgrade.integrity, "verify") as verify, patch.object(upgrade, "run") as run:
            with self.assertRaisesRegex(upgrade.UpgradeError, "original"):
                upgrade.verify_upgrade(self.destination, self.root, self.root)
            verify.assert_not_called()
            run.assert_not_called()

    def test_alpha_or_older_candidate_refused(self):
        for version in ("0.1.0", "0.1.0b1", "0.0.9"):
            with self.subTest(version=version), patch.object(
                upgrade.integrity, "verify", return_value={"version": version}
            ), patch.object(upgrade, "run") as run:
                with self.assertRaisesRegex(upgrade.UpgradeError, "newer"):
                    upgrade.verify_upgrade(self.source, self.root, self.root)
                run.assert_not_called()

    def test_bad_alpha_checksum_prevents_execution(self):
        candidate = {"version": "0.2.0b1", "sha256": {"moxyshell-0.2.0b1-py3-none-any.whl": "f" * 64}}
        with patch.object(upgrade.integrity, "verify", return_value=candidate), patch.object(upgrade, "run") as run:
            with self.assertRaisesRegex(upgrade.UpgradeError, "checksum mismatch"):
                upgrade.verify_upgrade(self.source, self.root, self.root)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()

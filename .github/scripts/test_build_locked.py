"""Offline tests for the developer-only locked build path."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import build_locked


class LockedBuildTests(unittest.TestCase):
    def test_lock_has_exact_versions_and_wheel_hashes(self):
        lines = [line for line in build_locked.LOCK.read_text(encoding="utf-8").splitlines()
                 if line and not line.startswith("#")]
        pattern = re.compile(
            r'([a-z-]+)==([0-9]+\.[0-9]+\.[0-9]+|[0-9]+\.[0-9]+)'
            r'( ; os_name == "nt")? --hash=sha256:[0-9a-f]{64}'
        )
        names = set()
        for line in lines:
            match = pattern.fullmatch(line)
            self.assertIsNotNone(match, line)
            name, _, marker = match.groups()
            self.assertNotIn(name, names)
            self.assertEqual(bool(marker), name == "colorama")
            names.add(name)
        self.assertEqual(names, {"build", "packaging", "pyproject-hooks",
                                 "setuptools", "wheel", "colorama"})

    def test_environment_drops_external_python_and_pip_configuration(self):
        with patch.dict(os.environ, {"PIP_EXTRA_INDEX_URL": "unexpected",
                                     "PIP_TRUSTED_HOST": "unexpected",
                                     "PYTHONPATH": "unexpected",
                                     "VIRTUAL_ENV": "unexpected"}):
            env = build_locked.clean_environment()
            for name in ("PIP_EXTRA_INDEX_URL", "PIP_TRUSTED_HOST",
                         "PYTHONPATH", "VIRTUAL_ENV"):
                self.assertNotIn(name, env)
            self.assertEqual(env["PIP_CONFIG_FILE"], os.devnull)

    def test_build_uses_one_disposable_environment_and_fails_closed(self):
        with patch.object(subprocess, "run") as run:
            build_locked.build()
        create, install, check, build = [call.args[0] for call in run.call_args_list]
        self.assertEqual(create[1:4], ["-I", "-m", "venv"])
        self.assertEqual(install[0], check[0])
        self.assertEqual(check[0], build[0])
        self.assertTrue(Path(install[0]).is_relative_to(Path(create[-1])))
        self.assertFalse(Path(create[-1]).exists())
        for flag in ("--require-hashes", "--only-binary=:all:", "--force-reinstall",
                     "--no-cache-dir", "https://pypi.org/simple", str(build_locked.LOCK)):
            self.assertIn(flag, install)
        self.assertNotIn("--no-deps", install)
        self.assertEqual(check[1:], ["-I", "-m", "pip", "check"])
        self.assertEqual(build[1:], ["-I", "-m", "build", "--no-isolation"])
        self.assertTrue(all(call.kwargs["check"] for call in run.call_args_list))
        for failure_step in (0, 1, 2):
            with patch.object(subprocess, "run",
                              side_effect=[None] * failure_step +
                              [subprocess.CalledProcessError(1, "failed")]) as run:
                with self.assertRaises(subprocess.CalledProcessError):
                    build_locked.build()
                self.assertEqual(run.call_count, failure_step + 1)

    def test_pip_rejects_wrong_hash_and_unlisted_dependency(self):
        # A completely synthetic wheel: neither installed nor executed.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            wheel = root / "moxyfixture-1.0-py3-none-any.whl"
            lock = root / "requirements.txt"

            def create(requires="", name="moxyfixture"):
                path = root / f"{name}-1.0-py3-none-any.whl"
                prefix = f"{name}-1.0.dist-info"
                with ZipFile(path, "w") as archive:
                    archive.writestr(f"{prefix}/METADATA",
                                    f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\n" + requires)
                    archive.writestr(f"{prefix}/WHEEL",
                                    "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
                    archive.writestr(f"{prefix}/RECORD", "")

            def check(digest):
                lock.write_text(f"moxyfixture==1.0 --hash=sha256:{digest}\n",
                                encoding="utf-8")
                return subprocess.run(
                    [sys.executable, "-I", "-m", "pip", "install", "--dry-run",
                     "--ignore-installed", "--no-index", "--find-links", str(root),
                     "--require-hashes", "--only-binary=:all:", "-r", str(lock)],
                    env=build_locked.clean_environment(), cwd=root, check=False,
                    capture_output=True, text=True, timeout=30
                )

            create()
            digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
            accepted = check(digest)
            self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
            rejected = check("0" * 64)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("hash", rejected.stderr.lower())
            create(name="moxyfixture_missing")
            create("Requires-Dist: moxyfixture-missing==1.0\n")
            rejected = check(hashlib.sha256(wheel.read_bytes()).hexdigest())
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("moxyfixture-missing", rejected.stderr.replace("_", "-"))
            self.assertIn("hash", rejected.stderr.lower())


if __name__ == "__main__":
    unittest.main()

"""Distribution verification fixtures; no package installation or archive extraction."""
import base64
import csv
import hashlib
import io
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr

from moxyshell import cli
from moxyshell.services import distribution_integrity as d


class IntegrityTests(unittest.TestCase):
    version = "0.1.0"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "source"
        self.dist = Path(temp.name) / "dist"
        self.dist.mkdir()
        self.prefix = f"moxyshell-{self.version}"
        self.info = self.prefix + ".dist-info/"
        self.wheel = self.dist / (self.prefix + "-py3-none-any.whl")
        self.sdist = self.dist / (self.prefix + ".tar.gz")
        for path in ("README.md", "CONTRIBUTING.md", "CHANGELOG.md", "LICENSE", "main.py", "MANIFEST.in",
                     "scripts/verify_installation.py", "assets/moxyshell-fox.svg", "moxyshell/cli.py",
                     "moxyshell/__init__.py", "moxyshell/services/mozkit/presets.toml", "docs/guide.md", "tests/test_dummy.py"):
            full = self.root / path
            full.parent.mkdir(parents=True, exist_ok=True)
            full.write_bytes(path.encode())
        (self.root / "pyproject.toml").write_text(
            '[project]\nname="moxyshell"\ndynamic=["version"]\n'
            '[tool.setuptools.dynamic]\nversion={attr="moxyshell.__version__"}\n')
        (self.root / "moxyshell/__init__.py").write_text(f'__version__ = "{self.version}"\n')
        self.expected = d._source_files(self.root)
        self.meta = f"Metadata-Version: 2.4\nName: moxyshell\nVersion: {self.version}\nLicense-Expression: MIT\n\n".encode()
        self.entrypoint = b"[console_scripts]\nmoxyshell = moxyshell.cli:main\n"
        self.wheel_files = {p: data for p, data in self.expected.items() if p.startswith("moxyshell/")}
        self.wheel_files.update({self.info+"METADATA": self.meta,
                                 self.info+"WHEEL": b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
                                 self.info+"entry_points.txt": self.entrypoint,
                                 self.info+"top_level.txt": b"moxyshell\n",
                                 self.info+"licenses/LICENSE": self.expected["LICENSE"]})
        self.source_files = dict(self.expected)
        self.source_files.update({"PKG-INFO": self.meta, "setup.cfg": b"",
                                  "moxyshell.egg-info/PKG-INFO": self.meta,
                                  "moxyshell.egg-info/SOURCES.txt": b"",
                                  "moxyshell.egg-info/dependency_links.txt": b"",
                                  "moxyshell.egg-info/entry_points.txt": self.entrypoint,
                                  "moxyshell.egg-info/top_level.txt": b"moxyshell\n"})
        self.write_wheel()
        self.write_sdist()

    def write_wheel(self, record=True):
        if record:
            output = io.StringIO(newline="")
            writer = csv.writer(output)
            for path, payload in self.wheel_files.items():
                if path == self.info+"RECORD":
                    continue
                digest = base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).decode().rstrip("=")
                writer.writerow([path, "sha256="+digest, len(payload)])
            writer.writerow([self.info+"RECORD", "", ""])
            self.wheel_files[self.info+"RECORD"] = output.getvalue().encode()
        with zipfile.ZipFile(self.wheel, "w") as archive:
            for path, data in self.wheel_files.items():
                archive.writestr(path, data)

    def write_sdist(self):
        with tarfile.open(self.sdist, "w:gz") as archive:
            for path, data in self.source_files.items():
                info = tarfile.TarInfo(self.prefix+"/"+path)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))

    def test_valid_pair_and_sha256(self):
        result = d.verify(self.dist, self.root)
        self.assertEqual(result["sha256"][self.wheel.name], hashlib.sha256(self.wheel.read_bytes()).hexdigest())
        self.assertEqual(result["version"], self.version)

    def test_tampered_record_digest(self):
        self.wheel_files["moxyshell/cli.py"] = b"changed"
        self.write_wheel(record=False)
        with self.assertRaisesRegex(d.IntegrityError, "hash or size"):
            d.verify(self.dist, self.root)

    def test_rehashed_modified_source_still_rejected(self):
        self.wheel_files["moxyshell/cli.py"] = b"changed"
        self.write_wheel()
        with self.assertRaisesRegex(d.IntegrityError, "Wheel source mismatch"):
            d.verify(self.dist, self.root)

    def test_extra_wheel_member(self):
        self.wheel_files["unexpected.txt"] = b"x"
        self.write_wheel()
        with self.assertRaisesRegex(d.IntegrityError, "Unexpected wheel contents"):
            d.verify(self.dist, self.root)

    def test_unsafe_wheel_path(self):
        self.wheel_files["../escape"] = b"x"
        self.write_wheel()
        with self.assertRaisesRegex(d.IntegrityError, "Unsafe"):
            d.verify(self.dist, self.root)

    def test_case_collision(self):
        self.wheel_files["MOXYSHELL/CLI.py"] = b"x"
        self.write_wheel()
        with self.assertRaisesRegex(d.IntegrityError, "case-colliding"):
            d.verify(self.dist, self.root)

    def test_source_modified_after_build(self):
        (self.root / "README.md").write_bytes(b"updated")
        with self.assertRaisesRegex(d.IntegrityError, "Source distribution mismatch"):
            d.verify(self.dist, self.root)

    def test_sdist_extra_member(self):
        self.source_files["secret.txt"] = b"unexpected"
        self.write_sdist()
        with self.assertRaisesRegex(d.IntegrityError, "Unexpected source archive"):
            d.verify(self.dist, self.root)

    def test_sdist_link_rejected(self):
        with tarfile.open(self.sdist, "w:gz") as archive:
            info = tarfile.TarInfo(self.prefix+"/link")
            info.type = tarfile.SYMTYPE
            info.linkname = "../other"
            archive.addfile(info)
        with self.assertRaisesRegex(d.IntegrityError, "Non-regular"):
            d.verify(self.dist, self.root)

    def test_dependency_metadata_rejected(self):
        self.wheel_files[self.info+"METADATA"] = self.meta.replace(b"\n\n", b"\nRequires-Dist: sample\n\n")
        self.write_wheel()
        with self.assertRaisesRegex(d.IntegrityError, "runtime dependency"):
            d.verify(self.dist, self.root)

    def test_extra_distribution_rejected(self):
        (self.dist / "another.whl").touch()
        with self.assertRaisesRegex(d.IntegrityError, "exactly one"):
            d.verify(self.dist, self.root)

    def test_cli_success_and_failure(self):
        args = ["verify-dist", "--directory", str(self.dist), "--source", str(self.root)]
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(cli.main(args), 0)
        self.assertIn("not a signature", out.getvalue())
        self.wheel.unlink()
        with redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(args), 1)


class BetaIntegrityTests(IntegrityTests):
    """Apply the same integrity checks to prerelease artifacts."""
    version = "0.2.0b1"

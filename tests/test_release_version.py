"""Single version declaration across runtime, packaging and offline verification."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from moxyshell import __version__, cli
from moxyshell.core.session import ShellSession
from moxyshell.core.shell import MoxyShell
from moxyshell.services.ai_gateway import USER_AGENT
from moxyshell.services.moxyai.models import MoxyContext
from moxyshell.services.distribution_integrity import IntegrityError, source_version


class ReleaseVersionTests(unittest.TestCase):
    config = (
        b'[project]\nname="moxyshell"\ndynamic=["version"]\n'
        b'[tool.setuptools.dynamic]\nversion={attr="moxyshell.__version__"}\n'
    )

    def extract(self, declaration, config=None):
        return source_version({
            "pyproject.toml": self.config if config is None else config,
            "moxyshell/__init__.py": declaration,
        })

    def test_version_command_and_virtual_file(self):
        shell = MoxyShell()
        self.assertEqual(shell.execute("version"), f"MOXYSHELL v{__version__}")
        self.assertEqual(shell.fs.read_file("/system/version.txt"), f"MOXYSHELL v{__version__}")

    def test_session_and_assistant_versions(self):
        self.assertEqual(ShellSession().environment["VERSION"], __version__)
        self.assertEqual(MoxyContext().shell_version, __version__)
        self.assertEqual(USER_AGENT, f"MOXYSHELL/{__version__}")

    def test_cli_version_exits_without_launching_shell(self):
        output = io.StringIO()
        with patch("moxyshell.core.shell.MoxyShell") as shell, redirect_stdout(output):
            with self.assertRaises(SystemExit) as exit_info:
                cli.main(["--version"])
            self.assertEqual(exit_info.exception.code, 0)
            shell.assert_not_called()
        self.assertEqual(output.getvalue().strip(), f"MOXYSHELL {__version__}")

    def test_verifier_uses_selected_source_not_running_version(self):
        self.assertEqual(self.extract(b'__version__ = "2.3.4"\n'), "2.3.4")

    def test_verifier_does_not_execute_source(self):
        self.assertEqual(self.extract(b'raise RuntimeError("do not execute")\n'
                                      b'__version__ = "9.8.7"\n'), "9.8.7")

    def test_dynamic_expression_rejected(self):
        with self.assertRaises(IntegrityError):
            self.extract(b'__version__ = ".".join(["2", "3", "4"])')

    def test_duplicate_declaration_rejected(self):
        with self.assertRaises(IntegrityError):
            self.extract(b'__version__ = "2.3.4"\n__version__ = "2.3.5"')

    def test_canonical_prerelease_versions(self):
        for version in ("0.2.0a1", "0.2.0b1", "0.2.0rc2", "1.0.0b0"):
            with self.subTest(version=version):
                self.assertEqual(self.extract(f'__version__ = "{version}"'.encode()), version)

    def test_noncanonical_versions_rejected(self):
        for version in ("v1.2.3", "01.2.3", "1.2", "1.2.3b01", "1.2.3B1", "1.2.3-beta1", "1.2.3b", "1.2.3.dev1", "1.2.3+local", "1.2.3.post1", "../1.2.3"):
            with self.subTest(version=version):
                with self.assertRaises(IntegrityError):
                    self.extract(f'__version__ = "{version}"'.encode())

    def test_conflicting_static_version_rejected(self):
        config = self.config.replace(b'dynamic=["version"]', b'version="1.0.0"\ndynamic=["version"]')
        with self.assertRaises(IntegrityError):
            self.extract(b'__version__ = "2.3.4"', config)

    def test_wrong_dynamic_attr_rejected(self):
        with self.assertRaises(IntegrityError):
            self.extract(b'__version__ = "2.3.4"',
                         self.config.replace(b"moxyshell.__version__", b"other.VERSION"))

    def test_malformed_source_rejected(self):
        with self.assertRaises(IntegrityError):
            self.extract(b'__version__ = ')


if __name__ == "__main__":
    unittest.main()

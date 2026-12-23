"""Non-interactive CLI commands must not load the unrelated shell engine."""
import os
import subprocess
import sys
import unittest


class CLIImportBoundaryTests(unittest.TestCase):
    def _probe(self, source):
        result = subprocess.run(
            [sys.executable, "-B", "-c", source],
            capture_output=True, text=True, encoding="utf-8", timeout=15,
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_native_banner_does_not_construct_or_import_virtual_session(self):
        self._probe("""
import os, sys
from unittest.mock import patch
from moxyshell import cli
from moxyshell.services import native
shell = native.NativeShell("Bash", ("/bin/bash", "-i"))
with patch.object(native, "interactive_terminal", return_value=True), patch.object(native, "resolve_native_shell", return_value=shell), patch.object(native, "launch_native", return_value=23), patch.dict(os.environ, {"MOXYSHELL_HIDE_HOST_INFO": "1"}):
    assert cli.main(["--native"]) == 23
    assert cli.main(["--native", "--compact"]) == 23
assert "moxyshell.core.session" not in sys.modules
assert "moxyshell.core.shell" not in sys.modules
""")

    def test_version_and_help_do_not_import_virtual_shell(self):
        self._probe("""
import sys
from moxyshell import cli
for args in (["--version"], ["--help"]):
    try:
        cli.main(args)
    except SystemExit as error:
        assert error.code == 0, error.code
    else:
        raise AssertionError("Expected argparse exit")
assert "moxyshell.core.shell" not in sys.modules
assert "moxyshell.services.benchmark" not in sys.modules
assert "moxyshell.services.ai_audit" not in sys.modules
""")

    def test_web_search_uses_provider_without_importing_virtual_shell(self):
        self._probe("""
import sys
from unittest.mock import patch
from moxyshell import cli
from moxyshell.services import web_search
with patch.object(web_search, "wikipedia", return_value=[]) as provider:
    assert cli.main(["web-search", "Python"]) == 0
    provider.assert_called_once()
assert "moxyshell.core.shell" not in sys.modules
assert "moxyshell.services.benchmark" not in sys.modules
assert "moxyshell.services.ai_audit" not in sys.modules
""")

    def test_local_search_error_does_not_import_virtual_shell(self):
        self._probe("""
import sys
import tempfile
from pathlib import Path
from moxyshell import cli
with tempfile.TemporaryDirectory() as tmp:
    missing = str(Path(tmp) / "missing.json")
    assert cli.main(["search-local", "Python", "--index", missing]) == 1
assert "moxyshell.core.shell" not in sys.modules
assert "moxyshell.services.benchmark" not in sys.modules
""")

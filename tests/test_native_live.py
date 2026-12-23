"""Real, unprivileged shell handoff smoke tests with bounded child lifetime."""
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

from moxyshell.services import native


ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ("from moxyshell.services.native import resolve_native_shell, launch_native; "
           "import sys; raise SystemExit(launch_native(resolve_native_shell(choice=sys.argv[1])))")


class NativeLiveTests(unittest.TestCase):
    def _probe(self, choice, commands):
        with tempfile.TemporaryDirectory(prefix="moxy native ") as directory:
            marker = "MOXY_NATIVE_" + uuid.uuid4().hex
            environment = os.environ.copy()
            environment.update(PYTHONPATH=str(ROOT), PYTHONUTF8="1", MOXY_NATIVE_PROBE=marker,
                               HOME=directory, USERPROFILE=directory, TERM="dumb")
            for name in ("ENV", "BASH_ENV", "ZDOTDIR", "PROMPT_COMMAND", "PYTHONHOME"):
                environment.pop(name, None)
            result = subprocess.run(
                [sys.executable, "-B", "-c", HANDOFF, choice], cwd=directory,
                env=environment, input=commands, encoding="utf-8", errors="replace",
                capture_output=True, timeout=30,
            )
            self.assertEqual(result.returncode, 23, result.stdout + result.stderr)
            self.assertIn(marker, result.stdout)
            self.assertIn(os.path.normcase(os.path.realpath(directory)),
                          os.path.normcase(result.stdout))

    @unittest.skipUnless(sys.platform == "win32", "Windows shell smoke")
    def test_windows_cmd_real_handoff(self):
        self._probe("cmd", "echo %MOXY_NATIVE_PROBE%\ncd\nexit 23\n")

    @unittest.skipUnless(sys.platform == "win32", "Windows shell smoke")
    def test_windows_powershell_real_handoff(self):
        self._probe("powershell", "Write-Output $env:MOXY_NATIVE_PROBE\n(Get-Location).Path\nexit 23\n")

    @unittest.skipUnless(sys.platform.startswith("linux") or sys.platform == "darwin", "POSIX shell smoke")
    def test_posix_default_real_handoff(self):
        shell = native.resolve_native_shell()
        self.assertIn(shell.label, ("Bash", "Zsh", "POSIX sh"))
        self._probe("auto", "printf '%s\\n' \"$MOXY_NATIVE_PROBE\"\npwd -P\nexit 23\n")

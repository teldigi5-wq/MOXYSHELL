import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import native, windows_elevation


class NativeEngineTests(unittest.TestCase):
    def test_windows_resolves_system_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
            path.parent.mkdir(parents=True)
            path.touch()
            with patch.object(windows_elevation, "system_directory", return_value=str(Path(tmp) / "System32")), patch.dict(os.environ, {"SystemRoot": "untrusted"}):
                shell = native.resolve_native_shell("win32")
            self.assertEqual(shell.argv, (str(path), "-NoLogo", "-NoProfile"))

    def test_windows_rejects_relative_system_root(self):
        with patch.object(windows_elevation, "system_directory", return_value="relative"):
            with self.assertRaises(OSError):
                native.resolve_native_shell("win32")

    def test_linux_prefers_bash(self):
        with patch("os.path.isfile", return_value=True), patch("os.access", return_value=True):
            self.assertEqual(native.resolve_native_shell("linux").argv,
                             ("/bin/bash", "--noprofile", "--norc", "-i"))

    def test_linux_fallback(self):
        with patch("os.path.isfile", side_effect=lambda path: path == "/bin/sh"), patch("os.access", return_value=True):
            self.assertEqual(native.resolve_native_shell("linux").argv, ("/bin/sh", "-i"))

    def test_macos_prefers_zsh(self):
        with patch("os.path.isfile", return_value=True), patch("os.access", return_value=True):
            self.assertEqual(native.resolve_native_shell("darwin").argv, ("/bin/zsh", "-f", "-i"))

    def test_unsupported_platform(self):
        with self.assertRaisesRegex(OSError, "No supported"):
            native.resolve_native_shell("unknown")

    def test_posix_replaces_process(self):
        shell = native.NativeShell("Bash", ("/bin/bash", "-i"))
        with patch.object(sys, "platform", "linux"), patch("os.execv") as execute:
            with self.assertRaises(OSError):
                native.launch_native(shell)
        execute.assert_called_once_with("/bin/bash", shell.argv)

    def test_windows_inherits_console_and_returns_exit_code(self):
        shell = native.NativeShell("PowerShell", ("powershell.exe", "-NoProfile"))
        with patch.object(sys, "platform", "win32"), patch("subprocess.Popen") as popen:
            child = popen.return_value.__enter__.return_value
            child.wait.side_effect = [KeyboardInterrupt(), 7]
            self.assertEqual(native.launch_native(shell), 7)
        popen.assert_called_once_with(shell.argv, shell=False)

    def test_normal_launch_sets_and_restores_shell_hint(self):
        shell = native.NativeShell("Command Prompt", ("cmd.exe", "/D"))
        def probe(selected):
            self.assertEqual(selected, shell)
            self.assertEqual(os.environ[native.ACTIVE_SHELL_ENV], "Command Prompt")
            return 23
        with patch.dict(os.environ, {native.ACTIVE_SHELL_ENV: "Bash"}), patch.object(native, "launch_native", side_effect=probe):
            self.assertEqual(native.launch_selected(shell), 23)
            self.assertEqual(os.environ[native.ACTIVE_SHELL_ENV], "Bash")
        with patch.dict(os.environ), patch.object(native, "launch_native", side_effect=OSError("launch failed")):
            os.environ.pop(native.ACTIVE_SHELL_ENV, None)
            with self.assertRaises(OSError):
                native.launch_selected(shell)
            self.assertNotIn(native.ACTIVE_SHELL_ENV, os.environ)

    def test_default_mode_still_virtual(self):
        with patch.dict(os.environ, {"MOXYSHELL_DEFAULT_MODE": "virtual"}), patch("moxyshell.core.shell.MoxyShell") as virtual, patch.object(native, "launch_native") as launch:
            self.assertEqual(cli.main([]), 0)
            virtual.return_value.run.assert_called_once()
            launch.assert_not_called()

    def test_native_requires_interactive_terminal(self):
        with patch.object(native, "interactive_terminal", return_value=False), \
                patch.object(native, "launch_native") as launch, redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["--native"]), 2)
            launch.assert_not_called()

    def test_native_banner_truthful_and_separate(self):
        shell = native.NativeShell("Bash", ("/bin/bash", "-i"))
        for columns in (20, 54, 80):
            with self.subTest(columns=columns):
                output = io.StringIO()
                with (
                    patch.object(native, "interactive_terminal", return_value=True),
                    patch.object(native, "resolve_native_shell", return_value=shell),
                    patch.object(native, "launch_native", return_value=0),
                    patch("moxyshell.core.shell.MoxyShell") as virtual,
                    patch("moxyshell.ui.terminal.TerminalRenderer.terminal_width", return_value=columns),
                    redirect_stdout(output),
                ):
                    self.assertEqual(cli.main(["--native"]), 0)
                virtual.assert_not_called()
                plain = " ".join(output.getvalue().split())
                self.assertIn("Native / Real system", plain)
                self.assertIn("can change or delete real files", plain)
                self.assertNotIn("Local simulation ready", plain)
                self.assertTrue(all(
                    len(line) <= columns - 1 for line in output.getvalue().splitlines()
                ))

    def test_module_exit_status_when_piped(self):
        result = subprocess.run(
            [sys.executable, "-m", "moxyshell", "--native"],
            input="", text=True, capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("requires an interactive terminal", result.stderr)

    def test_compact_native_skips_host_probe_and_keeps_warning(self):
        shell = native.NativeShell("Bash", ("/bin/bash", "-i"))
        with patch.object(native, "interactive_terminal", return_value=True), \
                patch.object(native, "resolve_native_shell", return_value=shell), \
                patch.object(native, "launch_native", return_value=23) as launch, \
                patch("moxyshell.services.system_info.HostInfo.detect", side_effect=AssertionError("host probe")), \
                patch("moxyshell.ui.terminal.TerminalRenderer.terminal_width", return_value=20), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(["--native", "--compact"]), 23)
            launch.assert_called_once_with(shell)
            self.assertIn("Native / Real system", " ".join(output.getvalue().split()))
            self.assertIn("change or delete real files", " ".join(output.getvalue().split()))
            self.assertTrue(all(len(line) <= 19 for line in output.getvalue().splitlines()))

    def test_compact_not_allowed_in_other_modes(self):
        with patch.dict(os.environ, {"MOXYSHELL_DEFAULT_MODE": "virtual"}):
            for args in (["--compact"], ["--root", "--compact"], ["--virtual", "--compact"], ["--compact", "doctor"]):
                with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                    cli.main(args)
                self.assertEqual(error.exception.code, 2)

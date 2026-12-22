"""Root mode tests never elevate the test runner or start a privileged shell."""
import ctypes
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from moxyshell import cli
from moxyshell.services import native, native_root as root, windows_elevation as win


class RootModeTests(unittest.TestCase):
    def test_root_windows_ignores_environment_system_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "WindowsPowerShell" / "v1.0" / "powershell.exe"
            path.parent.mkdir(parents=True)
            path.touch()
            with patch.dict(os.environ, {"SystemRoot": "wrong"}), patch.object(win, "system_directory", return_value=tmp):
                self.assertEqual(root.resolve_root_shell("win32").argv, (str(path), "-NoLogo", "-NoProfile"))

    def test_root_windows_dispatches_existing_admin_or_uac(self):
        shell = native.NativeShell("PowerShell", ("system-powershell.exe", "-NoLogo", "-NoProfile"))
        with patch.object(root, "resolve_root_shell", return_value=shell), patch.object(win, "is_administrator", return_value=False) as admin, patch.object(win, "run_as_administrator", return_value=7) as elevate, patch.object(native, "launch_native", return_value=3) as launch:
            self.assertEqual(root.launch_root("win32"), 7)
            elevate.assert_called_once_with(shell.argv)
            launch.assert_not_called()
            admin.return_value = True
            self.assertEqual(root.launch_root("win32"), 3)
            launch.assert_called_once_with(shell)
            self.assertEqual(elevate.call_count, 1)

    def test_posix_sudo_explicit_root_and_fixed_executable(self):
        for platform, executable, options in (("linux", "/bin/bash", ("--noprofile", "--norc", "-i")), ("darwin", "/bin/zsh", ("-f", "-i"))):
            with self.subTest(platform=platform), patch("os.access", side_effect=lambda path, _: path in (executable, "/usr/bin/sudo")), patch.object(os, "geteuid", return_value=1000, create=True), patch("os.execv", side_effect=OSError("simulated exec")) as execute:
                with self.assertRaisesRegex(OSError, "simulated exec"):
                    root.launch_root(platform)
                execute.assert_called_once_with("/usr/bin/sudo", ("/usr/bin/sudo", "-H", "-u", "root", "--", executable, *options))

    def test_posix_root_does_not_re_elevate(self):
        with patch("os.access", return_value=True), patch.object(os, "geteuid", return_value=0, create=True), patch.object(native, "launch_native", return_value=8) as launch, patch("os.execv") as execute:
            self.assertEqual(root.launch_root("linux"), 8)
            launch.assert_called_once()
            execute.assert_not_called()

    def test_no_sudo_or_privileged_shell_fails_closed(self):
        with patch("os.access", side_effect=lambda path, _: path == "/bin/bash"), patch.object(os, "geteuid", return_value=1000, create=True), patch("os.execv") as execute:
            with self.assertRaisesRegex(OSError, "sudo is unavailable"):
                root.launch_root("linux")
            execute.assert_not_called()
        with patch("os.access", return_value=False), self.assertRaisesRegex(OSError, "No supported root shell"):
            root.resolve_root_shell("linux")

    def test_cli_noninteractive_and_conflicting_flags(self):
        with patch.object(native, "interactive_terminal", return_value=False), patch.object(root, "launch_root") as launch, redirect_stderr(io.StringIO()) as error:
            self.assertEqual(cli.main(["--root"]), 2)
            self.assertIn("interactive terminal", error.getvalue())
            launch.assert_not_called()
        for args in (["--root", "--virtual"], ["--root", "--native"], ["--root", "doctor"], ["--root", "ai", "hello"]):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                cli.main(args)
            self.assertEqual(error.exception.code, 2)

    def test_cli_reports_request_not_confirmed_elevation(self):
        with patch.object(native, "interactive_terminal", return_value=True), patch.object(root, "launch_root", return_value=9) as launch, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(["--root"]), 9)
            launch.assert_called_once_with()
            self.assertIn("Administrator requested", output.getvalue())
            self.assertIn("OS authorization applies", output.getvalue())
        with patch.object(native, "interactive_terminal", return_value=True), patch.object(root, "launch_root", side_effect=root.ElevationCancelled("cancelled")), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as error:
            self.assertEqual(cli.main(["--root"]), 130)
            self.assertIn("cancelled", error.getvalue())
        with patch.object(native, "interactive_terminal", return_value=True), patch.object(root, "launch_root", side_effect=OSError("denied")), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as error:
            self.assertEqual(cli.main(["--root"]), 1)
            self.assertIn("denied", error.getvalue())


class WindowsElevationTests(unittest.TestCase):
    def _fake_api(self):
        shell, kernel, ole = Mock(), Mock(), Mock()
        ole.CoInitializeEx.return_value = 0
        def execute(pointer):
            info = pointer._obj
            self.assertEqual(info.lpVerb, "runas")
            self.assertEqual(info.lpParameters, "-NoLogo -NoProfile")
            self.assertEqual(info.fMask, 0x540)
            self.assertEqual(info.lpDirectory, self.directory)
            self.assertEqual(info.lpFile, self.path)
            info.hProcess = 123
            return True
        shell.ShellExecuteExW.side_effect = execute
        kernel.WaitForSingleObject.side_effect = [258, KeyboardInterrupt(), 0]
        def exit_code(_handle, pointer):
            pointer._obj.value = 17
            return True
        kernel.GetExitCodeProcess.side_effect = exit_code
        return shell, kernel, ole

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = self.temp.name
        self.path = str(Path(self.directory) / "WindowsPowerShell" / "v1.0" / "powershell.exe")
        self.argv = (self.path, "-NoLogo", "-NoProfile")

    def test_uac_launch_fields_exit_and_cleanup(self):
        shell, kernel, ole = self._fake_api()
        with patch.object(win, "system_directory", return_value=self.directory), patch.object(win, "_dll", side_effect=[shell, kernel, ole]):
            self.assertEqual(win.run_as_administrator(self.argv), 17)
        kernel.CloseHandle.assert_called_once_with(123)
        ole.CoUninitialize.assert_called_once_with()

    def test_uac_cancel_and_cleanup(self):
        shell, kernel, ole = self._fake_api()
        shell.ShellExecuteExW.side_effect = None
        shell.ShellExecuteExW.return_value = False
        with patch.object(win, "system_directory", return_value=self.directory), patch.object(win, "_dll", side_effect=[shell, kernel, ole]), patch.object(ctypes, "get_last_error", return_value=1223, create=True):
            with self.assertRaises(root.ElevationCancelled):
                win.run_as_administrator(self.argv)
        kernel.CloseHandle.assert_not_called()
        ole.CoUninitialize.assert_called_once_with()

    def test_refuses_arbitrary_elevated_command(self):
        with patch.object(win, "system_directory", return_value=self.directory), patch.object(win, "_dll") as api:
            for argv in (("python.exe", "-m", "moxyshell"), (*self.argv, "-Command", "arbitrary")):
                with self.subTest(argv=argv), self.assertRaisesRegex(OSError, "Unsupported administrator shell"):
                    win.run_as_administrator(argv)
            api.assert_not_called()

    @unittest.skipUnless(sys.platform == "win32", "Windows API only")
    def test_real_windows_read_only_probe(self):
        self.assertTrue(Path(win.system_directory()).is_absolute())
        self.assertIsInstance(win.is_administrator(), bool)

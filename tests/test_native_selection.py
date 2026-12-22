"""Native shell selection and opt-in startup settings without real launches."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import native, native_root, windows_elevation


class NativeSelectionTests(unittest.TestCase):
    def test_windows_system_paths_and_pwsh_msi(self):
        with tempfile.TemporaryDirectory() as tmp:
            system = Path(tmp) / "system"
            programs = Path(tmp) / "Program Files"
            paths = {"powershell": system / "WindowsPowerShell" / "v1.0" / "powershell.exe",
                     "cmd": system / "cmd.exe", "pwsh": programs / "PowerShell" / "7" / "pwsh.exe"}
            for path in paths.values():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            with patch.object(windows_elevation, "system_directory", return_value=str(system)), \
                    patch.object(windows_elevation, "program_files_directories", return_value=("relative", str(programs))), \
                    patch.dict(os.environ, {"ProgramFiles": "wrong", "PATH": tmp, "SystemRoot": "wrong"}):
                for name, path in paths.items():
                    with self.subTest(name=name):
                        shell = native.resolve_native_shell("win32", choice=name)
                        expected = ("/D",) if name == "cmd" else ("-NoLogo", "-NoProfile")
                        self.assertEqual(shell.argv, (str(path), *expected))
                        expected = () if name == "cmd" else ("-NoLogo",)
                        self.assertEqual(native.resolve_native_shell("win32", choice=name, profiles=True).argv, (str(path), *expected))

    def test_windows_auto_prefers_powershell_and_falls_back_only_in_auto_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            system = Path(tmp)
            ps = system / "WindowsPowerShell" / "v1.0" / "powershell.exe"
            ps.parent.mkdir(parents=True)
            ps.touch()
            cmd = system / "cmd.exe"
            cmd.touch()
            with patch.object(windows_elevation, "system_directory", return_value=tmp):
                self.assertEqual(native.resolve_native_shell("win32").label, "Windows PowerShell")
                self.assertEqual(native.resolve_native_shell("win32", choice="cmd").label, "Command Prompt")
                ps.unlink()
                self.assertEqual(native.resolve_native_shell("win32").label, "Command Prompt")
                with self.assertRaisesRegex(OSError, "unavailable.*powershell"):
                    native.resolve_native_shell("win32", choice="powershell")

    def test_posix_auto_checks_known_locations_before_fallback(self):
        for platform, preferred in (("linux", "/usr/bin/bash"), ("darwin", "/usr/local/bin/zsh")):
            with self.subTest(platform=platform), patch("os.path.isfile", side_effect=lambda path: path in (preferred, "/bin/sh")), patch("os.access", return_value=True):
                self.assertEqual(native.resolve_native_shell(platform).argv[0], preferred)
        with patch("os.path.isfile", side_effect=lambda path: path == "/usr/bin/sh"), patch("os.access", return_value=True):
            self.assertEqual(native.resolve_native_shell("linux").argv[0], "/usr/bin/sh")
        with patch("os.path.isfile", return_value=False), patch("os.access", return_value=True), self.assertRaisesRegex(OSError, "No supported"):
            native.resolve_native_shell("linux")

    @unittest.skipUnless(sys.platform == "win32", "Windows API only")
    def test_real_windows_known_folder_probe(self):
        paths = windows_elevation.program_files_directories()
        self.assertTrue(paths)
        self.assertTrue(all(Path(path).is_absolute() for path in paths))

    def test_windows_requested_missing_shell_never_searches_path_or_falls_back(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(windows_elevation, "program_files_directories", return_value=()), patch.dict(os.environ, {"ProgramFiles": tmp, "PATH": tmp}):
            (Path(tmp) / "pwsh.exe").touch()
            with self.assertRaisesRegex(OSError, "unavailable.*pwsh"):
                native.resolve_native_shell("win32", choice="pwsh")
            with self.assertRaisesRegex(OSError, "unavailable.*bash"):
                native.resolve_native_shell("win32", choice="bash")

    def test_posix_explicit_named_shells_and_profiles(self):
        for platform in ("linux", "darwin"):
            for name, executable, no_profiles, profiles in (
                ("bash", "/bin/bash", ("--noprofile", "--norc", "-i"), ("-i",)),
                ("zsh", "/usr/bin/zsh", ("-f", "-i"), ("-i",)),
                ("sh", "/bin/sh", ("-i",), ("-i",)),
                ("pwsh", "/usr/local/bin/pwsh", ("-NoLogo", "-NoProfile"), ("-NoLogo",)),
            ):
                with self.subTest(platform=platform, name=name), patch("os.path.isfile", side_effect=lambda path: path == executable), patch("os.access", return_value=True):
                    self.assertEqual(native.resolve_native_shell(platform, choice=name).argv, (executable, *no_profiles))
                    self.assertEqual(native.resolve_native_shell(platform, choice=name, profiles=True).argv, (executable, *profiles))
        with patch("os.path.isfile", return_value=False), self.assertRaisesRegex(OSError, "unavailable.*pwsh"):
            native.resolve_native_shell("linux", choice="pwsh")

    def test_rejects_arbitrary_commands_paths_and_unsupported_platform(self):
        for name in ("bash -c anything", "/bin/bash", "", "cmd.exe"):
            with self.subTest(name=name), self.assertRaisesRegex(OSError, "Invalid native shell selection"):
                native.resolve_native_shell("linux", choice=name)
        with self.assertRaisesRegex(OSError, "unavailable.*cmd"):
            native.resolve_native_shell("linux", choice="cmd")
        with self.assertRaisesRegex(OSError, "unavailable.*bash"):
            native.resolve_native_shell("unknown", choice="bash")

    def test_cli_choice_overrides_environment_and_profiles_are_opt_in(self):
        shell = native.NativeShell("PowerShell 7", ("/fixed/pwsh", "-NoLogo"))
        with patch.dict(os.environ, {"MOXYSHELL_NATIVE_SHELL": "cmd", "MOXYSHELL_DEFAULT_MODE": "virtual"}), \
                patch.object(native, "interactive_terminal", return_value=True), \
                patch.object(native, "resolve_native_shell", return_value=shell) as resolve, \
                patch.object(native, "launch_native", return_value=7) as launch, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(["--native", "--shell", "pwsh", "--profiles"]), 7)
            resolve.assert_called_once_with(choice="pwsh", profiles=True)
            launch.assert_called_once_with(shell)
            self.assertIn("startup settings are enabled", output.getvalue())
            resolve.reset_mock()
            self.assertEqual(cli.main(["--native"]), 7)
            resolve.assert_called_once_with(choice="cmd", profiles=False)

    def test_default_native_mode_override_and_subcommands_remain_independent(self):
        shell = native.NativeShell("Command Prompt", ("/fixed/cmd.exe", "/D"))
        with patch.dict(os.environ, {"MOXYSHELL_DEFAULT_MODE": "native", "MOXYSHELL_NATIVE_SHELL": "cmd"}), \
                patch.object(native, "interactive_terminal", return_value=True), \
                patch.object(native, "resolve_native_shell", return_value=shell) as resolve, \
                patch.object(native, "launch_native", return_value=4) as launch, \
                patch("moxyshell.core.shell.MoxyShell") as virtual, redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main([]), 4)
            resolve.assert_called_once_with(choice="cmd", profiles=False)
            self.assertEqual(cli.main(["--virtual"]), 0)
            virtual.return_value.run.assert_called_once()
            with patch("moxyshell.services.doctor.report", return_value="offline report"):
                self.assertEqual(cli.main(["doctor"]), 0)
            launch.assert_called_once_with(shell)

    def test_root_ignores_environment_native_selection_and_rejects_options(self):
        with patch.dict(os.environ, {"MOXYSHELL_DEFAULT_MODE": "native", "MOXYSHELL_NATIVE_SHELL": "pwsh"}), \
                patch.object(native, "interactive_terminal", return_value=True), \
                patch.object(native_root, "launch_root", return_value=0) as root, \
                patch.object(native, "launch_native") as launch, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["--root"]), 0)
            root.assert_called_once_with()
            launch.assert_not_called()
            for args in (["--root", "--shell", "cmd"], ["--root", "--profiles"], ["--virtual", "--profiles"], ["--shell", "cmd", "doctor"]):
                with self.subTest(args=args), self.assertRaises(SystemExit) as error:
                    cli.main(args)
                self.assertEqual(error.exception.code, 2)
            self.assertEqual(root.call_count, 1)

    def test_invalid_preferences_fail_closed_and_no_native_mode_without_opt_in(self):
        with patch.dict(os.environ, {"MOXYSHELL_DEFAULT_MODE": "invalid"}), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main([])
        with patch.dict(os.environ, {"MOXYSHELL_DEFAULT_MODE": "virtual"}), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["--shell", "pwsh"])
        with patch.dict(os.environ, {"MOXYSHELL_DEFAULT_MODE": "native"}), patch.object(native, "interactive_terminal", return_value=False), patch.object(native, "launch_native") as launch, redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main([]), 2)
            launch.assert_not_called()

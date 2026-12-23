"""Explicit, interactive handoff to a real operating-system shell."""

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class NativeShell:
    label: str
    argv: tuple[str, ...]


SHELL_CHOICES = ("auto", "powershell", "pwsh", "cmd", "bash", "zsh", "sh")
ACTIVE_SHELL_ENV = "MOXYSHELL_ACTIVE_SHELL"


def launch_selected(shell):
    """Share a non-authoritative shell-family hint with unprivileged children."""
    previous = os.environ.get(ACTIVE_SHELL_ENV)
    os.environ[ACTIVE_SHELL_ENV] = shell.label
    try:
        return launch_native(shell)
    finally:
        if previous is None:
            os.environ.pop(ACTIVE_SHELL_ENV, None)
        else:
            os.environ[ACTIVE_SHELL_ENV] = previous


def _shell_for(name, path, profiles):
    labels = {"powershell": "Windows PowerShell", "pwsh": "PowerShell 7", "cmd": "Command Prompt",
              "bash": "Bash", "zsh": "Zsh", "sh": "POSIX sh"}
    if name in ("powershell", "pwsh"):
        options = ("-NoLogo",) if profiles else ("-NoLogo", "-NoProfile")
    elif name == "cmd":
        options = () if profiles else ("/D",)
    elif name == "bash":
        options = ("-i",) if profiles else ("--noprofile", "--norc", "-i")
    elif name == "zsh":
        options = ("-i",) if profiles else ("-f", "-i")
    else:
        # POSIX sh implementations may read ENV; no portable no-profile switch.
        options = ("-i",)
    return NativeShell(labels[name], (str(path), *options))


def _windows_candidates(name):
    if name == "pwsh":
        # Standard MSI installation locations. No search of cwd, PATH or env paths.
        from moxyshell.services import windows_elevation
        for directory in windows_elevation.program_files_directories():
            root = Path(directory)
            if root.is_absolute():
                yield root / "PowerShell" / "7" / "pwsh.exe"
    elif name in ("powershell", "cmd"):
        from moxyshell.services import windows_elevation
        root = Path(windows_elevation.system_directory())
        if not root.is_absolute():
            raise OSError("Invalid Windows system directory")
        yield (root / "WindowsPowerShell" / "v1.0" / "powershell.exe"
               if name == "powershell" else root / "cmd.exe")


def resolve_native_shell(platform_name=None, *, choice="auto", profiles=False):
    """Resolve fixed shell families; never interpret arbitrary paths or commands."""
    platform_name = sys.platform if platform_name is None else platform_name
    if choice not in SHELL_CHOICES:
        raise OSError("Invalid native shell selection; choose auto, powershell, pwsh, cmd, bash, zsh or sh")
    if platform_name == "win32":
        names = ("powershell", "cmd") if choice == "auto" else (choice,)
        for name in names:
            for path in _windows_candidates(name):
                if path.is_file():
                    return _shell_for(name, path, profiles)
    elif platform_name == "darwin" or platform_name.startswith("linux"):
        names = (("zsh", "sh") if platform_name == "darwin" else ("bash", "sh")) if choice == "auto" else (choice,)
        directories = ("/bin", "/usr/bin", "/usr/local/bin")
        if platform_name == "darwin":
            directories += ("/opt/homebrew/bin",)
        for name in names:
            if name not in ("bash", "zsh", "sh", "pwsh"):
                continue
            for directory in directories:
                path = directory + "/" + name
                if os.path.isfile(path) and os.access(path, os.X_OK):
                    return _shell_for(name, path, profiles)
    if choice == "auto":
        raise OSError("No supported native shell found")
    raise OSError(f"Requested native shell is unavailable on this system: {choice}")


def interactive_terminal():
    try:
        return sys.stdin.isatty() and sys.stdout.isatty()
    except (AttributeError, OSError, ValueError):
        return False


def launch_native(shell):
    """Use inherited terminal and cwd; do not interpret user text in Python."""
    if sys.platform == "win32":
        with subprocess.Popen(shell.argv, shell=False) as child:
            while True:
                try:
                    return child.wait()
                except KeyboardInterrupt:
                    # The attached native shell handles console Ctrl+C itself.
                    continue
    # Replacing the process preserves POSIX terminal foreground/job control.
    os.execv(shell.argv[0], shell.argv)
    raise OSError("Native shell did not start")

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


def resolve_native_shell(platform_name=None):
    platform_name = sys.platform if platform_name is None else platform_name
    if platform_name == "win32":
        root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
        if not root.is_absolute():
            raise OSError("Invalid Windows system directory")
        path = root / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        if path.is_file():
            return NativeShell("Windows PowerShell", (str(path), "-NoLogo", "-NoProfile"))
    elif platform_name == "darwin":
        if os.access("/bin/zsh", os.X_OK):
            return NativeShell("Zsh", ("/bin/zsh", "-f", "-i"))
        if os.access("/bin/sh", os.X_OK):
            return NativeShell("POSIX sh", ("/bin/sh", "-i"))
    elif platform_name.startswith("linux"):
        if os.access("/bin/bash", os.X_OK):
            return NativeShell("Bash", ("/bin/bash", "--noprofile", "--norc", "-i"))
        if os.access("/bin/sh", os.X_OK):
            return NativeShell("POSIX sh", ("/bin/sh", "-i"))
    raise OSError("No supported native shell found")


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
                    # The attached PowerShell handles console Ctrl+C itself.
                    continue
    # Replacing the process preserves POSIX terminal foreground/job control.
    os.execv(shell.argv[0], shell.argv)
    raise OSError("Native shell did not start")

"""Explicit root/administrator shell handoff; never elevate MOXYSHELL Python."""
import os
import sys
from pathlib import Path

from moxyshell.services import native


class ElevationCancelled(OSError):
    """The human declined the operating system's elevation prompt."""


def resolve_root_shell(platform_name=None):
    platform_name = sys.platform if platform_name is None else platform_name
    if platform_name == "win32":
        from moxyshell.services import windows_elevation
        # Do not trust PATH or environment-provided SystemRoot for elevation.
        directory = Path(windows_elevation.system_directory())
        path = directory / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        if directory.is_absolute() and path.is_file():
            return native.NativeShell("Windows PowerShell", (str(path), "-NoLogo", "-NoProfile"))
    elif platform_name == "darwin":
        if os.access("/bin/zsh", os.X_OK):
            return native.NativeShell("Zsh", ("/bin/zsh", "-f", "-i"))
    elif platform_name.startswith("linux"):
        if os.access("/bin/bash", os.X_OK):
            return native.NativeShell("Bash", ("/bin/bash", "--noprofile", "--norc", "-i"))
    # Do not silently fall back to shells with unknown profile behavior.
    raise OSError("No supported root shell found")


def launch_root(platform_name=None):
    """Delegate elevation to the OS; never run user or AI text as an argument."""
    platform_name = sys.platform if platform_name is None else platform_name
    shell = resolve_root_shell(platform_name)
    if platform_name == "win32":
        from moxyshell.services import windows_elevation
        if windows_elevation.is_administrator():
            return native.launch_native(shell)
        # Start only the OS shell, not the Python executable or this repository.
        return windows_elevation.run_as_administrator(shell.argv)
    if os.geteuid() == 0:
        return native.launch_native(shell)
    for sudo in ("/usr/bin/sudo", "/bin/sudo"):
        if os.access(sudo, os.X_OK):
            # Let sudo enforce authentication, authorization and environment policy.
            os.execv(sudo, (sudo, "-H", "-u", "root", "--", *shell.argv))
            raise OSError("sudo did not start")
    raise OSError("sudo is unavailable; contact your system administrator")

"""Read-only host diagnostics for the startup banner."""

import os
import platform
import struct
from dataclasses import dataclass


def _probe(function, default="Unknown"):
    """A missing or unsupported host probe must not prevent startup."""
    try:
        value = function()
    except (OSError, RuntimeError, ValueError, NotImplementedError):
        return default
    return value if value else default


def _safe_text(value):
    # Host strings are display data, not terminal escape sequences.
    if not isinstance(value, str):
        return "Unknown"
    value = "".join(
        char if 32 <= ord(char) <= 126 else " " for char in value[:160]
    )
    return " ".join(value.split())[:80] or "Unknown"


@dataclass(frozen=True)
class HostInfo:
    os_name: str
    architecture: str
    python_runtime: str
    logical_cpus: int | None

    @classmethod
    def detect(cls):
        system = _safe_text(_probe(platform.system))
        release = _safe_text(_probe(platform.release))

        if system == "Darwin":
            version = _safe_text(_probe(lambda: platform.mac_ver()[0]))
            os_name = (
                f"macOS {version}" if version != "Unknown"
                else "macOS"
            )
        elif release == "Unknown":
            os_name = system
        else:
            os_name = f"{system} {release}"

        architecture = _safe_text(_probe(platform.machine))
        implementation = _safe_text(_probe(platform.python_implementation))
        version = _safe_text(_probe(platform.python_version))
        bits = struct.calcsize("P") * 8
        count = _probe(os.cpu_count, default=None)
        if type(count) is not int or count <= 0:
            count = None

        return cls(
            os_name=_safe_text(os_name),
            architecture=architecture,
            python_runtime=f"{implementation} {version} ({bits}-bit)",
            logical_cpus=count,
        )

    def rows(self):
        return (
            ("Host OS", self.os_name),
            ("Host Arch", self.architecture),
            ("Python", self.python_runtime),
            (
                "Host CPUs",
                f"{self.logical_cpus} logical" if self.logical_cpus is not None
                else "Unknown",
            ),
        )

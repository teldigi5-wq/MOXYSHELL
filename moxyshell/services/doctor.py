"""Explicit offline diagnostics for this process, not its child workloads."""
import os
import sys
import time

from moxyshell.services.system_info import HostInfo


def peak_memory_bytes():
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class Counters(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    *[(name, ctypes.c_size_t) for name in (
                        "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                        "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                        "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage",
                    )],
                ]

            current = ctypes.windll.kernel32.GetCurrentProcess
            current.restype = wintypes.HANDLE
            query = ctypes.windll.psapi.GetProcessMemoryInfo
            query.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
            query.restype = wintypes.BOOL
            counters = Counters()
            counters.cb = ctypes.sizeof(counters)
            if query(current(), ctypes.byref(counters), counters.cb):
                return int(counters.PeakWorkingSetSize) or None
        elif sys.platform in ("linux", "darwin"):
            import resource
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            return int(peak * (1024 if sys.platform == "linux" else 1)) or None
    except (ImportError, OSError, AttributeError, ValueError):
        pass
    return None


def report():
    rows = ["MOXYSHELL DIAGNOSTICS", ""]
    if os.environ.get("MOXYSHELL_HIDE_HOST_INFO") != "1":
        rows.extend(f"{name:<20}: {value}" for name, value in HostInfo.detect().rows())
    else:
        rows.append("Host details hidden.")
    memory = peak_memory_bytes()
    rows.extend([
        f"Process peak RAM    : {memory / 1048576:.2f} MiB" if memory is not None else "Process peak RAM    : Unknown",
        f"Process CPU time    : {time.process_time():.3f} s",
        "GPU required        : No (terminal and remote AI)",
        "AI connectivity     : Not checked (offline diagnostic)",
        "",
        "Measurements cover this process only, not Ollama or native child commands.",
        "Peak RAM and cumulative CPU time are not idle usage benchmarks.",
    ])
    return "\n".join(rows)


def metrics():
    """Versioned, offline process metrics for machine-readable diagnostics."""
    host = None
    if os.environ.get("MOXYSHELL_HIDE_HOST_INFO") != "1":
        host = dict(HostInfo.detect().rows())
    return {
        "schema_version": 1,
        "host": host,
        "process_peak_ram_bytes": peak_memory_bytes(),
        "process_cpu_seconds": time.process_time(),
        "ai_connectivity": "not_checked",
    }

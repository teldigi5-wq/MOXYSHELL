"""Explicit read-only system snapshot; no AI, telemetry, or automatic GPU executable."""
import csv
import ctypes
import io
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from moxyshell.ui.safe_text import safe_terminal_text

MAX_PROCESSES_SCANNED = 4096
MAX_LISTED = 50
MIB = 1024 ** 2
GIB = 1024 ** 3


class MonitorError(ValueError):
    pass


def _read(path, maximum):
    with open(path, "rb") as file:
        data = file.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("Probe input too large")
    return data.decode("utf-8", errors="replace")


def linux_cpu(text):
    fields = text.splitlines()[0].split()
    if len(fields) < 9 or fields[0] != "cpu":
        raise ValueError("Unexpected CPU counters")
    # guest/guest_nice are already included in user/nice.
    values = [int(v) for v in fields[1:9]]
    if any(v < 0 for v in values):
        raise ValueError("Negative CPU counters")
    return sum(values), values[3] + values[4]


def linux_memory(text):
    values = {}
    for line in text.splitlines():
        key, _, rest = line.partition(":")
        if key in ("MemTotal", "MemAvailable"):
            parts = rest.split()
            if len(parts) != 2 or parts[1] != "kB" or key in values:
                raise ValueError("Unexpected memory counters")
            values[key] = int(parts[0]) * 1024
    return memory_values(values["MemTotal"], values["MemAvailable"])


def memory_values(total, available):
    if total <= 0 or not 0 <= available <= total:
        raise ValueError("Invalid memory values")
    return {"total_bytes": total, "available_bytes": available,
            "used_bytes": total - available,
            "used_percent": round(100 * (total - available) / total, 2)}


def cpu_percent(first, second):
    total = second[0] - first[0]
    idle = second[1] - first[1]
    if total <= 0 or not 0 <= idle <= total:
        return None
    return round(100 * (total - idle) / total, 2)


def _windows_cpu():
    from ctypes import wintypes as w
    dll = ctypes.WinDLL("kernel32", use_last_error=True)
    query = dll.GetSystemTimes
    query.argtypes = [ctypes.POINTER(w.FILETIME)] * 3
    query.restype = w.BOOL
    idle, kernel, user = w.FILETIME(), w.FILETIME(), w.FILETIME()
    if not query(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        raise OSError("GetSystemTimes unavailable")
    def ticks(value):
        return (value.dwHighDateTime << 32) | value.dwLowDateTime
    # Windows kernel time already includes idle time.
    return ticks(kernel) + ticks(user), ticks(idle)


def _windows_memory():
    from ctypes import wintypes as w

    class Status(ctypes.Structure):
        _fields_ = [("dwLength", w.DWORD), ("dwMemoryLoad", w.DWORD),
                    *[(name, ctypes.c_ulonglong) for name in
                      ("ullTotalPhys", "ullAvailPhys", "ullTotalPageFile",
                       "ullAvailPageFile", "ullTotalVirtual", "ullAvailVirtual",
                       "ullAvailExtendedVirtual")]]
    query = ctypes.WinDLL("kernel32", use_last_error=True).GlobalMemoryStatusEx
    query.argtypes = [ctypes.POINTER(Status)]
    query.restype = w.BOOL
    status = Status()
    status.dwLength = ctypes.sizeof(status)
    if not query(ctypes.byref(status)):
        raise OSError("GlobalMemoryStatusEx unavailable")
    return memory_values(status.ullTotalPhys, status.ullAvailPhys)


def _safe_proc_name(name):
    return safe_terminal_text(name[:160], single_line=True) or "(unknown)"


def _linux_processes():
    rows = []
    with os.scandir("/proc") as entries:
        for entry in entries:
            if not entry.name.isascii() or not entry.name.isdecimal():
                continue
            if len(rows) >= MAX_PROCESSES_SCANNED:
                return rows, False
            pid = int(entry.name)
            name, rss = "(unavailable)", None
            try:
                status = _read(Path("/proc") / entry.name / "status", 16384)
                for line in status.splitlines():
                    if line.startswith("Name:"):
                        name = _safe_proc_name(line.partition(":")[2].strip())
                    elif line.startswith("VmRSS:"):
                        fields = line.split()
                        if len(fields) == 3 and fields[2] == "kB":
                            rss = int(fields[1]) * 1024
                            if rss < 0:
                                rss = None
            except (OSError, ValueError):
                pass  # Exited, unreadable, or not a user-memory process.
            rows.append({"pid": pid, "name": name, "resident_bytes": rss})
    return rows, True


def _windows_processes():
    from ctypes import wintypes as w

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", w.DWORD), ("cntUsage", w.DWORD),
                    ("th32ProcessID", w.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", w.DWORD), ("cntThreads", w.DWORD),
                    ("th32ParentProcessID", w.DWORD), ("pcPriClassBase", w.LONG),
                    ("dwFlags", w.DWORD), ("szExeFile", w.WCHAR * 260)]

    class Counters(ctypes.Structure):
        _fields_ = [("cb", w.DWORD), ("PageFaultCount", w.DWORD),
                    *[(name, ctypes.c_size_t) for name in
                      ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                       "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                       "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]]

    dll = ctypes.WinDLL("kernel32", use_last_error=True)
    create, first, next_entry, close, open_process = (
        dll.CreateToolhelp32Snapshot, dll.Process32FirstW, dll.Process32NextW,
        dll.CloseHandle, dll.OpenProcess)
    create.argtypes, create.restype = [w.DWORD, w.DWORD], w.HANDLE
    first.argtypes, first.restype = [w.HANDLE, ctypes.POINTER(Entry)], w.BOOL
    next_entry.argtypes, next_entry.restype = first.argtypes, w.BOOL
    close.argtypes, close.restype = [w.HANDLE], w.BOOL
    open_process.argtypes, open_process.restype = [w.DWORD, w.BOOL, w.DWORD], w.HANDLE
    memory = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    memory.argtypes, memory.restype = [w.HANDLE, ctypes.POINTER(Counters), w.DWORD], w.BOOL
    snapshot = create(0x00000002, 0)  # TH32CS_SNAPPROCESS only
    if snapshot == ctypes.c_void_p(-1).value or not snapshot:
        raise OSError("Process snapshot unavailable")
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(entry)
        if not first(snapshot, ctypes.byref(entry)):
            raise OSError("Process enumeration unavailable")
        rows = []
        while True:
            pid = int(entry.th32ProcessID)
            rss = None
            handle = open_process(0x1000, False, pid)  # query limited information
            if handle:
                try:
                    counters = Counters()
                    counters.cb = ctypes.sizeof(counters)
                    if memory(handle, ctypes.byref(counters), counters.cb):
                        rss = int(counters.WorkingSetSize)
                finally:
                    close(handle)
            rows.append({"pid": pid, "name": _safe_proc_name(entry.szExeFile), "resident_bytes": rss})
            if not next_entry(snapshot, ctypes.byref(entry)):
                return rows, ctypes.get_last_error() == 18  # ERROR_NO_MORE_FILES
            if len(rows) >= MAX_PROCESSES_SCANNED:
                return rows, False
    finally:
        close(snapshot)


def _probe(fn):
    try:
        return fn()
    except (OSError, ValueError, KeyError, IndexError, AttributeError, NotImplementedError):
        return None


def parse_nvidia(data):
    if len(data) > 16384:
        raise ValueError("GPU output too large")
    rows = []
    for row in csv.reader(io.StringIO(data.decode("utf-8")), strict=True):
        if len(row) != 4 or len(rows) >= 32:
            raise ValueError("Unexpected GPU output")
        name, use, total, used = (part.strip() for part in row)
        def metric(text):
            if text in ("[N/A]", "N/A", "[Not Supported]"):
                return None
            value = float(text)
            if not math.isfinite(value) or value < 0:
                raise ValueError("Invalid GPU value")
            return value
        utilization, capacity, occupied = map(metric, (use, total, used))
        if ((utilization is not None and utilization > 100)
                or (capacity is not None and occupied is not None and occupied > capacity)):
            raise ValueError("Invalid GPU counters")
        rows.append({"name": _safe_proc_name(name), "utilization_percent": utilization,
                     "vram_total_bytes": None if capacity is None else int(capacity * MIB),
                     "vram_used_bytes": None if occupied is None else int(occupied * MIB)})
    return rows or None


def _gpu_path(value):
    path = Path(value)
    if not path.is_absolute() or path.name.lower() not in ("nvidia-smi", "nvidia-smi.exe"):
        raise MonitorError("Supply the absolute path to a trusted nvidia-smi executable")
    try:
        path = path.resolve(strict=True)
        if not path.is_file() or path.name.lower() not in ("nvidia-smi", "nvidia-smi.exe"):
            raise MonitorError("Invalid nvidia-smi executable")
    except (OSError, RuntimeError):
        raise MonitorError("nvidia-smi executable unavailable") from None
    return path


def _nvidia(path):
    try:
        result = subprocess.run(
            [str(path), "--query-gpu=name,utilization.gpu,memory.total,memory.used",
             "--format=csv,noheader,nounits"],
            shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=5, check=True,
        )
        return parse_nvidia(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError, OverflowError, csv.Error):
        return None


def snapshot(*, interval=0.5, path=".", processes=0, nvidia_smi=None):
    if type(interval) not in (int, float) or not math.isfinite(interval) or not 0.1 <= interval <= 5:
        raise MonitorError("CPU sampling interval must be 0.1–5 seconds")
    if type(processes) is not int or not 0 <= processes <= MAX_LISTED:
        raise MonitorError("Process list size must be 0–50")
    gpu_path = _gpu_path(nvidia_smi) if nvidia_smi is not None else None
    if sys.platform == "win32":
        cpu, mem, procs = _windows_cpu, _windows_memory, _windows_processes
        source = "Windows system APIs"
    elif sys.platform.startswith("linux"):
        cpu = lambda: linux_cpu(_read("/proc/stat", 1024 * 1024))
        mem = lambda: linux_memory(_read("/proc/meminfo", 65536))
        procs = _linux_processes
        source = "Linux procfs"
    else:
        cpu = mem = procs = lambda: None
        source = "Unavailable on this platform"
    first = _probe(cpu)
    start = time.monotonic()
    if first is not None:
        time.sleep(interval)
    second = _probe(cpu) if first is not None else None
    elapsed = time.monotonic() - start
    ram = _probe(mem)
    disk = _probe(lambda: shutil.disk_usage(path))
    if disk is not None:
        disk = {"total_bytes": disk.total, "used_bytes": disk.used, "free_bytes": disk.free}
    process_info = None
    if processes:
        result = _probe(procs)
        if result is not None:
            rows, complete = result
            rows.sort(key=lambda row: (row["resident_bytes"] is None,
                                       -(row["resident_bytes"] or 0), row["pid"]))
            process_info = {"scanned": len(rows), "enumeration_complete": complete,
                            "memory_available": sum(row["resident_bytes"] is not None for row in rows),
                            "entries": rows[:processes]}
    return {"schema_version": 1, "source": source,
            "cpu": {"logical_count": os.cpu_count(),
                    "used_percent": cpu_percent(first, second) if first is not None and second is not None else None,
                    "sample_seconds": round(elapsed, 3) if second is not None else None},
            "memory": ram, "disk": disk,
            "processes": process_info, "processes_requested": processes,
            "gpu": _nvidia(gpu_path) if gpu_path else None, "gpu_requested": gpu_path is not None}


def _gib(value):
    return "Unavailable" if value is None else f"{value / GIB:.2f} GiB"


def _mib(value):
    return "Unavailable" if value is None else f"{value / MIB:.2f} MiB"


def _percent(value):
    return "Unavailable" if value is None else f"{value:.2f}%"


def render(data):
    cpu, mem, disk = data["cpu"], data["memory"], data["disk"]
    lines = ["MOXYSHELL SYSTEM MONITOR (read-only snapshot)", f"Source: {data['source']}",
             f"Logical CPUs: {cpu['logical_count'] or 'Unavailable'}",
             f"CPU usage: {_percent(cpu['used_percent'])}"]
    if cpu["sample_seconds"] is not None:
        lines.append(f"CPU sample: {cpu['sample_seconds']:.3f} s")
    lines.append("RAM: " + (f"{_gib(mem['used_bytes'])} used / {_gib(mem['total_bytes'])} total "
                            f"({_percent(mem['used_percent'])}); {_gib(mem['available_bytes'])} available"
                            if mem else "Unavailable"))
    lines.append("Selected filesystem: " + (f"{_gib(disk['free_bytes'])} free / {_gib(disk['total_bytes'])} total"
                                           if disk else "Unavailable"))
    if data["processes"]:
        info = data["processes"]
        lines.append(f"Processes: {info['scanned']} scanned; memory readable for {info['memory_available']}; "
                     f"enumeration {'complete' if info['enumeration_complete'] else 'partial'}")
        for row in info["entries"]:
            lines.append(f"  {row['pid']:>7} | {_mib(row['resident_bytes']):>14} | {row['name']}")
    else:
        lines.append("Processes: " + ("Unavailable" if data["processes_requested"] else "Not requested"))
    if data["gpu"]:
        for gpu in data["gpu"]:
            lines.append(f"GPU: {gpu['name']} | utilization {_percent(gpu['utilization_percent'])} | "
                         f"VRAM {_gib(gpu['vram_used_bytes'])} / {_gib(gpu['vram_total_bytes'])}")
    else:
        lines.append("NVIDIA GPU: " + ("Unavailable" if data["gpu_requested"] else "Not requested"))
    lines.append("System snapshot, not MOXYSHELL-only usage. No AI requests or uploads.")
    return "\n".join(lines)

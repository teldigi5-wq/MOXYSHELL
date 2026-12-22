"""Offline fresh-process diagnostics benchmark; no model or network requests."""
import json
import math
import os
import statistics
import subprocess
import sys
import time


class BenchmarkError(Exception):
    pass


def _numeric(value):
    return type(value) in (int, float) and 0 <= value <= 10**9 and math.isfinite(value)


def _sample():
    env = os.environ.copy()
    env["MOXYSHELL_HIDE_HOST_INFO"] = "1"
    started = time.perf_counter()
    try:
        result = subprocess.run(
            [sys.executable, "-E", "-B", "-m", "moxyshell", "doctor", "--json"],
            stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=15, check=True,
        )
        elapsed = time.perf_counter() - started
        if len(result.stdout) > 16384:
            raise BenchmarkError("Benchmark child returned excessive output")
        data = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        raise BenchmarkError("Offline benchmark child failed or timed out") from None
    if (not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1
            or data.get("host", False) is not None or data.get("ai_connectivity") != "not_checked"
            or not _numeric(elapsed) or not _numeric(data.get("process_cpu_seconds"))):
        raise BenchmarkError("Benchmark child returned invalid metrics")
    memory = data.get("process_peak_ram_bytes")
    if "process_peak_ram_bytes" not in data or (memory is not None and (type(memory) is not int or memory <= 0)):
        raise BenchmarkError("Benchmark child returned invalid memory metrics")
    return elapsed, data["process_cpu_seconds"], memory


def measure(samples=5):
    if type(samples) is not int or not 3 <= samples <= 20:
        raise BenchmarkError("Benchmark sample count must be 3–20")
    results = [_sample() for _ in range(samples)]
    wall, cpu, memory = zip(*results)
    available = [value for value in memory if value is not None]
    return {
        "schema_version": 1,
        "workload": "fresh Python process: moxyshell doctor --json (host probes hidden)",
        "samples": samples,
        "wall_seconds": {"min": min(wall), "median": statistics.median(wall), "max": max(wall)},
        "process_cpu_seconds_median": statistics.median(cpu),
        "process_peak_ram_bytes_max": max(available) if available else None,
        "memory_samples": len(available),
        "ai_requests": 0,
    }


def render(data):
    wall = data["wall_seconds"]
    peak = data["process_peak_ram_bytes_max"]
    return "\n".join([
        "MOXYSHELL OFFLINE BENCHMARK",
        "Workload: " + data["workload"],
        f"Samples                : {data['samples']}",
        f"Wall time (min/med/max) : {wall['min']*1000:.1f} / {wall['median']*1000:.1f} / {wall['max']*1000:.1f} ms",
        f"Process CPU median     : {data['process_cpu_seconds_median']*1000:.1f} ms",
        "Process peak RAM max   : " + (f"{peak/1048576:.2f} MiB" if peak is not None else "Unavailable"),
        f"Memory samples         : {data['memory_samples']}/{data['samples']}",
        "AI requests            : 0",
        "",
        "Wall time includes process launch, imports, diagnostics and exit.",
        "CPU/RAM samples cover the child diagnostic process up to its measurement point.",
        "Not an idle, interactive-shell or model-inference benchmark.",
    ])

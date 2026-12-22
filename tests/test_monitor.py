"""Read-only host probe parsing and CLI behavior, including an actual snapshot."""
import io
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import monitor as m


class MonitorTests(unittest.TestCase):
    def test_cpu_guest_excluded(self):
        self.assertEqual(m.linux_cpu("cpu 10 2 3 40 5 6 7 8 9 10\ncpu0 0"), (81, 45))

    def test_cpu_percent_and_invalid_counters(self):
        self.assertEqual(m.cpu_percent((100, 60), (200, 135)), 25)
        for second in ((100, 60), (90, 60), (200, 59), (200, 161)):
            self.assertIsNone(m.cpu_percent((100, 60), second))

    def test_bad_cpu(self):
        for text in ("", "cpu0 1 2 3 4 5 6 7 8", "cpu 1 2", "cpu -1 2 3 4 5 6 7 8"):
            with self.subTest(text=text), self.assertRaises((ValueError, IndexError)):
                m.linux_cpu(text)

    def test_linux_memory(self):
        self.assertEqual(m.linux_memory("MemTotal: 1000 kB\nMemAvailable: 250 kB\nMemFree: 5 kB"),
                         {"total_bytes": 1024000, "available_bytes": 256000,
                          "used_bytes": 768000, "used_percent": 75.0})

    def test_no_estimated_memory_on_missing_available(self):
        for text in ("MemTotal: 1 kB", "MemTotal: 1 kB\nMemAvailable: 2 kB",
                     "MemTotal: 1 MB\nMemAvailable: 0 kB",
                     "MemTotal: 1 kB\nMemTotal: 1 kB\nMemAvailable: 0 kB"):
            with self.subTest(text=text), self.assertRaises((ValueError, KeyError)):
                m.linux_memory(text)

    def test_gpu_csv_and_units(self):
        rows = m.parse_nvidia(b'"GPU, Laptop", 42, 6144, 1024\nGPU2, [N/A], N/A, N/A\n')
        self.assertEqual(rows[0], {"name": "GPU, Laptop", "utilization_percent": 42.0,
                                  "vram_total_bytes": 6144 * m.MIB, "vram_used_bytes": 1024 * m.MIB})
        self.assertIsNone(rows[1]["vram_used_bytes"])

    def test_gpu_invalid_output(self):
        for data in (b"GPU,101,100,10", b"GPU,0,10,11", b"GPU,nan,10,5",
                     b"GPU,-1,10,5", b"GPU,0,10", b"x"*16385):
            with self.subTest(data=data), self.assertRaises(ValueError):
                m.parse_nvidia(data)

    def test_explicit_gpu_tool_arguments_and_failure(self):
        path = Path("/trusted/nvidia-smi")
        with patch.object(m.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=b"GPU,0,10,2")) as run:
            self.assertEqual(m._nvidia(path)[0]["vram_used_bytes"], 2*m.MIB)
            self.assertEqual(run.call_args.args[0], [str(path), "--query-gpu=name,utilization.gpu,memory.total,memory.used",
                                                   "--format=csv,noheader,nounits"])
            self.assertFalse(run.call_args.kwargs["shell"])
            self.assertEqual(run.call_args.kwargs["timeout"], 5)
        with patch.object(m.subprocess, "run", side_effect=subprocess.TimeoutExpired([], 5)):
            self.assertIsNone(m._nvidia(path))

    def test_invalid_model_options_before_probes(self):
        for options in ({"interval": 0}, {"interval": math.nan}, {"interval": 6},
                        {"processes": -1}, {"processes": 51}, {"processes": True},
                        {"nvidia_smi": "nvidia-smi"}, {"nvidia_smi": "not-the-tool"}):
            with self.subTest(options=options), self.assertRaises(m.MonitorError):
                m.snapshot(**options)

    def test_unsupported_platform_not_fabricated(self):
        with patch.object(m.sys, "platform", "darwin"), patch.object(m.subprocess, "run") as run:
            data = m.snapshot(processes=3)
            self.assertIsNone(data["cpu"]["used_percent"])
            self.assertIsNone(data["memory"])
            self.assertIsNone(data["processes"])
            self.assertIsNone(data["gpu"])
            self.assertIsNotNone(data["disk"])
            run.assert_not_called()

    def test_optin_process_sort_and_partial_data(self):
        entries = [{"pid": 1, "name": "missing", "resident_bytes": None},
                   {"pid": 2, "name": "small", "resident_bytes": 10},
                   {"pid": 3, "name": "large", "resident_bytes": 100}]
        with patch.object(m.sys, "platform", "linux"), patch.object(m, "_read", side_effect=OSError), \
                patch.object(m, "_linux_processes", return_value=(entries, False)):
            result = m.snapshot(processes=2)
        self.assertEqual([e["pid"] for e in result["processes"]["entries"]], [3, 2])
        self.assertFalse(result["processes"]["enumeration_complete"])
        self.assertEqual(result["processes"]["memory_available"], 2)

    def test_process_display_escape(self):
        self.assertEqual(m._safe_proc_name("a\x1b\n\u202e"), r"a\x1b\x0a\u202e")

    def test_cli_json_and_validation(self):
        out = io.StringIO()
        with patch.object(m.sys, "platform", "darwin"), redirect_stdout(out):
            self.assertEqual(cli.main(["monitor", "--json"]), 0)
        self.assertEqual(json.loads(out.getvalue())["schema_version"], 1)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["monitor", "--interval", "99"]), 1)

    def test_actual_snapshot(self):
        with tempfile.TemporaryDirectory() as path:
            data = m.snapshot(path=path, interval=0.1, processes=3)
            self.assertEqual(data["disk"]["total_bytes"], shutil.disk_usage(path).total)
            self.assertIsNone(data["gpu"])
            if sys.platform == "win32" or sys.platform.startswith("linux"):
                self.assertIsNotNone(data["cpu"]["used_percent"])
                self.assertTrue(0 <= data["cpu"]["used_percent"] <= 100)
                self.assertGreater(data["memory"]["total_bytes"], 0)
                self.assertIsNotNone(data["processes"])
                self.assertGreater(data["processes"]["scanned"], 0)
                self.assertLessEqual(len(data["processes"]["entries"]), 3)

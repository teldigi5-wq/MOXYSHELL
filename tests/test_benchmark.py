"""Offline benchmark behavior and actual child process smoke test."""
import io
import json
import subprocess
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import benchmark as b, doctor, ai_providers


def child(**changes):
    data = dict(schema_version=1, host=None, process_peak_ram_bytes=1048576,
                process_cpu_seconds=0.05, ai_connectivity="not_checked")
    data.update(changes)
    return subprocess.CompletedProcess([], 0, stdout=json.dumps(data).encode(), stderr=b"")


class BenchmarkTests(unittest.TestCase):
    def test_doctor_json_privacy_switch(self):
        with patch.dict("os.environ", {"MOXYSHELL_HIDE_HOST_INFO": "1"}), patch.object(doctor.HostInfo, "detect") as detect, \
                patch.object(doctor, "peak_memory_bytes", return_value=4096), patch.object(doctor.time, "process_time", return_value=0.1):
            data = doctor.metrics()
        self.assertIsNone(data["host"])
        self.assertEqual(data["process_peak_ram_bytes"], 4096)
        self.assertEqual(data["process_cpu_seconds"], 0.1)
        detect.assert_not_called()

    def test_doctor_cli_json(self):
        out = io.StringIO()
        with patch.dict("os.environ", {"MOXYSHELL_HIDE_HOST_INFO": "1"}), redirect_stdout(out):
            self.assertEqual(cli.main(["doctor", "--json"]), 0)
        self.assertEqual(json.loads(out.getvalue())["schema_version"], 1)

    def test_sample_uses_fixed_offline_command(self):
        with patch.object(b.subprocess, "run", return_value=child()) as run, patch.object(b.time, "perf_counter", side_effect=[1.0, 1.2]):
            wall, cpu, memory = b._sample()
        self.assertAlmostEqual(wall, 0.2)
        self.assertEqual(cpu, 0.05)
        self.assertEqual(memory, 1048576)
        self.assertEqual(run.call_args.args[0][1:], ["-E", "-B", "-m", "moxyshell", "doctor", "--json"])
        self.assertEqual(run.call_args.kwargs["env"]["MOXYSHELL_HIDE_HOST_INFO"], "1")
        self.assertEqual(run.call_args.kwargs["timeout"], 15)

    def test_invalid_child_output(self):
        for value in (child(schema_version=True), child(host={}), child(process_cpu_seconds=-1),
                      child(process_cpu_seconds=float("nan")), child(process_peak_ram_bytes=False),
                      child(ai_connectivity="connected"), subprocess.CompletedProcess([], 0, stdout=b"not json"),
                      subprocess.CompletedProcess([], 0, stdout=b"x"*16385)):
            with self.subTest(value=value), patch.object(b.subprocess, "run", return_value=value), self.assertRaises(b.BenchmarkError):
                b._sample()

    def test_child_timeout_and_failure(self):
        for err in (subprocess.TimeoutExpired([], 15), subprocess.CalledProcessError(1, []), OSError("missing")):
            with patch.object(b.subprocess, "run", side_effect=err), self.assertRaises(b.BenchmarkError):
                b._sample()

    def test_summary_statistics_and_missing_memory(self):
        with patch.object(b, "_sample", side_effect=[(0.2, 0.05, 1024), (0.1, 0.04, None), (0.3, 0.06, 2048)]):
            data = b.measure(3)
        self.assertEqual(data["wall_seconds"], {"min": 0.1, "median": 0.2, "max": 0.3})
        self.assertEqual(data["process_cpu_seconds_median"], 0.05)
        self.assertEqual(data["process_peak_ram_bytes_max"], 2048)
        self.assertEqual(data["memory_samples"], 2)
        self.assertEqual(data["ai_requests"], 0)

    def test_missing_memory_not_fabricated(self):
        with patch.object(b, "_sample", return_value=(0.1, 0.05, None)):
            data = b.measure(3)
        self.assertIsNone(data["process_peak_ram_bytes_max"])
        self.assertIn("Unavailable", b.render(data))

    def test_invalid_sample_count_no_child(self):
        with patch.object(b, "_sample") as sample:
            for value in (2, 21, True, 3.5):
                with self.assertRaises(b.BenchmarkError):
                    b.measure(value)
            sample.assert_not_called()

    def test_cli_json_no_ai(self):
        out = io.StringIO()
        with patch.object(b, "_sample", return_value=(0.1, 0.05, 1024)), patch.object(ai_providers, "chat_response") as ask, redirect_stdout(out):
            self.assertEqual(cli.main(["benchmark", "--samples", "3", "--json"]), 0)
            ask.assert_not_called()
        self.assertEqual(json.loads(out.getvalue())["samples"], 3)

    def test_cli_child_failure(self):
        with patch.object(b, "_sample", side_effect=b.BenchmarkError("failed")), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["benchmark"]), 1)

    def test_actual_fresh_process(self):
        data = b.measure(3)
        self.assertGreater(data["wall_seconds"]["median"], 0)
        self.assertGreaterEqual(data["process_cpu_seconds_median"], 0)
        self.assertEqual(data["samples"], 3)
        self.assertEqual(data["ai_requests"], 0)

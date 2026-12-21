import os
import re
import struct
import unittest
from io import StringIO
from unittest.mock import patch, PropertyMock

from moxyshell.core.session import ShellSession
from moxyshell.services.system_info import HostInfo
from moxyshell.ui.banner import StartupBanner
from moxyshell.ui.terminal import TerminalRenderer


class HostInfoTests(unittest.TestCase):
    def test_detect_windows(self):
        with (
            patch("platform.system", return_value="Windows"),
            patch("platform.release", return_value="11"),
            patch("platform.machine", return_value="AMD64"),
            patch("platform.python_implementation", return_value="CPython"),
            patch("platform.python_version", return_value="3.12.10"),
            patch("os.cpu_count", return_value=16),
        ):
            info = HostInfo.detect()
        self.assertEqual(info.os_name, "Windows 11")
        self.assertEqual(info.architecture, "AMD64")
        self.assertEqual(info.logical_cpus, 16)
        self.assertEqual(
            info.python_runtime,
            f"CPython 3.12.10 ({struct.calcsize('P') * 8}-bit)",
        )

    def test_detect_macos(self):
        with (
            patch("platform.system", return_value="Darwin"),
            patch("platform.release", return_value="24.0.0"),
            patch("platform.mac_ver", return_value=("15.0", ("", "", ""), "arm64")),
            patch("platform.machine", return_value="arm64"),
        ):
            info = HostInfo.detect()
        self.assertEqual(info.os_name, "macOS 15.0")
        self.assertEqual(info.architecture, "arm64")

    def test_detect_linux(self):
        with (
            patch("platform.system", return_value="Linux"),
            patch("platform.release", return_value="6.8.0"),
            patch("platform.machine", return_value="aarch64"),
        ):
            info = HostInfo.detect()
        self.assertEqual(info.os_name, "Linux 6.8.0")
        self.assertEqual(info.architecture, "aarch64")

    def test_missing_values(self):
        with (
            patch("platform.system", return_value=""),
            patch("platform.release", return_value=""),
            patch("platform.machine", side_effect=OSError("unavailable")),
            patch("platform.python_version", return_value=""),
            patch("os.cpu_count", return_value=None),
        ):
            info = HostInfo.detect()
        self.assertEqual(info.os_name, "Unknown")
        self.assertEqual(info.architecture, "Unknown")
        self.assertEqual(dict(info.rows())["Host CPUs"], "Unknown")

    def test_control_characters_removed(self):
        with patch("platform.machine", return_value="AMD64\x1b[31m\n\r"):
            info = HostInfo.detect()
        self.assertNotIn("\x1b", info.architecture)
        self.assertNotIn("\n", info.architecture)
        self.assertNotIn("\r", info.architecture)

    def test_invalid_cpu_count(self):
        for count in (0, -1, True, None):
            with self.subTest(count=count), patch("os.cpu_count", return_value=count):
                self.assertIsNone(HostInfo.detect().logical_cpus)

    def test_long_host_string_bounded(self):
        with patch("platform.machine", return_value="A" * 10000):
            self.assertLessEqual(len(HostInfo.detect().architecture), 80)

    def test_real_host_smoke(self):
        info = HostInfo.detect()
        self.assertTrue(info.os_name)
        self.assertTrue(info.architecture)
        self.assertTrue(info.python_runtime)


class HostInfoBannerTests(unittest.TestCase):
    def setUp(self):
        self.renderer = TerminalRenderer(stream=StringIO())
        self.session = ShellSession()
        self.info = HostInfo("Windows 11", "AMD64", "CPython 3.12.10 (64-bit)", 16)

    def test_banner_fields_plain(self):
        with (
            patch.dict(os.environ, {"MOXYSHELL_HIDE_HOST_INFO": "0"}),
            patch.object(HostInfo, "detect", return_value=self.info),
            patch.object(self.renderer, "terminal_width", return_value=80),
        ):
            banner = StartupBanner.render(self.renderer, self.session, 58)
        for expected in (
            "Host OS   : Windows 11",
            "Host Arch : AMD64",
            "Python    : CPython 3.12.10 (64-bit)",
            "Host CPUs : 16 logical",
            "Terminal  : Plain text",
            "Mode      : Virtual / Offline",
        ):
            self.assertIn(expected, banner)

    def test_privacy_opt_out_skips_probes(self):
        with (
            patch.dict(os.environ, {"MOXYSHELL_HIDE_HOST_INFO": "1"}),
            patch.object(HostInfo, "detect") as detect,
        ):
            banner = StartupBanner.render(self.renderer, self.session, 58)
        detect.assert_not_called()
        self.assertNotIn("Host OS", banner)
        self.assertIn("Virtual / Offline", banner)

    def test_responsive_width_with_host_info(self):
        with (
            patch.dict(os.environ, {"MOXYSHELL_HIDE_HOST_INFO": "0"}),
            patch.object(HostInfo, "detect", return_value=self.info),
        ):
            for columns in (10, 20, 40, 70, 120):
                with self.subTest(columns=columns), patch.object(
                    self.renderer, "terminal_width", return_value=columns
                ):
                    banner = StartupBanner.render(self.renderer, self.session, 58)
                    self.assertTrue(all(len(line) <= columns - 1
                                        for line in banner.splitlines()))

    def test_colored_banner_keeps_fox(self):
        with (
            patch.dict(os.environ, {"MOXYSHELL_HIDE_HOST_INFO": "0"}),
            patch.object(HostInfo, "detect", return_value=self.info),
            patch.object(self.renderer, "terminal_width", return_value=80),
            patch.object(TerminalRenderer, "color_supported",
                         new_callable=PropertyMock, return_value=True),
        ):
            banner = StartupBanner.render(self.renderer, self.session, 58)
        self.assertIn("\u2588", banner)
        plain = re.sub(r"\x1b\[[0-9;]*m", "", banner)
        self.assertIn("Terminal  : Truecolor", plain)
        self.assertTrue(all(len(line) <= 72 for line in plain.splitlines()))

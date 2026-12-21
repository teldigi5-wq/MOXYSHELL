import unittest

from io import StringIO

from moxyshell.core.shell import MoxyShell
from moxyshell.services.download import DownloadEngine
from moxyshell.ui.progress import ProgressRenderer


class FakeClock:

    def __init__(self):
        self.now = 0.0

    def sleep(self, seconds):
        self.now += seconds

    def clock(self):
        return self.now


class FakeTerminal(StringIO):

    def isatty(self):
        return True


class DownloadIntegrationTests(unittest.TestCase):

    def setUp(self):
        self.shell = MoxyShell()
        self.clock = FakeClock()
        self.output = FakeTerminal()

        self.engine = DownloadEngine(
            seed=42,
            sleeper=self.clock.sleep,
            clock=self.clock.clock
        )

        self.renderer = ProgressRenderer(
            stream=self.output,
            terminal_width=70
        )

        self.commands = self.shell.download_commands
        self.commands.engine = self.engine
        self.commands.renderer = self.renderer

    def run_command(self, command):
        return self.shell.execute(command)

    def assert_error(self, command):
        result = self.run_command(command)
        self.assertTrue(result.startswith("Error:"))

    # REGISTRATION

    def test_01_command_count(self):
        self.assertEqual(
            len(self.shell.registry.list_commands()),
            58
        )

    def test_02_download_registration(self):
        for name in (
            "download",
            "downloads",
            "download-history",
            "download-info"
        ):
            self.assertTrue(
                self.shell.registry.exists(name)
            )

    def test_03_help_integration(self):
        self.assertIn(
            "download-history",
            self.run_command("help")
        )

    def test_04_engine_information(self):
        self.assertIn(
            "Offline simulation",
            self.run_command("download-info")
        )

    # INITIAL STATE

    def test_05_empty_download_directory(self):
        self.assertEqual(
            self.run_command("downloads"),
            "No virtual downloads available."
        )

    def test_06_empty_history(self):
        self.assertEqual(
            self.run_command("download-history"),
            "No download history available."
        )

    # SUCCESSFUL TRANSFERS

    def test_07_default_download(self):
        self.assertEqual(
            self.run_command("download mozkit.zip"),
            "[SAVED] /downloads/mozkit.zip"
        )

    def test_08_default_size(self):
        self.run_command("download mozkit.zip")

        self.assertEqual(
            self.engine.get_history()[0].total_mb,
            25.0
        )

    def test_09_custom_size(self):
        self.run_command("download custom.zip 50")

        self.assertEqual(
            self.engine.get_history()[0].total_mb,
            50.0
        )

    def test_10_virtual_file_creation(self):
        self.run_command("download test.zip")

        self.assertTrue(
            self.shell.fs.is_file(
                "/downloads/test.zip"
            )
        )

    def test_11_virtual_file_metadata(self):
        self.run_command("download test.zip 35")

        content = self.run_command(
            "cat /downloads/test.zip"
        )

        self.assertIn(
            "Simulated size: 35.00 MB",
            content
        )

        self.assertIn("Status: completed", content)

    def test_12_simulation_disclosure(self):
        self.run_command("download test.zip")

        content = self.run_command(
            "cat /downloads/test.zip"
        )

        self.assertIn(
            "No real network transfer occurred.",
            content
        )

    def test_13_lightweight_storage(self):
        self.run_command("download large.zip 500")

        metadata = self.shell.fs.stat(
            "/downloads/large.zip"
        )

        self.assertLess(metadata["size"], 1024)

    def test_14_download_listing(self):
        self.run_command("download test.zip")

        self.assertIn(
            "test.zip",
            self.run_command("downloads")
        )

    def test_15_filesystem_listing(self):
        self.run_command("download test.zip")

        self.assertIn(
            "test.zip",
            self.run_command("ls /downloads")
        )

    def test_16_tree_integration(self):
        self.run_command("download test.zip")

        self.assertIn(
            "test.zip",
            self.run_command("tree /")
        )

    def test_17_history_record(self):
        self.run_command("download test.zip")

        history = self.run_command(
            "download-history"
        )

        self.assertIn("test.zip", history)
        self.assertIn("COMPLETED", history)

    def test_18_multiple_downloads(self):
        self.run_command("download first.zip")
        self.run_command("download second.zip")

        self.assertEqual(
            len(self.engine.get_history()),
            2
        )

    # INPUT VALIDATION

    def test_19_missing_filename(self):
        self.assertTrue(
            self.run_command("download").startswith(
                "Usage:"
            )
        )

    def test_20_excess_arguments(self):
        self.assertTrue(
            self.run_command(
                "download test.zip 25 extra"
            ).startswith("Usage:")
        )

    def test_21_negative_size(self):
        self.assert_error("download test.zip -5")

    def test_22_zero_size(self):
        self.assert_error("download test.zip 0")

    def test_23_oversized_transfer(self):
        self.assert_error("download test.zip 501")

    def test_24_invalid_numeric_size(self):
        self.assert_error("download test.zip abc")

    def test_25_nonfinite_size(self):
        self.assert_error("download test.zip nan")

    def test_26_path_traversal(self):
        self.assert_error("download ../test.zip")

    def test_27_absolute_path(self):
        self.assert_error("download /test.zip")

    def test_28_quoted_filename(self):
        self.assertEqual(
            self.run_command(
                'download "my package.zip" 10'
            ),
            "[SAVED] /downloads/my package.zip"
        )

    # OVERWRITE PROTECTION

    def test_29_duplicate_download(self):
        self.run_command("download test.zip")

        self.assert_error("download test.zip")

    def test_30_original_content_preserved(self):
        self.run_command("download test.zip")

        original = self.shell.fs.read_file(
            "/downloads/test.zip"
        )

        self.run_command("download test.zip 50")

        self.assertEqual(
            self.shell.fs.read_file(
                "/downloads/test.zip"
            ),
            original
        )

    def test_31_duplicate_history_protection(self):
        self.run_command("download test.zip")
        self.run_command("download test.zip")

        self.assertEqual(
            len(self.engine.get_history()),
            1
        )

    # CANCELLATION

    def install_cancellation(self):
        original_render = self.renderer.render

        def cancel_render(progress):
            original_render(progress)

            if progress.percentage >= 30:
                self.engine.cancel()

        self.renderer.render = cancel_render

    def test_32_cancelled_transfer(self):
        self.install_cancellation()

        result = self.run_command(
            "download cancel.zip 100"
        )

        self.assertEqual(
            result,
            "[CANCELLED] No virtual file created."
        )

    def test_33_no_partial_file(self):
        self.install_cancellation()

        self.run_command("download cancel.zip")

        self.assertFalse(
            self.shell.fs.exists(
                "/downloads/cancel.zip"
            )
        )

    def test_34_cancelled_history(self):
        self.install_cancellation()

        self.run_command("download cancel.zip")

        self.assertTrue(
            self.engine.get_history()[0].cancelled
        )

    def test_35_session_survives_cancellation(self):
        self.install_cancellation()

        self.run_command("download cancel.zip")

        self.assertEqual(
            self.run_command("echo Operational"),
            "Operational"
        )

    def test_36_engine_recovers_after_cancellation(self):
        original_render = self.renderer.render

        self.install_cancellation()

        self.run_command("download cancel.zip")

        self.renderer.render = original_render

        self.assertEqual(
            self.run_command("download recovery.zip"),
            "[SAVED] /downloads/recovery.zip"
        )

    # RENDERER INTEGRATION

    def test_37_completion_output(self):
        self.run_command("download test.zip")

        self.assertIn(
            "[COMPLETE] Transfer successful",
            self.output.getvalue()
        )

    def test_38_progress_width_safety(self):
        self.run_command("download test.zip 500")

        frames = self.output.getvalue().split("\r")[1:]

        self.assertTrue(frames)

        for frame in frames:
            line = frame.split("\n")[0]
            self.assertLess(len(line), 70)

    # FILESYSTEM RECOVERY

    def test_39_download_directory_recovery(self):
        self.run_command("rm -r /downloads")

        self.assertEqual(
            self.run_command("download recovery.zip"),
            "[SAVED] /downloads/recovery.zip"
        )

    def test_40_session_isolation(self):
        self.run_command("download private.zip")

        other = MoxyShell()

        self.assertFalse(
            other.fs.exists(
                "/downloads/private.zip"
            )
        )

        self.assertEqual(
            other.download_commands.engine.get_history(),
            []
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

import re
import unittest

from io import StringIO
from unittest.mock import patch, PropertyMock

from moxyshell.services.download import (
    DownloadProgress,
    DownloadResult
)

from moxyshell.ui.progress import ProgressRenderer
from moxyshell.ui.terminal import TerminalRenderer


class InteractiveStream(StringIO):

    def isatty(self):
        return True


def strip_ansi(text):

    return re.sub(
        r"\x1b\[[0-9;]*m",
        "",
        text
    )


class ThemedProgressTests(unittest.TestCase):

    def setUp(self):

        self.stream = InteractiveStream()

        self.theme = "ember"

        self.renderer = ProgressRenderer(
            width=30,
            stream=self.stream,
            terminal_width=70,
            theme_provider=lambda: self.theme
        )

        self.progress = DownloadProgress(
            filename="demo.zip",
            total_mb=25,
            downloaded_mb=12.5,
            speed_mbps=5,
            elapsed_seconds=2.5
        )

    def colored(self, action):

        with patch.object(
            TerminalRenderer,
            "color_supported",
            new_callable=PropertyMock,
            return_value=True
        ):
            return action()

    def test_01_unicode_progress_bar(self):

        line = self.renderer.format_adaptive(
            self.progress
        )

        styled = self.colored(
            lambda: self.renderer.style_progress(line)
        )

        self.assertIn("\u2588", styled)
        self.assertIn("\u2591", styled)

    def test_02_ember_color(self):

        result = self.colored(
            lambda: self.renderer.style_progress(
                "[====>.....] 40%"
            )
        )

        self.assertIn(
            "\033[38;2;255;140;66m",
            result
        )

    def test_03_dynamic_theme_switch(self):

        self.theme = "midnight"

        result = self.colored(
            lambda: self.renderer.style_progress(
                "[====>.....] 40%"
            )
        )

        self.assertIn(
            "\033[38;2;129;140;248m",
            result
        )

    def test_04_visible_width_preservation(self):

        for width in (
            2, 10, 20, 40, 70, 100
        ):

            with self.subTest(width=width):

                self.renderer.terminal_width = width

                plain = self.renderer.format_adaptive(
                    self.progress
                )

                styled = self.colored(
                    lambda: self.renderer.style_progress(
                        plain
                    )
                )

                self.assertEqual(
                    len(strip_ansi(styled)),
                    len(plain)
                )

                self.assertLessEqual(
                    len(strip_ansi(styled)),
                    width - 1
                )

    def test_05_legacy_renderer_compatibility(self):

        renderer = ProgressRenderer(
            stream=StringIO()
        )

        plain = "[====>.....] 40%"

        self.assertEqual(
            renderer.style_progress(plain),
            plain
        )

    def test_06_redirected_output_no_ansi(self):

        output = StringIO()

        renderer = ProgressRenderer(
            stream=output,
            theme_provider=lambda: "ember"
        )

        renderer.render(self.progress)

        self.assertNotIn(
            "\033[",
            output.getvalue()
        )

        self.assertNotIn(
            "\r",
            output.getvalue()
        )

    def test_07_completion_summary(self):

        result = DownloadResult(
            filename="demo.zip",
            total_mb=25,
            downloaded_mb=25,
            elapsed_seconds=5,
            status="completed",
            timestamp="2026-12-21T00:00:00+00:00"
        )

        self.colored(
            lambda: self.renderer.finish(result)
        )

        output = self.stream.getvalue()

        self.assertIn(
            "\033[38;2;74;222;128m",
            output
        )

        self.assertIn(
            "[COMPLETE] Transfer successful",
            strip_ansi(output)
        )

        self.assertEqual(
            self.renderer._last_length,
            0
        )

    def test_08_cancellation_summary(self):

        result = DownloadResult(
            filename="demo.zip",
            total_mb=25,
            downloaded_mb=10,
            elapsed_seconds=2,
            status="cancelled",
            timestamp="2026-12-21T00:00:00+00:00"
        )

        self.colored(
            lambda: self.renderer.finish(result)
        )

        output = strip_ansi(
            self.stream.getvalue()
        )

        self.assertIn(
            "[CANCELLED] Transfer interrupted",
            output
        )

        self.assertEqual(
            self.renderer._last_length,
            0
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

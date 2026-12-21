import re
import unittest

from io import StringIO
from unittest.mock import patch, PropertyMock

from moxyshell.core.shell import MoxyShell

from moxyshell.ui.foxmark import (
    render_fox,
    sample_pixel,
    ORANGE,
    GOLD,
    CREAM,
    DARK
)

from moxyshell.ui.banner import StartupBanner
from moxyshell.ui.help_view import HelpRenderer
from moxyshell.ui.terminal import TerminalRenderer


def strip_ansi(text):

    return re.sub(
        r"\x1b\[[0-9;]*m",
        "",
        text
    )


class FinalVisualTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

        self.renderer = TerminalRenderer(
            stream=StringIO()
        )

    def test_01_fox_dimensions(self):

        for columns in (10, 20, 28, 40):

            with self.subTest(columns=columns):

                rows = render_fox(columns)

                self.assertTrue(rows)

                for row in rows:

                    self.assertEqual(
                        len(strip_ansi(row)),
                        columns
                    )

    def test_02_fox_color_geometry(self):

        self.assertEqual(
            sample_pixel(5, 70),
            ORANGE
        )

        self.assertEqual(
            sample_pixel(30, 40),
            GOLD
        )

        self.assertEqual(
            sample_pixel(55, 100),
            CREAM
        )

        self.assertEqual(
            sample_pixel(55, 120),
            DARK
        )

    def test_03_invalid_fox_dimensions(self):

        for columns in (0, 9, 41, 100):

            with self.subTest(columns=columns):

                with self.assertRaises(ValueError):
                    render_fox(columns)

    def test_04_colored_banner_width(self):

        with patch.object(
            TerminalRenderer,
            "color_supported",
            new_callable=PropertyMock,
            return_value=True
        ):

            with patch.object(
                self.renderer,
                "terminal_width",
                return_value=70
            ):

                banner = StartupBanner.render(
                    self.renderer,
                    self.shell.session,
                    36
                )

        self.assertIn("\u2588", banner)

        plain = strip_ansi(banner)

        for line in plain.splitlines():

            self.assertLessEqual(
                len(line),
                69
            )

    def test_05_compact_banner_fallback(self):

        with patch.object(
            self.renderer,
            "terminal_width",
            return_value=20
        ):

            banner = StartupBanner.render(
                self.renderer,
                self.shell.session,
                36
            )

        self.assertIn("MOXYSHELL", banner)
        self.assertNotIn("\u2588", banner)

    def test_06_help_category_coverage(self):

        output = self.shell.execute("help")

        for heading in (
            "FILESYSTEM [15]",
            "SYSTEM [16]",
            "TEXT PROCESSING [10]",
            "DOWNLOADS [4]",
            "MOXYAI [5]",
            "WORKSPACE [1]"
        ):

            self.assertIn(heading, output)

    def test_07_all_commands_have_detailed_help(self):

        for command in (
            self.shell.registry.list_commands()
        ):

            with self.subTest(command=command):

                result = self.shell.execute(
                    f"help {command}"
                )

                self.assertIn(
                    f"Command: {command}",
                    result
                )

                self.assertIn("Syntax:", result)

    def test_08_unknown_command_help(self):

        result = HelpRenderer(
            self.shell.registry
        ).detail("nonexistent")

        self.assertEqual(
            result,
            "Unknown command: nonexistent"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

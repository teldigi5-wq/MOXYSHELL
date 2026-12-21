import os
import unittest

from io import StringIO
from unittest.mock import patch, PropertyMock

from moxyshell.core.shell import MoxyShell
from moxyshell.core.session import ShellSession
from moxyshell.ui.themes import ThemeManager
from moxyshell.ui.terminal import TerminalRenderer
from moxyshell.ui.banner import StartupBanner, render_prompt


class InteractiveStream(StringIO):

    def isatty(self):
        return True


class TerminalUITests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

    def test_01_theme_catalog(self):

        themes = ThemeManager.list_themes()

        self.assertEqual(len(themes), 6)

        self.assertEqual(
            {theme.name for theme in themes},
            {
                "default",
                "ember",
                "midnight",
                "arctic",
                "forest",
                "violet"
            }
        )

    def test_02_theme_lookup(self):

        theme = ThemeManager.get_theme(" EMBER ")

        self.assertEqual(theme.name, "ember")
        self.assertEqual(theme.accent, "#FF8C42")

    def test_03_hex_color_conversion(self):

        self.assertEqual(
            TerminalRenderer.rgb("#FF8C42"),
            (255, 140, 66)
        )

        for invalid in (
            "",
            "#XYZXYZ",
            "#FFF",
            "orange"
        ):
            with self.subTest(color=invalid):
                with self.assertRaises(ValueError):
                    TerminalRenderer.rgb(invalid)

    def test_04_noninteractive_plain_text(self):

        renderer = TerminalRenderer(
            stream=StringIO()
        )

        self.assertFalse(
            renderer.color_supported
        )

        self.assertEqual(
            renderer.colorize("Hello", "#FF8C42"),
            "Hello"
        )

    def test_05_ansi_color_formatting(self):

        renderer = TerminalRenderer(
            stream=InteractiveStream()
        )

        with patch.object(
            TerminalRenderer,
            "color_supported",
            new_callable=PropertyMock,
            return_value=True
        ):

            result = renderer.colorize(
                "Hello",
                "#FF8C42"
            )

        self.assertEqual(
            result,
            "\033[38;2;255;140;66mHello\033[0m"
        )

    def test_06_no_color_environment(self):

        renderer = TerminalRenderer(
            stream=InteractiveStream()
        )

        with patch.dict(
            os.environ,
            {"NO_COLOR": "1"}
        ):

            self.assertFalse(
                renderer.color_supported
            )

    def test_07_responsive_banner(self):

        renderer = TerminalRenderer(
            stream=StringIO()
        )

        session = ShellSession()

        for columns in (20, 40, 70, 120):

            with self.subTest(columns=columns):

                with patch.object(
                    renderer,
                    "terminal_width",
                    return_value=columns
                ):

                    output = StartupBanner.render(
                        renderer,
                        session,
                        36
                    )

                self.assertTrue(
                    all(
                        len(line) <= columns - 1
                        for line in output.splitlines()
                    )
                )

    def test_08_prompt_preserves_session_information(self):

        renderer = TerminalRenderer(
            stream=StringIO()
        )

        session = ShellSession()

        session.current_directory = "/projects"

        self.assertEqual(
            render_prompt(renderer, session),
            "guest@moxy:/projects $ "
        )

    def test_09_theme_switch_and_invalid_theme(self):

        self.shell.execute("theme midnight")

        self.assertEqual(
            self.shell.session.theme,
            "midnight"
        )

        result = self.shell.execute("theme invalid")

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertEqual(
            self.shell.session.theme,
            "midnight"
        )

    def test_10_clear_screen_sequence(self):

        output = InteractiveStream()

        renderer = TerminalRenderer(
            stream=output
        )

        with patch.dict(
            os.environ,
            {
                "WT_SESSION": "test",
                "TERM": "xterm"
            },
            clear=True
        ):

            self.assertTrue(
                renderer.clear_screen()
            )

        self.assertEqual(
            output.getvalue(),
            "\033[2J\033[H"
        )

    def test_11_clear_preserves_virtual_state(self):

        self.shell.execute("mkdir /demo")
        self.shell.execute("cd /demo")
        self.shell.execute("touch notes.txt")

        history_before = (
            self.shell.session.get_history()
        )

        with patch.object(
            self.shell.terminal_commands.renderer,
            "clear_screen",
            return_value=True
        ):

            result = self.shell.execute("clear")

        self.assertIsNone(result)

        self.assertTrue(
            self.shell.fs.is_file("/demo/notes.txt")
        )

        self.assertEqual(
            self.shell.session.current_directory,
            "/demo"
        )

        self.assertEqual(
            self.shell.session.get_history(),
            history_before + ["clear"]
        )

    def test_12_terminal_command_registration(self):

        commands = (
            self.shell.registry.list_commands()
        )

        self.assertEqual(len(commands), 58)

        self.assertIn("theme", commands)
        self.assertIn("clear", commands)


if __name__ == "__main__":
    unittest.main(verbosity=2)

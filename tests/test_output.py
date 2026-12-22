import re
import unittest

from io import StringIO
from unittest.mock import patch, PropertyMock

from moxyshell.ui.terminal import TerminalRenderer
from moxyshell.ui.output import OutputRenderer


class OutputRendererTests(unittest.TestCase):

    def setUp(self):

        self.terminal = TerminalRenderer(
            stream=StringIO()
        )

        self.output = OutputRenderer(
            self.terminal
        )

    def render_color(self, command, result):

        with patch.object(
            TerminalRenderer,
            "color_supported",
            new_callable=PropertyMock,
            return_value=True
        ):

            return self.output.render(
                command,
                result,
                "ember"
            )

    def test_01_none_output(self):

        self.assertIsNone(
            self.output.render(
                "clear", None, "ember"
            )
        )

    def test_02_noninteractive_output(self):

        content = "Error: Invalid command"

        self.assertEqual(
            self.output.render(
                "invalid",
                content,
                "ember"
            ),
            content
        )

    def test_03_error_color(self):

        self.assertIn(
            "\033[38;2;251;113;133m",
            self.render_color(
                "invalid",
                "Error: Invalid command"
            )
        )

    def test_04_success_color(self):

        self.assertIn(
            "\033[38;2;74;222;128m",
            self.render_color(
                "mkdir demo",
                "Directory created: demo"
            )
        )

    def test_05_help_category(self):

        result = self.render_color(
            "help",
            "FILESYSTEM [15]"
        )

        self.assertIn("\033[1m", result)
        self.assertIn("FILESYSTEM [15]", result)

    def test_06_raw_file_preservation(self):

        content = "Error: This is file content.\n"

        self.assertEqual(
            self.render_color(
                "cat notes.txt",
                content
            ),
            content
        )

    def test_07_echo_preservation(self):

        content = "[COMPLETE] User text"

        self.assertEqual(
            self.render_color(
                "echo test",
                content
            ),
            content
        )

    def test_08_untrusted_ansi_escaped(self):

        content = "\033[31mExisting color\033[0m"

        self.assertEqual(
            self.render_color(
                "theme ember",
                content
            ),
            r"\x1b[31mExisting color\x1b[0m"
        )

    def test_09_multiline_preservation(self):

        content = (
            "MOXYAI [MOXY]\n\n"
            "Offline simulation\n\n"
            "Hello explorer!\n"
        )

        result = self.render_color(
            "moxyai Hello",
            content
        )

        plain = re.sub(
            r"\x1b\[[0-9;]*m",
            "",
            result
        )

        self.assertEqual(plain, content)

    def test_10_invalid_syntax_output(self):

        result = self.render_color(
            'echo "unclosed',
            "Error: Invalid syntax"
        )

        self.assertIn(
            "\033[38;2;251;113;133m",
            result
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

import unittest

from io import StringIO
from unittest.mock import patch

from moxyshell.core.shell import MoxyShell
from moxyshell.ui.line_editor import InteractiveLineEditor


class InteractiveEditorTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

    def simulate(self, keys, columns=70):

        events = iter(keys)

        self.output = StringIO()

        editor = InteractiveLineEditor(
            self.shell,
            stream=self.output,
            key_reader=lambda: next(events),
            terminal_width=lambda: columns
        )

        return editor.read("guest@moxy:/ $ ")

    def test_01_command_completion(self):

        self.assertEqual(
            self.simulate(
                ["m", "k", "d", "\t", "\r"]
            ),
            "mkdir "
        )

    def test_02_cursor_insertion(self):

        self.assertEqual(
            self.simulate(
                ["h", "e", "l", "o", "LEFT", "l", "\r"]
            ),
            "hello"
        )

    def test_03_backspace(self):

        self.assertEqual(
            self.simulate(
                ["a", "b", "c", "\x08", "\r"]
            ),
            "ab"
        )

    def test_04_delete_and_home(self):

        self.assertEqual(
            self.simulate(
                ["a", "b", "c", "HOME", "DELETE", "\r"]
            ),
            "bc"
        )

    def test_05_end_navigation(self):

        self.assertEqual(
            self.simulate(
                ["a", "b", "HOME", "END", "c", "\r"]
            ),
            "abc"
        )

    def test_06_previous_history(self):

        self.shell.execute("echo Hello")
        self.shell.execute("pwd")

        self.assertEqual(
            self.simulate(["UP", "\r"]),
            "pwd"
        )

    def test_07_multiple_history_entries(self):

        self.shell.execute("echo Hello")
        self.shell.execute("pwd")

        self.assertEqual(
            self.simulate(["UP", "UP", "\r"]),
            "echo Hello"
        )

    def test_08_draft_restoration(self):

        self.shell.execute("ls")

        self.assertEqual(
            self.simulate([
                "d", "r", "a", "f", "t",
                "UP", "DOWN", "\r"
            ]),
            "draft"
        )

    def test_09_clear_input(self):

        self.assertEqual(
            self.simulate(
                ["a", "b", "\x15", "c", "\r"]
            ),
            "c"
        )

    def test_10_cancel_input(self):

        with self.assertRaises(KeyboardInterrupt):

            self.simulate(["\x03"])

    def test_11_end_of_input(self):

        with self.assertRaises(EOFError):

            self.simulate(["\x1a"])

    def test_12_standard_input_fallback(self):

        editor = InteractiveLineEditor(
            self.shell,
            stream=StringIO()
        )

        with patch.object(
            editor,
            "supported",
            return_value=False
        ):

            with patch(
                "builtins.input",
                return_value="echo fallback"
            ):

                self.assertEqual(
                    editor.read("$ "),
                    "echo fallback"
                )

    def test_13_unmatched_completion(self):

        text = "unknownxyz"

        self.assertEqual(
            self.simulate(
                list(text) + ["\t", "\r"]
            ),
            text
        )

    def test_14_path_completion(self):

        self.shell.execute("mkdir /demo")
        self.shell.execute("cd /demo")
        self.shell.execute("touch welcome.txt")

        self.assertEqual(
            self.simulate(
                list("cat wel") + ["\t", "\r"]
            ),
            "cat welcome.txt "
        )

    def test_15_multiple_suggestions(self):

        result = self.simulate(
            list("downl") + ["\t", "\r"]
        )

        self.assertEqual(result, "download")

        output = self.output.getvalue()

        self.assertIn("download-info", output)
        self.assertIn("download-history", output)

    def test_16_narrow_terminal_input(self):

        text = "echo " + "a" * 100

        self.assertEqual(
            self.simulate(
                list(text) + ["\r"],
                columns=20
            ),
            text
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

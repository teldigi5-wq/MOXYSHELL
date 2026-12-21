import unittest

from unittest.mock import patch

from moxyshell.core.shell import MoxyShell
from moxyshell.core.pipeline import PipelineParser


class InputRedirectionTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

        self.fs = self.shell.fs

        self.content = (
            "Mozilla\n"
            "Python\n"
            "Mozilla Firefox\n"
            "Linux\n"
        )

        self.fs.write_file(
            "/notes.txt",
            self.content
        )

    def execute(self, command):

        return self.shell.execute(command)

    def test_01_simple_input_plan(self):

        plan = PipelineParser.parse(
            "wc -l < notes.txt"
        )

        self.assertEqual(
            plan.stages,
            ("wc -l",)
        )

        self.assertEqual(
            plan.input_path,
            "notes.txt"
        )

        self.assertTrue(
            plan.is_compound
        )

    def test_02_combined_pipeline_plan(self):

        plan = PipelineParser.parse(
            "grep Mozilla < notes.txt | wc -l > result.txt"
        )

        self.assertEqual(
            plan.stages,
            ("grep Mozilla", "wc -l")
        )

        self.assertEqual(
            plan.input_path,
            "notes.txt"
        )

        self.assertEqual(
            plan.destination,
            "result.txt"
        )

    def test_03_quoted_input_path(self):

        self.fs.write_file(
            "/my notes.txt",
            "Hello\n"
        )

        self.assertEqual(
            self.execute(
                'wc -l < "my notes.txt"'
            ),
            "1"
        )

    def test_04_invalid_input_syntax(self):

        for command in (
            "wc <",
            "wc << notes.txt",
            "wc < a.txt b.txt",
            "wc < a.txt < b.txt",
            "echo Hello | wc < notes.txt",
            "wc > output.txt < notes.txt"
        ):

            with self.subTest(command=command):

                with self.assertRaises(ValueError):

                    PipelineParser.parse(command)

    def test_05_cat_input(self):

        self.assertEqual(
            self.execute("cat < notes.txt"),
            self.content.removesuffix("\n")
        )

    def test_06_wc_input(self):

        self.assertEqual(
            self.execute("wc -l < notes.txt"),
            "4"
        )

    def test_07_grep_input(self):

        self.assertEqual(
            self.execute(
                "grep Mozilla < notes.txt"
            ),
            "Mozilla\nMozilla Firefox"
        )

    def test_08_head_input(self):

        self.assertEqual(
            self.execute(
                "head -n 2 < notes.txt"
            ),
            "Mozilla\nPython"
        )

    def test_09_tail_input(self):

        self.assertEqual(
            self.execute(
                "tail -n 1 < notes.txt"
            ),
            "Linux"
        )

    def test_10_input_pipeline(self):

        self.assertEqual(
            self.execute(
                "grep Mozilla < notes.txt | wc -l"
            ),
            "2"
        )

    def test_11_input_and_output_redirection(self):

        result = self.execute(
            "grep Mozilla < notes.txt > results.txt"
        )

        self.assertIn(
            "[OK]",
            result
        )

        self.assertEqual(
            self.fs.read_file("/results.txt"),
            "Mozilla\nMozilla Firefox\n"
        )

    def test_12_input_and_append(self):

        self.fs.write_file(
            "/output.txt",
            "Original\n"
        )

        self.execute(
            "head -n 1 < notes.txt >> output.txt"
        )

        self.assertEqual(
            self.fs.read_file("/output.txt"),
            "Original\nMozilla\n"
        )

    def test_13_missing_input_preserves_destination(self):

        self.fs.write_file(
            "/output.txt",
            "Important"
        )

        result = self.execute(
            "wc -l < missing.txt > output.txt"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertEqual(
            self.fs.read_file("/output.txt"),
            "Important"
        )

    def test_14_directory_input_rejection(self):

        result = self.execute(
            "cat < /projects"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

    def test_15_unsupported_receiver_rejection(self):

        for command in (
            "echo Hello < notes.txt",
            "mkdir forbidden < notes.txt",
            "exit < notes.txt",
            "find / < notes.txt"
        ):

            with self.subTest(command=command):

                self.assertTrue(
                    self.execute(
                        command
                    ).startswith("Error:")
                )

        self.assertTrue(
            self.shell.session.running
        )

        self.assertFalse(
            self.fs.exists("/forbidden")
        )

    def test_16_ambiguous_input_rejection(self):

        for command in (
            "cat notes.txt < notes.txt",
            "wc notes.txt < notes.txt",
            "grep Mozilla notes.txt < notes.txt"
        ):

            with self.subTest(command=command):

                self.assertTrue(
                    self.execute(
                        command
                    ).startswith("Error:")
                )

    def test_17_source_destination_integrity(self):

        result = self.execute(
            "cat < notes.txt > notes.txt"
        )

        self.assertIn(
            "[OK]",
            result
        )

        self.assertEqual(
            self.fs.read_file("/notes.txt"),
            self.content
        )

    def test_18_empty_input_file(self):

        self.fs.write_file(
            "/empty.txt",
            ""
        )

        self.assertEqual(
            self.execute("wc -l < empty.txt"),
            "0"
        )

    def test_19_input_size_limit(self):

        with patch.object(
            self.shell.pipeline_executor,
            "MAX_OUTPUT_BYTES",
            4
        ):

            result = self.execute(
                "wc -l < notes.txt"
            )

        self.assertTrue(
            result.startswith("Error:")
        )

    def test_20_alias_and_history_integration(self):

        self.execute("alias count wc -l")

        command = "count < notes.txt"

        before = len(
            self.shell.session.get_history()
        )

        self.assertEqual(
            self.execute(command),
            "4"
        )

        history = self.shell.session.get_history()

        self.assertEqual(
            len(history),
            before + 1
        )

        self.assertEqual(
            history[-1],
            command
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

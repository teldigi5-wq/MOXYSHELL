import unittest

from unittest.mock import patch

from moxyshell.core.pipeline import PipelineParser


class PipelineParserTests(unittest.TestCase):

    def parse(self, command):

        return PipelineParser.parse(command)

    def test_01_single_command(self):

        result = self.parse("ls /projects")

        self.assertEqual(
            result.stages,
            ("ls /projects",)
        )

        self.assertFalse(
            result.is_compound
        )

    def test_02_simple_pipeline(self):

        result = self.parse("ls | wc")

        self.assertEqual(
            result.stages,
            ("ls", "wc")
        )

        self.assertTrue(
            result.is_compound
        )

    def test_03_multiple_stages(self):

        result = self.parse(
            "cat notes.txt | grep Mozilla | wc"
        )

        self.assertEqual(
            result.stages,
            (
                "cat notes.txt",
                "grep Mozilla",
                "wc"
            )
        )

    def test_04_output_redirection(self):

        result = self.parse(
            "echo Hello > notes.txt"
        )

        self.assertEqual(
            result.stages,
            ("echo Hello",)
        )

        self.assertEqual(
            result.destination,
            "notes.txt"
        )

        self.assertFalse(result.append)

    def test_05_append_redirection(self):

        result = self.parse(
            "echo World >> notes.txt"
        )

        self.assertEqual(
            result.destination,
            "notes.txt"
        )

        self.assertTrue(result.append)

    def test_06_pipeline_with_redirection(self):

        result = self.parse(
            "ls | wc > report.txt"
        )

        self.assertEqual(
            result.stages,
            ("ls", "wc")
        )

        self.assertEqual(
            result.destination,
            "report.txt"
        )

    def test_07_double_quoted_operators(self):

        result = self.parse(
            'echo "A | B > C >> D"'
        )

        self.assertEqual(
            result.stages,
            ('echo "A | B > C >> D"',)
        )

        self.assertFalse(
            result.is_compound
        )

    def test_08_single_quoted_operators(self):

        result = self.parse(
            "echo 'A | B > C'"
        )

        self.assertEqual(
            result.stages,
            ("echo 'A | B > C'",)
        )

        self.assertFalse(
            result.is_compound
        )

    def test_09_escaped_operators(self):

        result = self.parse(
            r"echo A \| B \> C"
        )

        self.assertFalse(
            result.is_compound
        )

    def test_10_quoted_destination(self):

        result = self.parse(
            'echo Hello > "my notes.txt"'
        )

        self.assertEqual(
            result.destination,
            "my notes.txt"
        )

    def test_11_operators_without_spaces(self):

        result = self.parse(
            "ls|wc>report.txt"
        )

        self.assertEqual(
            result.stages,
            ("ls", "wc")
        )

        self.assertEqual(
            result.destination,
            "report.txt"
        )

    def test_12_leading_and_trailing_pipe(self):

        for command in ("| ls", "ls |"):

            with self.subTest(command=command):

                with self.assertRaises(ValueError):

                    self.parse(command)

    def test_13_empty_pipeline_stage(self):

        for command in (
            "ls || wc",
            "ls | | wc",
            "ls |   | wc"
        ):

            with self.subTest(command=command):

                with self.assertRaises(ValueError):

                    self.parse(command)

    def test_14_missing_destination(self):

        for command in (
            "echo Hello >",
            "echo Hello >>",
            'echo Hello > ""'
        ):

            with self.subTest(command=command):

                with self.assertRaises(ValueError):

                    self.parse(command)

    def test_15_multiple_destinations(self):

        with self.assertRaises(ValueError):

            self.parse(
                "echo Hello > one.txt two.txt"
            )

    def test_16_redirection_before_pipe(self):

        with self.assertRaises(ValueError):

            self.parse(
                "echo Hello > notes.txt | wc"
            )

    def test_17_duplicate_redirection(self):

        for command in (
            "echo Hello > a.txt > b.txt",
            "echo Hello >>> a.txt"
        ):

            with self.subTest(command=command):

                with self.assertRaises(ValueError):

                    self.parse(command)

    def test_18_incomplete_quotations_and_escapes(self):

        for command in (
            'echo "Hello',
            "echo 'Hello",
            "echo Hello\\"
        ):

            with self.subTest(command=command):

                with self.assertRaises(ValueError):

                    self.parse(command)

    def test_19_maximum_pipeline_depth(self):

        accepted = " | ".join(
            ["echo"] * 16
        )

        self.assertEqual(
            len(self.parse(accepted).stages),
            16
        )

        rejected = " | ".join(
            ["echo"] * 17
        )

        with self.assertRaises(ValueError):

            self.parse(rejected)

    def test_20_input_redirection(self):

        result = self.parse(
            "wc < notes.txt"
        )

        self.assertEqual(
            result.stages,
            ("wc",)
        )

        self.assertEqual(
            result.input_path,
            "notes.txt"
        )

        self.assertTrue(
            result.is_compound
        )

        result = self.parse(
            'echo "< literal"'
        )

        self.assertFalse(
            result.is_compound
        )

    def test_21_empty_input(self):

        for command in ("", " ", "    "):

            self.assertEqual(
                self.parse(command).stages,
                ()
            )

    def test_22_maximum_command_length(self):

        with patch.object(
            PipelineParser,
            "MAX_LENGTH",
            20
        ):

            with self.assertRaises(ValueError):

                self.parse(
                    "echo " + "a" * 30
                )


if __name__ == "__main__":

    unittest.main(verbosity=2)

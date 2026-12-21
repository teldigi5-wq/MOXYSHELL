import unittest

from unittest.mock import Mock

from moxyshell.core.shell import MoxyShell
from moxyshell.core.completion import CompletionEngine
from moxyshell.services.moxyai.knowledge import KnowledgeBase


class AdvancedTextIntegrationTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

        self.shell.moxyai_commands.renderer = Mock()

        self.fs = self.shell.fs

        self.fs.write_file(
            "/names.txt",
            "Mozilla\nPython\nFirefox\nMozilla\n"
        )

        self.fs.write_file(
            "/data.csv",
            "Mozilla,Firefox,OpenSource\n"
        )

    def run_command(self, command):

        return self.shell.execute(command)

    def test_01_sort_direct(self):

        self.assertEqual(
            self.run_command("sort names.txt"),
            "Firefox\nMozilla\nMozilla\nPython"
        )

    def test_02_sort_reverse_unique(self):

        self.assertEqual(
            self.run_command(
                "sort -r -u names.txt"
            ),
            "Python\nMozilla\nFirefox"
        )

    def test_03_uniq_count(self):

        self.assertEqual(
            self.run_command(
                "sort names.txt | uniq -c"
            ),
            "1 Firefox\n2 Mozilla\n1 Python"
        )

    def test_04_cut_fields(self):

        self.assertEqual(
            self.run_command(
                'cut -d "," -f 1,3 data.csv'
            ),
            "Mozilla,OpenSource"
        )

    def test_05_rev_pipeline(self):

        self.assertEqual(
            self.run_command(
                "echo Mozilla | rev"
            ),
            "allizoM"
        )

    def test_06_input_redirection(self):

        self.assertEqual(
            self.run_command(
                "sort -u < names.txt"
            ),
            "Firefox\nMozilla\nPython"
        )

    def test_07_output_redirection(self):

        self.run_command(
            "sort -u names.txt > sorted.txt"
        )

        self.assertEqual(
            self.fs.read_file("/sorted.txt"),
            "Firefox\nMozilla\nPython\n"
        )

    def test_08_multi_stage_pipeline(self):

        self.assertEqual(
            self.run_command(
                "cat names.txt | sort | uniq | wc -l"
            ),
            "3"
        )

    def test_09_invalid_options(self):

        self.assertTrue(
            self.run_command(
                "sort -x names.txt"
            ).startswith("Error:")
        )

    def test_10_ambiguous_input(self):

        self.assertTrue(
            self.run_command(
                "cat names.txt | sort names.txt"
            ).startswith("Error:")
        )

    def test_11_windows_line_endings(self):

        self.fs.write_file(
            "/windows.txt",
            "abc\r\nxyz\r\n"
        )

        self.assertEqual(
            self.run_command(
                "rev windows.txt"
            ),
            "cba\nzyx"
        )

    def test_12_help_and_knowledge(self):

        kb = KnowledgeBase()

        self.assertEqual(
            set(kb.list_commands()),
            set(self.shell.registry.list_commands())
        )

        for command in (
            "sort", "uniq", "cut", "rev", "tee"
        ):

            with self.subTest(command=command):

                self.assertIn(
                    f"Command: {command}",
                    self.run_command(
                        f"help {command}"
                    )
                )

    def test_13_tee_file_creation(self):

        result = self.run_command(
            "echo Mozilla | tee output.txt"
        )

        self.assertEqual(result, "Mozilla")

        self.assertEqual(
            self.fs.read_file("/output.txt"),
            "Mozilla\n"
        )

    def test_14_tee_overwrite(self):

        self.fs.write_file(
            "/output.txt",
            "Old content"
        )

        self.run_command(
            "echo New | tee output.txt"
        )

        self.assertEqual(
            self.fs.read_file("/output.txt"),
            "New\n"
        )

    def test_15_tee_append(self):

        self.run_command(
            "echo Mozilla | tee output.txt"
        )

        self.run_command(
            "echo Firefox | tee -a output.txt"
        )

        self.assertEqual(
            self.fs.read_file("/output.txt"),
            "Mozilla\nFirefox\n"
        )

    def test_16_tee_continued_pipeline(self):

        result = self.run_command(
            "sort names.txt | tee sorted.txt | uniq -c"
        )

        self.assertEqual(
            result,
            "1 Firefox\n2 Mozilla\n1 Python"
        )

        self.assertEqual(
            self.fs.read_file("/sorted.txt"),
            "Firefox\nMozilla\nMozilla\nPython\n"
        )

    def test_17_tee_redirected_input(self):

        result = self.run_command(
            "tee copy.txt < names.txt"
        )

        self.assertEqual(
            self.fs.read_file("/copy.txt"),
            self.fs.read_file("/names.txt")
        )

        self.assertEqual(
            result,
            self.fs.read_file("/names.txt").removesuffix("\n")
        )

    def test_18_tee_empty_input(self):

        self.fs.write_file(
            "/empty.txt",
            ""
        )

        result = self.run_command(
            "cat empty.txt | tee copy.txt"
        )

        self.assertEqual(result, "")

        self.assertTrue(
            self.fs.is_file("/copy.txt")
        )

        self.assertEqual(
            self.fs.read_file("/copy.txt"),
            ""
        )

    def test_19_tee_missing_input(self):

        self.assertTrue(
            self.run_command(
                "tee output.txt"
            ).startswith("Error:")
        )

        self.assertFalse(
            self.fs.exists("/output.txt")
        )

    def test_20_tee_invalid_destination(self):

        for destination in ("/", "/projects"):

            with self.subTest(
                destination=destination
            ):

                self.assertTrue(
                    self.run_command(
                        f"echo Hello | tee {destination}"
                    ).startswith("Error:")
                )

    def test_21_tee_invalid_arguments(self):

        for command in (
            "echo Hello | tee",
            "echo Hello | tee -x output.txt",
            "echo Hello | tee first.txt second.txt"
        ):

            with self.subTest(command=command):

                self.assertTrue(
                    self.run_command(
                        command
                    ).startswith("Error:")
                )

    def test_22_tee_multiple_stages(self):

        result = self.run_command(
            "echo Hello | tee first.txt | tee second.txt"
        )

        self.assertEqual(result, "Hello")

        self.assertEqual(
            self.fs.read_file("/first.txt"),
            self.fs.read_file("/second.txt")
        )

    def test_23_tee_filesystem_isolation(self):

        self.run_command(
            "echo Hello | tee private.txt"
        )

        another = MoxyShell()

        self.assertFalse(
            another.fs.exists("/private.txt")
        )

    def test_24_command_coverage(self):

        self.assertEqual(
            len(self.shell.registry.list_commands()),
            58
        )

        self.assertIn(
            "TEXT PROCESSING [10]",
            self.run_command("help")
        )

        self.assertIn(
            "Command: tee",
            self.run_command(
                'moxyai ask "How do I use tee?"'
            )
        )

        completion = CompletionEngine(self.shell)

        self.assertEqual(
            completion.complete("te").text,
            "tee "
        )

        self.assertEqual(
            completion.complete("tee nam").text,
            "tee names.txt "
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

import unittest

from unittest.mock import Mock, patch

from moxyshell.core.shell import MoxyShell
from moxyshell.core.completion import CompletionEngine
from moxyshell.services.moxyai.knowledge import KnowledgeBase


class PipelineIntegrationTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

        self.shell.moxyai_commands.renderer = Mock()

        self.shell.execute(
            "mkdir /projects/demo"
        )

        self.shell.execute(
            "cd /projects/demo"
        )

        self.content = (
            "Mozilla\n"
            "Python\n"
            "Mozilla Firefox\n"
            "Linux\n"
        )

        self.shell.fs.write_file(
            "/projects/demo/notes.txt",
            self.content
        )

    def execute(self, command):

        return self.shell.execute(command)

    def test_01_command_registration(self):

        commands = set(
            self.shell.registry.list_commands()
        )

        self.assertEqual(
            len(commands),
            58
        )

        self.assertTrue(
            {
                "grep", "find", "head", "tail", "wc"
            }.issubset(commands)
        )

        self.assertIn(
            "TEXT PROCESSING [10]",
            self.execute("help")
        )

    def test_02_knowledge_coverage(self):

        self.assertEqual(
            set(KnowledgeBase().list_commands()),
            set(
                self.shell.registry.list_commands()
            )
        )

    def test_03_direct_grep(self):

        self.assertEqual(
            self.execute(
                "grep Mozilla notes.txt"
            ),
            "Mozilla\nMozilla Firefox"
        )

    def test_04_direct_find(self):

        self.assertEqual(
            self.execute(
                'find . -name "*.txt"'
            ),
            "/projects/demo/notes.txt"
        )

    def test_05_direct_head_and_tail(self):

        self.assertEqual(
            self.execute(
                "head -n 1 notes.txt"
            ),
            "Mozilla"
        )

        self.assertEqual(
            self.execute(
                "tail -n 1 notes.txt"
            ),
            "Linux"
        )

    def test_06_direct_word_count(self):

        self.assertEqual(
            self.execute("wc -l notes.txt"),
            "4"
        )

    def test_07_two_stage_pipeline(self):

        self.assertEqual(
            self.execute(
                "cat notes.txt | grep Mozilla"
            ),
            "Mozilla\nMozilla Firefox"
        )

    def test_08_three_stage_pipeline(self):

        self.assertEqual(
            self.execute(
                "cat notes.txt | grep Mozilla | wc -l"
            ),
            "2"
        )

    def test_09_four_stage_pipeline(self):

        self.assertEqual(
            self.execute(
                "cat notes.txt | grep Mozilla | head -n 1 | wc -w"
            ),
            "1"
        )

    def test_10_pipeline_redirection(self):

        result = self.execute(
            "cat notes.txt | grep Mozilla | wc -l > count.txt"
        )

        self.assertIn(
            "[OK]",
            result
        )

        self.assertEqual(
            self.execute("cat count.txt"),
            "2\n"
        )

    def test_11_pipeline_append(self):

        self.execute(
            "echo First > output.txt"
        )

        self.execute(
            "echo Second | cat >> output.txt"
        )

        self.assertEqual(
            self.execute("cat output.txt"),
            "First\nSecond\n"
        )

    def test_12_empty_pipeline_result(self):

        self.assertEqual(
            self.execute(
                "cat notes.txt | grep nonexistent | wc -l"
            ),
            "0"
        )

        self.execute(
            "grep nonexistent notes.txt > empty.txt"
        )

        self.assertEqual(
            self.execute("cat empty.txt"),
            ""
        )

    def test_13_aliases_in_pipelines(self):

        self.execute(
            "alias read cat notes.txt"
        )

        self.execute(
            "alias counter wc -l"
        )

        self.assertEqual(
            self.execute("read | counter"),
            "4"
        )

    def test_14_error_like_output_is_data(self):

        self.assertEqual(
            self.execute(
                'echo "Error: example" | grep Error'
            ),
            "Error: example"
        )

    def test_15_unknown_pipeline_stage(self):

        self.execute(
            "echo Important > output.txt"
        )

        result = self.execute(
            "cat notes.txt | unknownxyz > output.txt"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertEqual(
            self.execute("cat output.txt"),
            "Important\n"
        )

    def test_16_mutating_stage_rejection(self):

        before = self.shell.fs.tree("/")

        for command in (
            "echo Hello | rm notes.txt",
            "echo Hello | mkdir forbidden",
            "echo Hello | exit",
            "echo Hello | load --yes"
        ):

            with self.subTest(command=command):

                self.assertTrue(
                    self.execute(
                        command
                    ).startswith("Error:")
                )

        self.assertEqual(
            self.shell.fs.tree("/"),
            before
        )

        self.assertTrue(
            self.shell.session.running
        )

    def test_17_ambiguous_piped_input(self):

        result = self.execute(
            "echo Hello | head notes.txt"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

    def test_18_pipeline_output_limit(self):

        self.execute(
            "echo Original > output.txt"
        )

        with patch.object(
            self.shell.pipeline_executor,
            "MAX_OUTPUT_BYTES",
            4
        ):

            result = self.execute(
                "echo Hello | cat > output.txt"
            )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertEqual(
            self.execute("cat output.txt"),
            "Original\n"
        )

    def test_19_pipeline_history_integrity(self):

        command = "cat notes.txt | grep Mozilla | wc -l"

        before = len(
            self.shell.session.get_history()
        )

        self.execute(command)

        history = (
            self.shell.session.get_history()
        )

        self.assertEqual(
            len(history),
            before + 1
        )

        self.assertEqual(
            history[-1],
            command
        )

    def test_20_moxyai_and_autocomplete(self):

        result = self.execute(
            'moxyai ask "How do I use grep?"'
        )

        self.assertIn(
            "Command: grep",
            result
        )

        completion = CompletionEngine(
            self.shell
        )

        self.assertEqual(
            completion.complete("gre").text,
            "grep "
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

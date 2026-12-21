import unittest

from dataclasses import FrozenInstanceError
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from moxyshell.core.shell import MoxyShell
from moxyshell.core.completion import CompletionEngine

from moxyshell.services.tutorial import TutorialEngine
from moxyshell.services.moxyai.knowledge import KnowledgeBase


class TutorialTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

        self.shell.moxyai_commands.renderer = Mock()

        self.sandbox = MoxyShell()

        self.engine = TutorialEngine(
            shell_factory=lambda: self.sandbox
        )

        self.output = []

    def run_tutorial(self, answers):

        events = iter(answers)

        return self.engine.run(
            input_func=lambda prompt: next(events),
            emit=self.output.append
        )

    def lesson_answers(self):

        return [
            lesson.command
            for lesson in self.engine.lessons
        ]

    def test_01_lesson_count(self):

        self.assertEqual(
            self.engine.lesson_count,
            8
        )

    def test_02_immutable_lessons(self):

        with self.assertRaises(FrozenInstanceError):

            self.engine.lessons[0].title = "Modified"

    def test_03_lesson_catalog(self):

        catalog = self.engine.catalog()

        self.assertIn("MOXY ACADEMY", catalog)

        for index, lesson in enumerate(
            self.engine.lessons, start=1
        ):

            self.assertIn(
                f"{index:02d}. {lesson.title}",
                catalog
            )

    def test_04_command_matching(self):

        self.assertTrue(
            self.engine.matches("pwd", "pwd")
        )

        self.assertTrue(
            self.engine.matches(
                "mkdir   /projects/tutorial",
                "mkdir /projects/tutorial"
            )
        )

        self.assertTrue(
            self.engine.matches(
                "echo 'Hello Mozilla' > notes.txt",
                'echo "Hello Mozilla" > notes.txt'
            )
        )

    def test_05_invalid_command_matching(self):

        for command in (
            "ls",
            "exit",
            "save",
            "pwd | ls",
            "pwd > notes.txt",
            'echo "unterminated'
        ):

            with self.subTest(command=command):

                self.assertFalse(
                    self.engine.matches(
                        command,
                        "pwd"
                    )
                )

    def test_06_complete_training(self):

        result = self.run_tutorial(
            self.lesson_answers()
        )

        self.assertIn("[COMPLETE]", result)
        self.assertIn("8/8", result)

        self.assertEqual(
            sum(
                "[PASS] Lesson completed!" in line
                for line in self.output
            ),
            8
        )

    def test_07_hint_handling(self):

        self.run_tutorial(
            ["hint", "/exit"]
        )

        self.assertIn(
            "[HINT] Enter: pwd",
            self.output
        )

    def test_08_incorrect_input_recovery(self):

        answers = [
            "",
            "invalid",
            "ls"
        ] + self.lesson_answers()

        result = self.run_tutorial(answers)

        self.assertIn("[COMPLETE]", result)

        self.assertEqual(
            sum(
                "[TRY AGAIN]" in line
                for line in self.output
            ),
            2
        )

    def test_09_unapproved_command_protection(self):

        with patch.object(
            self.sandbox,
            "execute",
            wraps=self.sandbox.execute
        ) as execute:

            self.run_tutorial([
                "save",
                "rm -r /",
                "exit",
                "pwd",
                "/exit"
            ])

        execute.assert_called_once_with("pwd")

        self.assertTrue(
            self.sandbox.session.running
        )

    def test_10_virtual_file_creation(self):

        self.run_tutorial(
            self.lesson_answers()
        )

        self.assertEqual(
            self.sandbox.fs.read_file(
                "/projects/tutorial/notes.txt"
            ),
            "Hello Mozilla\nOpen source\n"
        )

    def test_11_filesystem_isolation(self):

        self.shell.execute(
            'write important.txt "Protected content"'
        )

        before = self.shell.fs.tree("/")

        self.run_tutorial(
            self.lesson_answers()
        )

        self.assertEqual(
            self.shell.fs.tree("/"),
            before
        )

        self.assertEqual(
            self.shell.fs.read_file("/important.txt"),
            "Protected content"
        )

        self.assertFalse(
            self.shell.fs.exists(
                "/projects/tutorial"
            )
        )

    def test_12_session_isolation(self):

        self.shell.execute("cd /projects")
        self.shell.execute("alias ll ls")

        before = (
            self.shell.session.current_directory,
            self.shell.session.theme,
            self.shell.session.get_history(),
            self.shell.session.aliases.copy()
        )

        self.run_tutorial(
            self.lesson_answers()
        )

        after = (
            self.shell.session.current_directory,
            self.shell.session.theme,
            self.shell.session.get_history(),
            self.shell.session.aliases.copy()
        )

        self.assertEqual(before, after)

    def test_13_manual_cancellation(self):

        result = self.run_tutorial([
            "pwd",
            "/exit"
        ])

        self.assertIn("[CANCELLED]", result)
        self.assertIn("1/8", result)

    def test_14_keyboard_interrupt(self):

        result = self.engine.run(
            input_func=Mock(
                side_effect=KeyboardInterrupt
            ),
            emit=self.output.append
        )

        self.assertIn("[CANCELLED]", result)
        self.assertIn("0/8", result)

    def test_15_eof_handling(self):

        result = self.engine.run(
            input_func=Mock(
                side_effect=EOFError
            ),
            emit=self.output.append
        )

        self.assertIn("[CANCELLED]", result)

    def test_16_progress_completion(self):

        self.run_tutorial(
            self.lesson_answers()
        )

        self.assertIn(
            "[====================] 100%",
            self.output
        )

    def test_17_command_registration(self):

        self.assertTrue(
            self.shell.registry.exists("tutorial")
        )

        self.assertEqual(
            len(self.shell.registry.list_commands()),
            58
        )

    def test_18_command_actions(self):

        self.assertIn(
            "MOXY ACADEMY",
            self.shell.execute("tutorial")
        )

        self.assertIn(
            "08. Build your first pipeline",
            self.shell.execute("tutorial list")
        )

        self.assertIn(
            "Usage:",
            self.shell.execute("tutorial help")
        )

        self.assertIn(
            "Unknown tutorial action",
            self.shell.execute("tutorial invalid")
        )

        self.assertIn(
            "Usage:",
            self.shell.execute("tutorial start extra")
        )

    def test_19_interactive_integration(self):

        answers = self.lesson_answers()

        with patch(
            "builtins.input",
            side_effect=answers
        ):

            with redirect_stdout(StringIO()):

                result = self.shell.execute(
                    "tutorial start"
                )

        self.assertIn("[COMPLETE]", result)
        self.assertIn("8/8", result)

        self.assertTrue(
            self.shell.session.running
        )

        self.assertFalse(
            self.shell.fs.exists(
                "/projects/tutorial"
            )
        )

    def test_20_help_knowledge_and_completion(self):

        kb = KnowledgeBase()

        self.assertEqual(
            set(kb.list_commands()),
            set(self.shell.registry.list_commands())
        )

        self.assertIn(
            "LEARNING [1]",
            self.shell.execute("help")
        )

        self.assertIn(
            "Command: tutorial",
            self.shell.execute("help tutorial")
        )

        self.assertIn(
            "Command: tutorial",
            self.shell.execute(
                'moxyai ask "How do I use tutorial?"'
            )
        )

        completion = CompletionEngine(self.shell)

        self.assertEqual(
            completion.complete("tut").text,
            "tutorial "
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

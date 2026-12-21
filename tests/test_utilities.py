import unittest

from unittest.mock import Mock, patch

from moxyshell.core.shell import MoxyShell
from moxyshell.core.completion import CompletionEngine
from moxyshell.services.moxyai.knowledge import KnowledgeBase


class UtilityIntegrationTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

        self.shell.moxyai_commands.renderer = Mock()

    def run_command(self, command):

        return self.shell.execute(command)

    def test_01_basename_absolute(self):

        self.assertEqual(
            self.run_command(
                "basename /projects/main.py"
            ),
            "main.py"
        )

    def test_02_basename_relative(self):

        self.assertEqual(
            self.run_command(
                "basename demo/notes.txt"
            ),
            "notes.txt"
        )

    def test_03_basename_trailing_slash(self):

        self.assertEqual(
            self.run_command(
                "basename /projects/demo/"
            ),
            "demo"
        )

    def test_04_basename_root(self):

        self.assertEqual(
            self.run_command("basename /"),
            "/"
        )

    def test_05_dirname_absolute(self):

        self.assertEqual(
            self.run_command(
                "dirname /projects/main.py"
            ),
            "/projects"
        )

    def test_06_dirname_relative(self):

        self.assertEqual(
            self.run_command(
                "dirname main.py"
            ),
            "."
        )

    def test_07_dirname_root(self):

        self.assertEqual(
            self.run_command("dirname /"),
            "/"
        )

    def test_08_quoted_virtual_path(self):

        self.assertEqual(
            self.run_command(
                'basename "/projects/My Documents/file.txt"'
            ),
            "file.txt"
        )

    def test_09_invalid_path_arguments(self):

        for command in (
            "basename",
            "basename one two",
            "dirname",
            'dirname ""'
        ):

            with self.subTest(command=command):

                self.assertTrue(
                    self.run_command(
                        command
                    ).startswith("Error:")
                )

    def test_10_which_builtin(self):

        self.assertEqual(
            self.run_command("which moxyai"),
            "Built-in command: moxyai"
        )

    def test_11_which_alias(self):

        self.run_command("alias ll ls")

        self.assertEqual(
            self.run_command("which ll"),
            "Alias: ll -> ls"
        )

    def test_12_which_unknown(self):

        self.assertEqual(
            self.run_command("which nonexistent"),
            "Unknown command: nonexistent"
        )

    def test_13_virtual_environment(self):

        result = self.run_command("env")

        self.assertIn("SHELL=MOXYSHELL", result)
        self.assertIn("MODE=VIRTUAL", result)

    def test_14_environment_variable_lookup(self):

        self.assertEqual(
            self.run_command("env VERSION"),
            self.shell.session.environment["VERSION"]
        )

    def test_15_host_environment_protection(self):

        with patch.dict(
            "os.environ",
            {
                "MOXY_HOST_SECRET": "private-secret"
            }
        ):

            result = self.run_command("env")

            self.assertNotIn(
                "MOXY_HOST_SECRET",
                result
            )

            self.assertNotIn(
                "private-secret",
                result
            )

            self.assertTrue(
                self.run_command(
                    "env MOXY_HOST_SECRET"
                ).startswith("Error:")
            )

    def test_16_history_confirmation(self):

        self.run_command("echo Hello")

        result = self.run_command(
            "clear-history"
        )

        self.assertIn("--yes", result)

        self.assertGreater(
            len(self.shell.session.get_history()),
            0
        )

    def test_17_history_clear(self):

        self.run_command("echo Hello")
        self.run_command("pwd")

        result = self.run_command(
            "clear-history --yes"
        )

        self.assertIn(
            "Command history cleared",
            result
        )

        self.assertEqual(
            self.shell.session.get_history(),
            []
        )

        self.assertTrue(
            self.shell.session.running
        )

    def test_18_history_filesystem_isolation(self):

        self.run_command(
            "touch important.txt"
        )

        self.run_command(
            "alias ll ls"
        )

        self.run_command("moxyai Hello")

        memory_count = (
            self.shell.moxyai_commands.engine.memory.count
        )

        self.run_command(
            "clear-history --yes"
        )

        self.assertTrue(
            self.shell.fs.is_file(
                "/important.txt"
            )
        )

        self.assertEqual(
            self.shell.session.aliases["ll"],
            "ls"
        )

        self.assertEqual(
            self.shell.moxyai_commands.engine.memory.count,
            memory_count
        )

    def test_19_command_registration(self):

        self.assertEqual(
            len(self.shell.registry.list_commands()),
            58
        )

        self.assertIn(
            "UTILITIES [6]",
            self.run_command("help")
        )

    def test_20_knowledge_and_completion(self):

        kb = KnowledgeBase()

        self.assertEqual(
            set(kb.list_commands()),
            set(self.shell.registry.list_commands())
        )

        completion = CompletionEngine(self.shell)

        self.assertEqual(
            completion.complete("base").text,
            "basename "
        )

        for command in (
            "basename",
            "dirname",
            "which",
            "env",
            "clear-history"
        ):

            with self.subTest(command=command):

                self.assertIn(
                    f"Command: {command}",
                    self.run_command(
                        f"help {command}"
                    )
                )

                self.assertIn(
                    f"Command: {command}",
                    self.run_command(
                        f'moxyai ask "How do I use {command}?"'
                    )
                )


if __name__ == "__main__":

    unittest.main(verbosity=2)

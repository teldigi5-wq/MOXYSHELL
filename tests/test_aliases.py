import unittest

from moxyshell.core.shell import MoxyShell
from moxyshell.core.aliases import AliasResolver


class AliasIntegrationTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

    def run_command(self, command):

        return self.shell.execute(command)

    def test_01_registration(self):

        commands = self.shell.registry.list_commands()

        self.assertIn("alias", commands)
        self.assertIn("unalias", commands)

    def test_02_create_alias(self):

        result = self.run_command("alias ll ls")

        self.assertIn("[OK]", result)

        self.assertEqual(
            self.shell.session.aliases["ll"],
            "ls"
        )

    def test_03_execute_alias(self):

        self.run_command("alias ll ls")

        self.assertEqual(
            self.run_command("ll"),
            self.run_command("ls")
        )

    def test_04_argument_forwarding(self):

        self.run_command("alias say echo")

        self.assertEqual(
            self.run_command('say "Hello Mozilla"'),
            "Hello Mozilla"
        )

    def test_05_quoted_expansion(self):

        self.run_command(
            'alias greet echo "Hello Mozilla"'
        )

        self.assertEqual(
            self.run_command("greet"),
            "Hello Mozilla"
        )

    def test_06_nested_alias(self):

        self.run_command("alias first echo")
        self.run_command("alias second first Hello")

        self.assertEqual(
            self.run_command("second Mozilla"),
            "Hello Mozilla"
        )

    def test_07_builtin_protection(self):

        result = self.run_command("alias ls echo")

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertNotIn(
            "ls",
            self.shell.session.aliases
        )

    def test_08_circular_alias_protection(self):

        self.run_command("alias first second")
        self.run_command("alias second first")

        result = self.run_command("first")

        self.assertIn(
            "Circular alias detected",
            result
        )

        self.assertTrue(
            self.shell.session.running
        )

    def test_09_remove_alias(self):

        self.run_command("alias ll ls")
        self.run_command("unalias ll")

        self.assertNotIn(
            "ll",
            self.shell.session.aliases
        )

        self.assertIn(
            "Unknown command",
            self.run_command("ll")
        )

    def test_10_session_isolation(self):

        self.run_command("alias ll ls")

        another = MoxyShell()

        self.assertNotIn(
            "ll",
            another.session.aliases
        )

    def test_11_history_preservation(self):

        self.run_command("alias say echo")
        self.run_command("say Mozilla")

        self.assertEqual(
            self.shell.session.get_history(),
            [
                "alias say echo",
                "say Mozilla"
            ]
        )

    def test_12_maximum_expansion_depth(self):

        aliases = {
            f"a{i}": f"a{i + 1}"
            for i in range(20)
        }

        with self.assertRaises(ValueError):

            AliasResolver.expand(
                "a0",
                [],
                aliases
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)

import unittest

from unittest.mock import Mock, patch

from moxyshell.core.shell import MoxyShell
from moxyshell.services.moxyai.knowledge import KnowledgeBase


class MozKitIntegrationTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

        self.shell.moxyai_commands.renderer = Mock()

    def run_command(self, command):
        return self.shell.execute(command)

    def test_01_registration(self):

        self.assertTrue(
            self.shell.registry.exists("mozkit")
        )

        self.assertEqual(
            len(self.shell.registry.list_commands()),
            58
        )

    def test_02_overview_and_help(self):

        overview = self.run_command("mozkit")

        self.assertIn("TOML", overview)
        self.assertIn("SLIIT Mozilla", overview)

        help_text = self.run_command("mozkit help")

        self.assertIn("mozkit apply", help_text)
        self.assertIn("mozkit plan", help_text)

    def test_03_list_presets(self):

        result = self.run_command("mozkit list")

        for name in (
            "developer",
            "security",
            "opensource"
        ):
            self.assertIn(name, result)

    def test_04_inspect_preset(self):

        result = self.run_command(
            "mozkit inspect developer"
        )

        self.assertIn("main.py", result)
        self.assertIn(".gitignore", result)
        self.assertIn("README.md", result)

    def test_05_plan_no_side_effects(self):

        before = self.shell.fs.tree("/")

        result = self.run_command(
            "mozkit plan developer"
        )

        self.assertIn("[READY]", result)
        self.assertIn("Preview only", result)

        self.assertEqual(
            self.shell.fs.tree("/"),
            before
        )

    def test_06_apply_and_file_access(self):

        result = self.run_command(
            "mozkit apply developer"
        )

        self.assertIn("[COMPLETE]", result)
        self.assertIn("Files created: 3", result)

        self.run_command(
            "cd /projects/mozkit-developer"
        )

        self.assertEqual(
            self.run_command("pwd"),
            "/projects/mozkit-developer"
        )

        self.assertIn(
            "Hello, Mozilla!",
            self.run_command("cat main.py")
        )

    def test_07_duplicate_workspace_protection(self):

        self.run_command(
            "mozkit apply developer"
        )

        result = self.run_command(
            "mozkit apply developer"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertIn(
            "already exists",
            result
        )

        plan = self.run_command(
            "mozkit plan developer"
        )

        self.assertIn("[BLOCKED]", plan)

    def test_08_invalid_arguments(self):

        self.assertIn(
            "Usage:",
            self.run_command("mozkit apply")
        )

        self.assertIn(
            "Unknown MozKit action",
            self.run_command("mozkit invalid")
        )

        self.assertTrue(
            self.run_command(
                "mozkit apply nonexistent"
            ).startswith("Error:")
        )

    def test_09_moxyai_integration(self):

        kb = KnowledgeBase()

        self.assertIsNotNone(
            kb.get_command("mozkit")
        )

        result = self.run_command(
            'moxyai ask "How do I use mozkit?"'
        )

        self.assertIn("Command: mozkit", result)
        self.assertIn("mozkit apply", result)

    def test_10_interruption_preserves_session(self):

        with patch.object(
            self.shell.fs,
            "write_file",
            side_effect=KeyboardInterrupt
        ):

            result = self.run_command(
                "mozkit apply security"
            )

        self.assertIn("[CANCELLED]", result)

        self.assertTrue(self.shell.session.running)

        self.assertFalse(
            self.shell.fs.exists(
                "/projects/mozkit-security"
            )
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

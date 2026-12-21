import unittest

from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from moxyshell.core.shell import MoxyShell


class MoxyAIIntegrationTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

        self.controller = self.shell.moxyai_commands

        self.controller.renderer = Mock()

        self.engine = self.controller.engine

    def run_command(self, command):

        return self.shell.execute(command)

    def test_01_command_registration(self):

        expected = {
            "moxyai",
            "moxyai-mode",
            "moxyai-history",
            "moxyai-reset",
            "moxyai-info"
        }

        registered = set(
            self.shell.registry.list_commands()
        )

        self.assertTrue(
            expected.issubset(registered)
        )

        self.assertEqual(len(registered), 58)

    def test_02_direct_question(self):

        result = self.run_command("moxyai Hello")

        self.assertIn("MOXYAI [MOXY]", result)
        self.assertIn("Offline simulation", result)

        self.controller.renderer.animate.assert_called_once()

    def test_03_explicit_question(self):

        result = self.run_command(
            'moxyai ask "How do I use mkdir?"'
        )

        self.assertIn("Command: mkdir", result)
        self.assertIn("Syntax:", result)

    def test_04_missing_question(self):

        result = self.run_command("moxyai ask")

        self.assertTrue(
            result.startswith("Usage:")
        )

        self.controller.renderer.animate.assert_not_called()

    def test_05_help_reference(self):

        result = self.run_command("moxyai help")

        self.assertIn(
            "MOXYAI COMMAND REFERENCE",
            result
        )

        self.assertIn("moxyai chat", result)
        self.assertIn("moxyai-mode", result)

    def test_06_personality_listing(self):

        result = self.run_command("moxyai-mode")

        for mode in (
            "moxy",
            "architect",
            "sentinel",
            "explorer",
            "nova"
        ):
            self.assertIn(mode, result.lower())

    def test_07_personality_switching(self):

        result = self.run_command(
            "moxyai-mode architect"
        )

        self.assertIn("ARCHITECT", result)

        response = self.run_command("moxyai Hello")

        self.assertIn(
            "MOXYAI [ARCHITECT]",
            response
        )

    def test_08_invalid_personality(self):

        result = self.run_command(
            "moxyai-mode invalid"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertEqual(
            self.engine.personality.value,
            "moxy"
        )

    def test_09_dynamic_directory_context(self):

        self.run_command("mkdir /demo")
        self.run_command("cd /demo")

        result = self.run_command(
            'moxyai "Where am I?"'
        )

        self.assertIn("/demo", result)

    def test_10_dynamic_file_context(self):

        self.run_command("mkdir /demo")
        self.run_command("cd /demo")
        self.run_command("touch example.txt")

        result = self.run_command(
            'moxyai "What files are here?"'
        )

        self.assertIn("example.txt", result)

    def test_11_conversation_history(self):

        self.run_command("moxyai Hello")

        result = self.run_command("moxyai-history")

        self.assertIn("Hello", result)
        self.assertEqual(self.engine.memory.count, 1)

    def test_12_reset_preserves_filesystem(self):

        self.run_command("touch important.txt")
        self.run_command("moxyai-mode sentinel")
        self.run_command("moxyai Hello")

        result = self.run_command("moxyai-reset")

        self.assertIn("Reset complete", result)
        self.assertEqual(self.engine.memory.count, 0)

        self.assertEqual(
            self.engine.personality.value,
            "moxy"
        )

        self.assertTrue(
            self.shell.fs.is_file("/important.txt")
        )

    def test_13_request_cancellation(self):

        self.controller.renderer.animate.side_effect = (
            KeyboardInterrupt
        )

        result = self.run_command("moxyai Hello")

        self.assertIn("[CANCELLED]", result)
        self.assertEqual(self.engine.memory.count, 0)
        self.assertTrue(self.shell.session.running)

    def test_14_chat_mode_exit(self):

        output = StringIO()

        with patch(
            "builtins.input",
            side_effect=["Hello", "/exit"]
        ):
            with redirect_stdout(output):
                result = self.run_command("moxyai chat")

        self.assertIn(
            "MOXYAI INTERACTIVE MODE",
            output.getvalue()
        )

        self.assertIn(
            "Returned to MOXYSHELL",
            result
        )

        self.assertTrue(self.shell.session.running)
        self.assertEqual(self.engine.memory.count, 1)

    def test_15_session_isolation(self):

        self.run_command("moxyai Hello")
        self.run_command("moxyai-mode nova")

        another = MoxyShell()

        other_engine = another.moxyai_commands.engine

        self.assertEqual(other_engine.memory.count, 0)

        self.assertEqual(
            other_engine.personality.value,
            "moxy"
        )

    def test_16_engine_information(self):

        result = self.run_command("moxyai-info")

        self.assertIn("Registered Commands: 58", result)
        self.assertIn("Documented Commands: 58", result)
        self.assertIn("Network Required: False", result)
        self.assertIn("Autonomous Execution: False", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)

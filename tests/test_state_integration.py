import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from moxyshell.core.shell import MoxyShell
from moxyshell.core.completion import CompletionEngine
from moxyshell.services.state import StateStore
from moxyshell.services.moxyai.knowledge import KnowledgeBase


class StateIntegrationTests(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        self.path = (
            Path(self.directory.name)
            / "state.json"
        )

        self.store = StateStore(self.path)

        self.shell = MoxyShell()

        self.shell.state_commands.store = (
            self.store
        )

        self.shell.moxyai_commands.renderer = Mock()

    def run_command(self, command):

        return self.shell.execute(command)

    def populate(self):

        self.run_command(
            "mkdir /projects/demo"
        )

        self.run_command(
            "cd /projects/demo"
        )

        self.run_command(
            'write notes.txt "Original content"'
        )

        self.run_command("alias ll ls")

        self.run_command("theme midnight")

    def test_01_command_registration(self):

        registered = set(
            self.shell.registry.list_commands()
        )

        self.assertEqual(
            len(registered),
            58
        )

        self.assertTrue(
            {"save", "load", "state"}.issubset(
                registered
            )
        )

    def test_02_complete_help_coverage(self):

        knowledge = KnowledgeBase()

        self.assertEqual(
            set(knowledge.list_commands()),
            set(
                self.shell.registry.list_commands()
            )
        )

        for command in ("save", "load", "state"):

            with self.subTest(command=command):

                output = self.run_command(
                    f"help {command}"
                )

                self.assertIn(
                    f"Command: {command}",
                    output
                )

                self.assertIn(
                    "Syntax:",
                    output
                )

    def test_03_moxyai_knowledge(self):

        result = self.run_command(
            'moxyai ask "How do I use save?"'
        )

        self.assertIn(
            "Command: save",
            result
        )

    def test_04_missing_snapshot(self):

        self.assertIn(
            "Not found",
            self.run_command("state")
        )

        self.assertTrue(
            self.run_command("load").startswith(
                "Error:"
            )
        )

        self.assertTrue(
            self.run_command(
                "load --yes"
            ).startswith("Error:")
        )

    def test_05_workspace_save(self):

        self.populate()

        output = self.run_command("save")

        self.assertIn(
            "[COMPLETE]",
            output
        )

        self.assertTrue(
            self.path.is_file()
        )

    def test_06_snapshot_information(self):

        self.populate()

        self.run_command("save")

        result = self.run_command("state")

        for item in (
            "WORKSPACE STATE",
            "JSON",
            "Available",
            "Manual",
            "Midnight",
            "/projects/demo",
            "Not persisted"
        ):

            self.assertIn(item, result)

    def test_07_restore_preview_is_non_destructive(self):

        self.populate()

        self.run_command("save")

        self.run_command(
            'write notes.txt "Unsaved content"'
        )

        before = self.shell.fs.tree("/")

        output = self.run_command("load")

        self.assertIn(
            "RESTORE PREVIEW",
            output
        )

        self.assertIn(
            "load --yes",
            output
        )

        self.assertEqual(
            self.run_command("cat notes.txt"),
            "Unsaved content"
        )

        self.assertEqual(
            self.shell.fs.tree("/"),
            before
        )

    def test_08_confirmed_restoration(self):

        self.populate()

        self.run_command("save")

        self.run_command(
            'write notes.txt "Changed content"'
        )

        self.run_command("theme arctic")

        self.run_command("unalias ll")

        output = self.run_command("load --yes")

        self.assertIn(
            "[COMPLETE]",
            output
        )

        self.assertEqual(
            self.run_command("cat notes.txt"),
            "Original content"
        )

        self.assertEqual(
            self.shell.session.theme,
            "midnight"
        )

        self.assertIn(
            "notes.txt",
            self.run_command("ll")
        )

    def test_09_independent_session_restoration(self):

        self.populate()

        self.run_command("save")

        another = MoxyShell()

        another.state_commands.store = (
            self.store
        )

        self.assertFalse(
            another.fs.exists("/projects/demo")
        )

        output = another.execute("load --yes")

        self.assertIn(
            "[COMPLETE]",
            output
        )

        self.assertEqual(
            another.execute("pwd"),
            "/projects/demo"
        )

        self.assertEqual(
            another.execute("cat notes.txt"),
            "Original content"
        )

    def test_10_invalid_arguments(self):

        for command in (
            "save invalid",
            "state invalid",
            "load invalid",
            "load --yes extra"
        ):

            with self.subTest(command=command):

                self.assertTrue(
                    self.run_command(
                        command
                    ).startswith("Usage:")
                )

        self.assertFalse(
            self.path.exists()
        )

    def test_11_corrupt_snapshot_preserves_workspace(self):

        self.populate()

        self.path.write_text(
            "{invalid-json",
            encoding="utf-8"
        )

        before = self.shell.fs.tree("/")

        result = self.run_command("load --yes")

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertEqual(
            self.shell.fs.tree("/"),
            before
        )

        self.assertTrue(
            self.shell.session.running
        )

    def test_12_corrupt_snapshot_inspection(self):

        self.path.write_text(
            "{invalid-json",
            encoding="utf-8"
        )

        for command in ("state", "load"):

            with self.subTest(command=command):

                result = self.run_command(
                    command
                )

                self.assertTrue(
                    result.startswith("Error:")
                )

    def test_13_save_failure_preserves_snapshot(self):

        self.populate()

        self.run_command("save")

        before = self.path.read_bytes()

        with patch(
            'moxyshell.services.state.os.replace',
            side_effect=OSError("Simulated failure")
        ):

            result = self.run_command("save")

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertEqual(
            self.path.read_bytes(),
            before
        )

        self.assertTrue(
            self.shell.session.running
        )

    def test_14_current_history_preservation(self):

        self.run_command("echo First")

        self.run_command("save")

        self.run_command("echo Second")

        self.run_command("load --yes")

        history = self.shell.session.get_history()

        self.assertIn(
            "echo First",
            history
        )

        self.assertIn(
            "echo Second",
            history
        )

        self.assertIn(
            "load --yes",
            history
        )

        self.assertNotIn(
            "history",
            self.store.read()["session"]
        )

    def test_15_autocomplete_integration(self):

        engine = CompletionEngine(
            self.shell
        )

        self.assertEqual(
            engine.complete("sav").text,
            "save "
        )

        self.assertEqual(
            engine.complete("loa").text,
            "load "
        )

        self.assertIn(
            "state",
            engine.complete("sta").candidates
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

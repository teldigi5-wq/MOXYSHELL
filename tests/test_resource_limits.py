import unittest
from io import StringIO
from unittest.mock import patch

from moxyshell.core import limits
from moxyshell.core.aliases import AliasResolver
from moxyshell.core.parser import parse_command
from moxyshell.core.pipeline import PipelineParser
from moxyshell.core.session import ShellSession
from moxyshell.core.shell import MoxyShell
from moxyshell.services.state import StateStore
from moxyshell.ui.line_editor import InteractiveLineEditor


class CommandBudgetTests(unittest.TestCase):
    def setUp(self):
        self.shell = MoxyShell()

    def test_boundary_accepted(self):
        payload = "a" * (limits.MAX_COMMAND_LENGTH - len("echo "))
        self.assertEqual(self.shell.execute("echo " + payload), payload)

    def test_overlong_command_never_stored_or_executed(self):
        command = "touch /unexpected " + "a" * limits.MAX_COMMAND_LENGTH
        self.assertIn("Maximum command length exceeded", self.shell.execute(command))
        self.assertEqual(self.shell.session.get_history(), [])
        self.assertFalse(self.shell.fs.exists("/unexpected"))
        self.assertEqual(self.shell.execute("echo ready"), "ready")

    def test_oversized_whitespace_is_rejected(self):
        self.assertIn("Maximum command length exceeded",
                      self.shell.execute(" " * (limits.MAX_COMMAND_LENGTH + 1)))
        self.assertEqual(self.shell.session.get_history(), [])

    def test_non_text_input_rejected_without_mutation(self):
        for invalid in (None, 123, b"echo hi"):
            with self.subTest(invalid=invalid):
                self.assertIn("Command input must be a string", self.shell.execute(invalid))
        self.assertEqual(self.shell.session.get_history(), [])

    def test_parser_argument_boundary(self):
        self.assertEqual(len(parse_command("echo" + " x" * limits.MAX_ARGUMENTS)[1]),
                         limits.MAX_ARGUMENTS)
        with self.assertRaisesRegex(ValueError, "Maximum command arguments"):
            parse_command("echo" + " x" * (limits.MAX_ARGUMENTS + 1))

    def test_pipeline_argument_limit_before_execution(self):
        command = "echo x | cat" + " x" * (limits.MAX_ARGUMENTS + 1)
        with self.assertRaisesRegex(ValueError, "Maximum command arguments"):
            PipelineParser.parse(command)

    def test_existing_stage_limit(self):
        valid = " | ".join(["echo x"] + ["cat"] * (PipelineParser.MAX_STAGES - 1))
        self.assertEqual(len(PipelineParser.parse(valid).stages), PipelineParser.MAX_STAGES)
        with self.assertRaisesRegex(ValueError, "Maximum pipeline stages"):
            PipelineParser.parse(valid + " | cat")

    def test_alias_expansion_aggregate_argument_limit(self):
        aliases = {"a": "b x x", "b": "echo y y"}
        with patch.object(limits, "MAX_ARGUMENTS", 3):
            with self.assertRaisesRegex(ValueError, "Maximum command arguments"):
                AliasResolver.expand("a", [], aliases)

    def test_alias_expansion_aggregate_length(self):
        aliases = {"a": "b " + "x" * 40_000, "b": "echo " + "y" * 40_000}
        with self.assertRaisesRegex(ValueError, "Maximum expanded command length"):
            AliasResolver.expand("a", [], aliases)

    def test_alias_expansion_with_redirect_group(self):
        self.shell.session.set_alias("a", "echo" + " x" * limits.MAX_ARGUMENTS)
        result = self.shell.execute("a y > /unexpected")
        self.assertIn("Maximum command arguments", result)
        self.assertFalse(self.shell.fs.exists("/unexpected"))


class SessionBudgetTests(unittest.TestCase):
    def test_history_evicts_oldest_by_count(self):
        session = ShellSession()
        with patch.object(limits, "MAX_HISTORY_ENTRIES", 3):
            for n in range(5):
                session.add_history(f"echo {n}")
        self.assertEqual(session.get_history(), ["echo 2", "echo 3", "echo 4"])

    def test_history_evicts_oldest_by_characters(self):
        session = ShellSession()
        with patch.object(limits, "MAX_HISTORY_CHARS", 11):
            for command in ("aaa", "bbbb", "ccccc"):
                session.add_history(command)
        self.assertEqual(session.get_history(), ["bbbb", "ccccc"])

    def test_history_direct_oversized_input_not_retained(self):
        session = ShellSession()
        with self.assertRaisesRegex(ValueError, "Maximum command length"):
            session.add_history("x" * (limits.MAX_COMMAND_LENGTH + 1))
        self.assertEqual(session.get_history(), [])

    def test_alias_count_limit_allows_replacement_and_removal(self):
        session = ShellSession()
        with patch.object(limits, "MAX_ALIASES", 1):
            session.set_alias("a", "echo")
            with self.assertRaisesRegex(ValueError, "Too many aliases"):
                session.set_alias("b", "pwd")
            self.assertEqual(session.aliases, {"a": "echo"})
            session.set_alias("a", "pwd")
            session.remove_alias("a")
            session.set_alias("b", "pwd")
        self.assertEqual(session.aliases, {"b": "pwd"})

    def test_alias_storage_budget_rejects_without_mutation(self):
        session = ShellSession()
        with patch.object(limits, "MAX_ALIAS_CHARS", 8):
            session.set_alias("a", "echo")
            with self.assertRaisesRegex(ValueError, "Maximum alias storage"):
                session.set_alias("b", "echo")
        self.assertEqual(session.aliases, {"a": "echo"})

    def test_restored_aliases_use_same_budget(self):
        shell = MoxyShell()
        store = StateStore()
        data = store.capture(shell)
        data["session"]["aliases"] = {"a": "echo", "b": "echo"}
        with patch.object(limits, "MAX_ALIAS_CHARS", 8):
            with self.assertRaisesRegex(ValueError, "Maximum alias storage"):
                store.validate(data, shell)
        self.assertEqual(shell.session.aliases, {})


class EditorBudgetTests(unittest.TestCase):
    def simulate(self, keys, maximum=6, width=80):
        output = StringIO()
        events = iter(keys)
        editor = InteractiveLineEditor(
            MoxyShell(), stream=output, key_reader=lambda: next(events),
            terminal_width=lambda: width
        )
        with patch.object(limits, "MAX_COMMAND_LENGTH", maximum):
            result = editor.read("$ ")
        return result, output.getvalue()

    def test_exact_limit_is_not_truncated(self):
        result, _ = self.simulate(list("abcdef") + ["\n"])
        self.assertEqual(result, "abcdef")

    def test_overflow_discards_whole_command(self):
        result, output = self.simulate(list("abcdefghi") + ["\n"])
        self.assertEqual(result, "")
        self.assertIn("input discarded", output)

    def test_ctrl_u_clears_overflow_explicitly(self):
        result, _ = self.simulate(list("abcdefg") + ["\x15", "o", "k", "\n"])
        self.assertEqual(result, "ok")

    def test_completion_overflow_discards(self):
        result, output = self.simulate(["m", "k", "d", "\t", "\n"], maximum=4)
        self.assertEqual(result, "")
        self.assertIn("input discarded", output)

    def test_unicode_viewport_and_long_line_preserved(self):
        text = "echo " + "漢" * 100
        result, _ = self.simulate(list(text) + ["\n"], maximum=200, width=18)
        self.assertEqual(result, text)

import unittest

from dataclasses import FrozenInstanceError

from moxyshell.services.moxyai.models import Intent
from moxyshell.services.moxyai.intents import IntentRecognizer

from moxyshell.services.moxyai.knowledge import (
    KnowledgeBase,
    KnowledgeEntry,
    COMMANDS,
    TOPICS,
    RANDOM_RESPONSES,
)


class KnowledgeBaseTests(unittest.TestCase):

    def setUp(self):
        self.kb = KnowledgeBase(seed=42)
        self.recognizer = IntentRecognizer()

    def test_01_command_count(self):
        self.assertEqual(self.kb.command_count, 58)

    def test_02_topic_count(self):
        self.assertEqual(self.kb.topic_count, 10)

    def test_03_command_lookup(self):
        self.assertIsInstance(
            self.kb.get_command("mkdir"),
            KnowledgeEntry
        )

    def test_04_case_insensitive_lookup(self):
        self.assertEqual(
            self.kb.get_command("MKDIR"),
            self.kb.get_command("mkdir")
        )

    def test_05_whitespace_lookup(self):
        self.assertEqual(
            self.kb.get_command("  ls  "),
            self.kb.get_command("ls")
        )

    def test_06_unknown_command(self):
        self.assertIsNone(
            self.kb.get_command("nonexistent")
        )

    def test_07_invalid_command_type(self):
        with self.assertRaises(TypeError):
            self.kb.get_command(123)

    def test_08_command_listing(self):
        self.assertEqual(
            self.kb.list_commands(),
            tuple(sorted(COMMANDS))
        )

    def test_09_all_commands_documented(self):
        for name in self.kb.list_commands():
            with self.subTest(command=name):
                entry = self.kb.get_command(name)
                self.assertTrue(entry.title)
                self.assertTrue(entry.description)
                self.assertTrue(entry.syntax)
                self.assertTrue(entry.examples)

    def test_10_mkdir_syntax(self):
        self.assertEqual(
            self.kb.get_command("mkdir").syntax,
            "mkdir [-p] <path>"
        )

    def test_11_download_limits(self):
        text = self.kb.get_command("download").render()
        self.assertIn("0.1", text)
        self.assertIn("500", text)
        self.assertIn("25 MB", text)

    def test_12_download_cancellation(self):
        self.assertIn(
            "Ctrl+C",
            self.kb.get_command("download").render()
        )

    def test_13_simulation_disclosure(self):
        self.assertIn(
            "No real network transfer",
            self.kb.get_command("download").render()
        )

    def test_14_filesystem_disclosure(self):
        self.assertIn(
            "in memory",
            self.kb.get_topic(Intent.FILESYSTEM).render()
        )

    def test_15_security_guidance(self):
        self.assertIn(
            "multi-factor authentication",
            self.kb.get_topic(Intent.SECURITY).render()
        )

    def test_16_programming_guidance(self):
        self.assertIn(
            "tests",
            self.kb.get_topic(Intent.PROGRAMMING).render()
        )

    def test_17_mozilla_knowledge(self):
        self.assertIn(
            "Firefox",
            self.kb.get_topic(Intent.MOZILLA).render()
        )

    def test_18_mozkit_disclosure(self):
        self.assertIn(
            "not been verified",
            self.kb.get_topic(Intent.MOZKIT).render()
        )

    def test_19_unknown_topic(self):
        self.assertIsNone(
            self.kb.get_topic(Intent.UNKNOWN)
        )

    def test_20_invalid_topic_type(self):
        with self.assertRaises(TypeError):
            self.kb.get_topic("security")

    def test_21_command_intent_integration(self):
        match = self.recognizer.recognize(
            "How do I use mkdir?"
        )
        self.assertEqual(
            self.kb.lookup(match),
            self.kb.get_command("mkdir")
        )

    def test_22_topic_intent_integration(self):
        match = self.recognizer.recognize(
            "Explain password security"
        )
        self.assertEqual(
            self.kb.lookup(match),
            self.kb.get_topic(Intent.SECURITY)
        )

    def test_23_motivation_response(self):
        self.assertIn(
            self.kb.random_response(Intent.MOTIVATION),
            RANDOM_RESPONSES[Intent.MOTIVATION]
        )

    def test_24_joke_response(self):
        self.assertIn(
            self.kb.random_response(Intent.JOKE),
            RANDOM_RESPONSES[Intent.JOKE]
        )

    def test_25_thanks_response(self):
        self.assertIn(
            self.kb.random_response(Intent.THANKS),
            RANDOM_RESPONSES[Intent.THANKS]
        )

    def test_26_no_immediate_repetition(self):
        previous = self.kb.random_response(Intent.JOKE)

        for _ in range(20):
            current = self.kb.random_response(Intent.JOKE)
            self.assertNotEqual(previous, current)
            previous = current

    def test_27_seeded_randomization(self):
        first = KnowledgeBase(seed=100)
        second = KnowledgeBase(seed=100)

        self.assertEqual(
            [first.random_response(Intent.JOKE)
             for _ in range(10)],
            [second.random_response(Intent.JOKE)
             for _ in range(10)]
        )

    def test_28_immutable_knowledge(self):
        with self.assertRaises(TypeError):
            COMMANDS["ls"] = None

        with self.assertRaises(TypeError):
            TOPICS[Intent.HELP] = None

        with self.assertRaises(FrozenInstanceError):
            self.kb.get_command("ls").title = "Changed"

    def test_29_unknown_answer(self):
        match = self.recognizer.recognize("xyz abc 123")
        self.assertIsNone(self.kb.answer(match))

    def test_30_registered_command_coverage(self):
        from moxyshell.core.shell import MoxyShell

        shell = MoxyShell()

        registered = set(shell.registry.list_commands())
        documented = set(self.kb.list_commands())

        self.assertEqual(registered, documented)


if __name__ == "__main__":
    unittest.main(verbosity=2)

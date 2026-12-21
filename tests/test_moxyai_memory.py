import unittest

from dataclasses import FrozenInstanceError

from moxyshell.services.moxyai.memory import (
    ConversationMemory,
    MemoryRecord
)


class ConversationMemoryTests(unittest.TestCase):

    def setUp(self):
        self.memory = ConversationMemory()

    def add(self, question="How do I use mkdir?",
            answer="Use mkdir projects.",
            intent="command_help",
            personality="moxy"):

        return self.memory.remember(
            question, answer, intent, personality
        )

    def test_01_default_capacity(self):
        self.assertEqual(self.memory.capacity, 50)

    def test_02_custom_capacity(self):
        self.assertEqual(
            ConversationMemory(10).capacity, 10
        )

    def test_03_invalid_capacity(self):
        for value in (0, -1, 501):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    ConversationMemory(value)

    def test_04_invalid_capacity_type(self):
        for value in (True, "50", 2.5, None):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    ConversationMemory(value)

    def test_05_initial_empty_state(self):
        self.assertTrue(self.memory.is_empty)
        self.assertEqual(self.memory.count, 0)
        self.assertEqual(self.memory.total_recorded, 0)

    def test_06_record_creation(self):
        self.assertIsInstance(self.add(), MemoryRecord)

    def test_07_record_content(self):
        record = self.add()
        self.assertEqual(record.question, "How do I use mkdir?")
        self.assertEqual(record.answer, "Use mkdir projects.")
        self.assertEqual(record.intent, "command_help")
        self.assertEqual(record.personality, "moxy")

    def test_08_sequence_numbers(self):
        self.assertEqual(self.add().sequence, 1)
        self.assertEqual(self.add().sequence, 2)
        self.assertEqual(self.add().sequence, 3)

    def test_09_timestamp(self):
        self.assertIsNotNone(self.add().timestamp.tzinfo)

    def test_10_whitespace_normalization(self):
        record = self.add(
            "  Question  ", "  Answer  ",
            " HELP ", " MOXY "
        )
        self.assertEqual(record.question, "Question")
        self.assertEqual(record.answer, "Answer")
        self.assertEqual(record.intent, "help")
        self.assertEqual(record.personality, "moxy")

    def test_11_empty_question(self):
        with self.assertRaises(ValueError):
            self.add(question=" ")

    def test_12_empty_answer(self):
        with self.assertRaises(ValueError):
            self.add(answer="")

    def test_13_invalid_question_type(self):
        with self.assertRaises(TypeError):
            self.add(question=123)

    def test_14_invalid_answer_type(self):
        with self.assertRaises(TypeError):
            self.add(answer=None)

    def test_15_question_length_limit(self):
        with self.assertRaises(ValueError):
            self.add(question="x" * 4097)

    def test_16_answer_length_limit(self):
        with self.assertRaises(ValueError):
            self.add(answer="x" * 16385)

    def test_17_control_character_rejection(self):
        for value in ("\x00", "\x1b", "\x7f", "\x9b"):
            with self.subTest(value=repr(value)):
                with self.assertRaises(ValueError):
                    self.add(question="Hello" + value)

    def test_18_failed_record_preserves_state(self):
        self.add()

        with self.assertRaises(ValueError):
            self.add(answer="")

        self.assertEqual(self.memory.count, 1)
        self.assertEqual(self.memory.total_recorded, 1)

    def test_19_history_order(self):
        for index in range(5):
            self.add(question=f"Question {index}")

        self.assertEqual(
            [r.sequence for r in self.memory.get_history()],
            [1, 2, 3, 4, 5]
        )

    def test_20_recent_records(self):
        for index in range(10):
            self.add(question=f"Question {index}")

        self.assertEqual(
            [r.sequence for r in self.memory.recent(3)],
            [8, 9, 10]
        )

    def test_21_last_record(self):
        self.assertIsNone(self.memory.last())
        record = self.add()
        self.assertEqual(self.memory.last(), record)

    def test_22_zero_and_invalid_limits(self):
        self.add()
        self.assertEqual(self.memory.recent(0), ())
        self.assertEqual(self.memory.search("mkdir", 0), ())
        self.assertEqual(self.memory.by_intent("command_help", 0), ())

        with self.assertRaises(ValueError):
            self.memory.recent(-1)

        with self.assertRaises(TypeError):
            self.memory.recent(True)

    def test_23_capacity_eviction(self):
        self.memory = ConversationMemory(3)

        for index in range(5):
            self.add(question=f"Question {index}")

        self.assertEqual(self.memory.count, 3)
        self.assertEqual(self.memory.total_recorded, 5)

        self.assertEqual(
            [r.sequence for r in self.memory.get_history()],
            [3, 4, 5]
        )

    def test_24_question_search(self):
        self.add(question="Explain Mozilla")
        self.assertEqual(
            len(self.memory.search("MOZILLA")), 1
        )

    def test_25_answer_search(self):
        self.add(answer="Use Firefox for browsing.")
        self.assertEqual(
            len(self.memory.search("firefox")), 1
        )

    def test_26_search_order_and_limit(self):
        for _ in range(5):
            self.add()

        self.assertEqual(
            [r.sequence for r in self.memory.search("mkdir", 2)],
            [5, 4]
        )

        self.assertEqual(self.memory.search("unrelated"), ())

    def test_27_intent_filtering(self):
        self.add(intent="security")
        self.add(intent="programming")
        self.add(intent="security")

        self.assertEqual(
            [r.sequence for r in self.memory.by_intent("SECURITY")],
            [3, 1]
        )

    def test_28_memory_immutability(self):
        record = self.add()

        with self.assertRaises(FrozenInstanceError):
            record.question = "Modified"

        self.assertIsInstance(
            self.memory.get_history(), tuple
        )

    def test_29_session_isolation(self):
        first = ConversationMemory()
        second = ConversationMemory()

        first.remember("Question", "Answer")

        self.assertEqual(first.count, 1)
        self.assertEqual(second.count, 0)

    def test_30_summary_and_clear(self):
        self.memory = ConversationMemory(2)

        for _ in range(3):
            self.add()

        summary = self.memory.summary()

        self.assertEqual(summary["stored_turns"], 2)
        self.assertEqual(summary["capacity"], 2)
        self.assertEqual(summary["total_recorded"], 3)
        self.assertEqual(summary["evicted_turns"], 1)
        self.assertFalse(summary["persistent"])

        self.assertEqual(self.memory.clear(), 2)
        self.assertTrue(self.memory.is_empty)
        self.assertEqual(self.memory.total_recorded, 0)
        self.assertEqual(self.add().sequence, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)

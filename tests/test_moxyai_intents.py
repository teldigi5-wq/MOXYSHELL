import unittest

from moxyshell.services.moxyai.models import (
    Intent,
    IntentMatch,
    MoxyRequest,
)

from moxyshell.services.moxyai.intents import (
    IntentRecognizer,
)


class IntentRecognitionTests(unittest.TestCase):

    def setUp(self):
        self.recognizer = IntentRecognizer()

    def expect(self, text, intent):
        result = self.recognizer.recognize(text)
        self.assertEqual(result.intent, intent)
        return result

    def test_01_greeting(self):
        self.expect("Hello Moxy", Intent.GREETING)

    def test_02_farewell(self):
        self.expect("Goodbye", Intent.FAREWELL)

    def test_03_help(self):
        self.expect("Help me", Intent.HELP)

    def test_04_command_help(self):
        self.expect(
            "How do I use mkdir?",
            Intent.COMMAND_HELP
        )

    def test_05_filesystem(self):
        self.expect(
            "How do I create a file?",
            Intent.FILESYSTEM
        )

    def test_06_download(self):
        self.expect(
            "Download a package",
            Intent.DOWNLOAD
        )

    def test_07_system_status(self):
        self.expect(
            "Show system status",
            Intent.SYSTEM_STATUS
        )

    def test_08_security(self):
        self.expect(
            "Explain password security",
            Intent.SECURITY
        )

    def test_09_programming(self):
        self.expect(
            "Teach me Python",
            Intent.PROGRAMMING
        )

    def test_10_mozilla(self):
        self.expect(
            "Tell me about Mozilla",
            Intent.MOZILLA
        )

    def test_11_mozkit(self):
        self.expect(
            "What is MozKit?",
            Intent.MOZKIT
        )

    def test_12_identity(self):
        self.expect(
            "Who are you?",
            Intent.IDENTITY
        )

    def test_13_personality(self):
        self.expect(
            "Change personality",
            Intent.PERSONALITY
        )

    def test_14_memory(self):
        self.expect(
            "What did I ask?",
            Intent.MEMORY
        )

    def test_15_motivation(self):
        self.expect(
            "Motivate me",
            Intent.MOTIVATION
        )

    def test_16_joke(self):
        self.expect(
            "Tell me a joke",
            Intent.JOKE
        )

    def test_17_thanks(self):
        self.expect(
            "Thank you",
            Intent.THANKS
        )

    def test_18_unknown(self):
        self.expect(
            "xyz abc 123",
            Intent.UNKNOWN
        )

    def test_19_case_insensitivity(self):
        self.expect(
            "HELLO MOXY",
            Intent.GREETING
        )

    def test_20_whitespace_normalization(self):
        self.expect(
            "  system   status  ",
            Intent.SYSTEM_STATUS
        )

    def test_21_punctuation_handling(self):
        self.expect(
            "Hello!",
            Intent.GREETING
        )

    def test_22_word_boundary(self):
        self.expect(
            "This is a ship",
            Intent.UNKNOWN
        )

    def test_23_substring_protection(self):
        self.expect(
            "concatenate",
            Intent.UNKNOWN
        )

    def test_24_command_target(self):
        result = self.expect(
            "How to use touch",
            Intent.COMMAND_HELP
        )

        self.assertEqual(result.target, "touch")

    def test_25_hyphenated_command(self):
        result = self.expect(
            "Explain download-history",
            Intent.COMMAND_HELP
        )

        self.assertEqual(
            result.target,
            "download-history"
        )

    def test_26_social_priority(self):
        self.expect(
            "Hello, how do I create a file?",
            Intent.FILESYSTEM
        )

    def test_27_thanks_with_request(self):
        self.expect(
            "Thanks, show system status",
            Intent.SYSTEM_STATUS
        )

    def test_28_request_object(self):
        result = self.recognizer.recognize(
            MoxyRequest("Hello")
        )

        self.assertEqual(
            result.intent,
            Intent.GREETING
        )

    def test_29_structured_result(self):
        result = self.recognizer.recognize(
            "Hello"
        )

        self.assertIsInstance(
            result,
            IntentMatch
        )

    def test_30_confidence_range(self):
        result = self.recognizer.recognize(
            "Show system status"
        )

        self.assertGreater(
            result.confidence, 0
        )

        self.assertLessEqual(
            result.confidence, 1
        )

    def test_31_unknown_confidence(self):
        result = self.recognizer.recognize(
            "xyz abc"
        )

        self.assertEqual(
            result.confidence, 0.0
        )

    def test_32_matched_keywords(self):
        result = self.recognizer.recognize(
            "Show system status"
        )

        self.assertIn(
            "system status",
            result.keywords
        )

    def test_33_invalid_input(self):
        with self.assertRaises(TypeError):
            self.recognizer.recognize(123)

    def test_34_empty_input(self):
        with self.assertRaises(ValueError):
            self.recognizer.recognize("")

    def test_35_dynamic_command_registry(self):
        recognizer = IntentRecognizer(
            commands=("custom-command",)
        )

        result = recognizer.recognize(
            "Explain custom-command"
        )

        self.assertEqual(
            result.intent,
            Intent.COMMAND_HELP
        )

        self.assertEqual(
            result.target,
            "custom-command"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

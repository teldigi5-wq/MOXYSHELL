import unittest

from dataclasses import FrozenInstanceError

from moxyshell.services.moxyai.models import (
    Intent,
    Personality,
    MoxyRequest,
    IntentMatch,
    MoxyContext,
    MoxyResponse,
    ConversationTurn,
)


class MoxyModelTests(unittest.TestCase):

    def test_01_intent_count(self):
        self.assertEqual(len(Intent), 18)

    def test_02_personality_count(self):
        self.assertEqual(len(Personality), 5)

    def test_03_intent_value(self):
        self.assertEqual(
            Intent.DOWNLOAD.value,
            "download"
        )

    def test_04_personality_value(self):
        self.assertEqual(
            Personality.SENTINEL.value,
            "sentinel"
        )

    def test_05_request_creation(self):
        request = MoxyRequest("Hello Moxy")

        self.assertEqual(
            request.text,
            "Hello Moxy"
        )

    def test_06_request_trimming(self):
        request = MoxyRequest("  Hello  ")

        self.assertEqual(request.text, "Hello")

    def test_07_request_normalization(self):
        request = MoxyRequest("HELLO   MOXY")

        self.assertEqual(
            request.normalized,
            "hello moxy"
        )

    def test_08_empty_request(self):
        with self.assertRaises(ValueError):
            MoxyRequest("")

    def test_09_whitespace_request(self):
        with self.assertRaises(ValueError):
            MoxyRequest("   ")

    def test_10_invalid_request_type(self):
        with self.assertRaises(TypeError):
            MoxyRequest(123)

    def test_11_request_length_limit(self):
        with self.assertRaises(ValueError):
            MoxyRequest("x" * 1001)

    def test_12_maximum_valid_request(self):
        request = MoxyRequest("x" * 1000)

        self.assertEqual(len(request.text), 1000)

    def test_13_control_character_rejection(self):
        with self.assertRaises(ValueError):
            MoxyRequest("hello\x00world")

    def test_14_request_timestamp(self):
        request = MoxyRequest("Hello")

        self.assertIsNotNone(
            request.timestamp.tzinfo
        )

    def test_15_request_immutability(self):
        request = MoxyRequest("Hello")

        with self.assertRaises(FrozenInstanceError):
            request.text = "Changed"

    def test_16_intent_match_creation(self):
        match = IntentMatch(
            intent=Intent.GREETING,
            confidence=0.95,
            keywords=("hello",)
        )

        self.assertEqual(
            match.intent,
            Intent.GREETING
        )

        self.assertEqual(match.confidence, 0.95)

    def test_17_negative_confidence(self):
        with self.assertRaises(ValueError):
            IntentMatch(Intent.HELP, -0.1)

    def test_18_excess_confidence(self):
        with self.assertRaises(ValueError):
            IntentMatch(Intent.HELP, 1.1)

    def test_19_nonfinite_confidence(self):
        with self.assertRaises(ValueError):
            IntentMatch(
                Intent.HELP,
                float("nan")
            )

    def test_20_invalid_intent_type(self):
        with self.assertRaises(TypeError):
            IntentMatch("help", 0.5)

    def test_21_invalid_keyword_type(self):
        with self.assertRaises(TypeError):
            IntentMatch(
                Intent.HELP,
                0.5,
                keywords=["help"]
            )

    def test_22_context_defaults(self):
        context = MoxyContext()

        self.assertEqual(
            context.username,
            "guest"
        )

        self.assertEqual(
            context.current_directory,
            "/"
        )

    def test_23_context_command_count(self):
        context = MoxyContext(
            available_commands=("ls", "cat", "help")
        )

        self.assertEqual(
            context.command_count,
            3
        )

    def test_24_context_download_count(self):
        context = MoxyContext(
            completed_downloads=3,
            cancelled_downloads=2
        )

        self.assertEqual(
            context.total_downloads,
            5
        )

    def test_25_response_creation(self):
        response = MoxyResponse(
            text="Hello, explorer!",
            intent=Intent.GREETING
        )

        self.assertEqual(
            response.personality,
            Personality.MOXY
        )

    def test_26_response_suggestions(self):
        response = MoxyResponse(
            text="Try these commands.",
            suggestions=("help", "tree /")
        )

        self.assertTrue(
            response.has_suggestions
        )

    def test_27_simulation_disclosure(self):
        response = MoxyResponse("Hello")

        self.assertTrue(response.simulated)

    def test_28_empty_response_rejection(self):
        with self.assertRaises(ValueError):
            MoxyResponse("")

    def test_29_invalid_personality(self):
        with self.assertRaises(TypeError):
            MoxyResponse(
                "Hello",
                personality="invalid"
            )

    def test_30_conversation_turn(self):
        request = MoxyRequest("Hello")

        response = MoxyResponse(
            "Hello, explorer!"
        )

        turn = ConversationTurn(
            request=request,
            response=response
        )

        self.assertEqual(
            turn.request.text,
            "Hello"
        )

        self.assertEqual(
            turn.response.text,
            "Hello, explorer!"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

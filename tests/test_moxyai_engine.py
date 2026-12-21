import unittest

from moxyshell.core.shell import MoxyShell

from moxyshell.services.moxyai.engine import MoxyAIEngine

from moxyshell.services.moxyai.models import (
    Intent,
    Personality,
    MoxyRequest,
    MoxyResponse
)


class MoxyAIEngineTests(unittest.TestCase):

    def setUp(self):
        self.shell = MoxyShell()
        self.ai = MoxyAIEngine(self.shell, seed=42)

    def test_01_initialization(self):
        self.assertEqual(
            self.ai.personality, Personality.MOXY
        )
        self.assertEqual(self.ai.memory.count, 0)

    def test_02_structured_response(self):
        self.assertIsInstance(
            self.ai.respond("Hello"), MoxyResponse
        )

    def test_03_greeting(self):
        response = self.ai.respond("Hello")
        self.assertEqual(response.intent, Intent.GREETING)
        self.assertTrue(response.text.strip())

    def test_04_farewell(self):
        response = self.ai.respond("Goodbye")
        self.assertEqual(response.intent, Intent.FAREWELL)
        self.assertTrue(self.shell.session.running)

    def test_05_identity(self):
        response = self.ai.respond("Who are you?")
        self.assertEqual(response.intent, Intent.IDENTITY)
        self.assertIn("simulation", response.text.lower())

    def test_06_command_documentation(self):
        response = self.ai.respond("How do I use mkdir?")
        self.assertEqual(response.intent, Intent.COMMAND_HELP)
        self.assertIn("mkdir", response.text.lower())

    def test_07_filesystem_knowledge(self):
        response = self.ai.respond("Explain filesystem")
        self.assertEqual(response.intent, Intent.FILESYSTEM)

    def test_08_download_knowledge(self):
        response = self.ai.respond("Tell me about downloads")
        self.assertEqual(response.intent, Intent.DOWNLOAD)

    def test_09_security_knowledge(self):
        response = self.ai.respond("Explain password security")
        self.assertEqual(response.intent, Intent.SECURITY)

    def test_10_mozilla_knowledge(self):
        response = self.ai.respond("Tell me about Mozilla")
        self.assertEqual(response.intent, Intent.MOZILLA)

    def test_11_unknown_fallback(self):
        response = self.ai.respond("zxqv randomphrase")
        self.assertEqual(response.intent, Intent.UNKNOWN)
        self.assertTrue(response.text.strip())

    def test_12_dynamic_directory(self):
        self.shell.execute("cd /projects")
        response = self.ai.respond("Where am I?")
        self.assertIn("/projects", response.text)
        self.assertEqual(response.intent, Intent.FILESYSTEM)

    def test_13_dynamic_file_listing(self):
        self.shell.execute("touch example.txt")
        response = self.ai.respond("What files are here?")
        self.assertIn("example.txt", response.text)

    def test_14_dynamic_command_count(self):
        response = self.ai.respond(
            "How many commands are available?"
        )
        count = len(self.shell.registry.list_commands())
        self.assertIn(str(count), response.text)

    def test_15_system_status(self):
        response = self.ai.respond("Show my system status")
        self.assertIn("MOXYSHELL SESSION STATUS", response.text)
        self.assertEqual(response.intent, Intent.SYSTEM_STATUS)

    def test_16_personality_switch(self):
        self.ai.set_personality("architect")
        response = self.ai.respond("Hello")
        self.assertEqual(
            response.personality, Personality.ARCHITECT
        )

    def test_17_all_personalities(self):
        for mode in Personality:
            with self.subTest(mode=mode):
                self.ai.set_personality(mode)
                response = self.ai.respond("Hello")
                self.assertEqual(response.personality, mode)

    def test_18_invalid_personality(self):
        before = self.ai.personality

        with self.assertRaises(ValueError):
            self.ai.set_personality("invalid-mode")

        self.assertEqual(self.ai.personality, before)

    def test_19_memory_recording(self):
        response = self.ai.respond("Hello")
        record = self.ai.memory.last()

        self.assertEqual(record.question, "Hello")
        self.assertEqual(record.answer, response.text)
        self.assertEqual(record.intent, "greeting")

    def test_20_previous_question_recall(self):
        self.ai.respond("Explain Mozilla")

        response = self.ai.respond(
            "What was my last question?"
        )

        self.assertIn("Explain Mozilla", response.text)
        self.assertEqual(response.intent, Intent.MEMORY)
        self.assertEqual(self.ai.memory.count, 2)

    def test_21_empty_memory_recall(self):
        response = self.ai.respond(
            "What was my last question?"
        )
        self.assertIn(
            "no previous conversations",
            response.text.lower()
        )

    def test_22_memory_capacity(self):
        ai = MoxyAIEngine(
            self.shell, memory_capacity=2, seed=42
        )

        for question in ("Hello", "Thanks", "Goodbye"):
            ai.respond(question)

        self.assertEqual(ai.memory.count, 2)
        self.assertEqual(ai.memory.total_recorded, 3)
        self.assertEqual(ai.get_history()[0].question, "Thanks")

    def test_23_memory_clear(self):
        self.ai.respond("Hello")
        self.assertEqual(self.ai.clear_memory(), 1)
        self.assertEqual(self.ai.get_history(), ())

    def test_24_full_reset(self):
        self.ai.set_personality("sentinel")
        self.ai.respond("Hello")
        self.ai.reset()

        self.assertEqual(self.ai.memory.count, 0)
        self.assertEqual(
            self.ai.personality, Personality.MOXY
        )

    def test_25_session_isolation(self):
        self.ai.respond("Hello")
        self.ai.set_personality("nova")

        other = MoxyAIEngine(MoxyShell())

        self.assertEqual(other.memory.count, 0)
        self.assertEqual(other.personality, Personality.MOXY)

    def test_26_registered_suggestions(self):
        response = self.ai.respond("Hello")
        self.assertTrue(response.has_suggestions)

        for command in response.suggestions:
            self.assertTrue(
                self.shell.registry.exists(command)
            )

    def test_27_request_validation(self):

        for question in ("", " ", "x" * 1001, "Hi\x00"):
            with self.subTest(question=repr(question)):
                with self.assertRaises(ValueError):
                    self.ai.respond(question)

        with self.assertRaises(TypeError):
            self.ai.respond(None)

        self.assertEqual(self.ai.memory.count, 0)

    def test_28_request_object(self):
        request = MoxyRequest("Hello")
        response = self.ai.respond(request)
        self.assertEqual(response.intent, Intent.GREETING)

    def test_29_no_autonomous_execution(self):

        before = self.shell.fs.tree("/")
        history = self.shell.session.get_history()

        self.ai.respond("mkdir unauthorized")
        self.ai.respond("rm -r /projects")
        self.ai.respond("download demo.zip 25")
        self.ai.respond("exit")

        self.assertEqual(before, self.shell.fs.tree("/"))
        self.assertEqual(history, self.shell.session.get_history())
        self.assertTrue(self.shell.session.running)

    def test_30_simulation_disclosure(self):

        response = self.ai.respond("Hello")
        info = self.ai.info()

        self.assertTrue(response.simulated)
        self.assertFalse(info["network_required"])
        self.assertFalse(info["external_dependencies"])
        self.assertFalse(info["autonomous_execution"])
        self.assertEqual(info["personalities"], 5)
        self.assertEqual(info["supported_intents"], 18)


if __name__ == "__main__":
    unittest.main(verbosity=2)

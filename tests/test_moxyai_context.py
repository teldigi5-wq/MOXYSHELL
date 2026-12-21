import unittest

from dataclasses import FrozenInstanceError
from io import StringIO

from moxyshell.core.shell import MoxyShell
from moxyshell.services.download import DownloadEngine
from moxyshell.services.moxyai.context import (
    ContextProvider,
    ContextSnapshot
)
from moxyshell.services.moxyai.memory import ConversationMemory
from moxyshell.ui.progress import ProgressRenderer


class FakeClock:

    def __init__(self):
        self.now = 0.0

    def sleep(self, seconds):
        self.now += seconds

    def clock(self):
        return self.now


class ContextProviderTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()
        self.memory = ConversationMemory()
        self.provider = ContextProvider(
            self.shell, self.memory
        )

        clock = FakeClock()

        self.shell.download_commands.engine = DownloadEngine(
            seed=42,
            sleeper=clock.sleep,
            clock=clock.clock
        )

        self.shell.download_commands.renderer = ProgressRenderer(
            stream=StringIO()
        )

    def test_01_snapshot_creation(self):
        self.assertIsInstance(
            self.provider.capture(), ContextSnapshot
        )

    def test_02_username(self):
        self.assertEqual(
            self.provider.capture().username, "guest"
        )

    def test_03_hostname(self):
        self.assertEqual(
            self.provider.capture().hostname, "moxy"
        )

    def test_04_initial_directory(self):
        self.assertEqual(
            self.provider.capture().current_directory, "/"
        )

    def test_05_dynamic_directory(self):
        self.shell.execute("cd /projects")
        self.assertEqual(
            self.provider.capture().current_directory,
            "/projects"
        )

    def test_06_command_registry(self):
        self.assertEqual(
            self.provider.capture().command_names,
            tuple(self.shell.registry.list_commands())
        )

    def test_07_command_count(self):
        self.assertEqual(
            self.provider.capture().command_count,
            len(self.shell.registry.list_commands())
        )

    def test_08_directory_listing(self):
        self.assertIn(
            "downloads/",
            self.provider.capture().directory_entries
        )

    def test_09_dynamic_file_creation(self):
        self.shell.execute("touch notes.txt")
        self.assertIn(
            "notes.txt",
            self.provider.capture().directory_entries
        )

    def test_10_dynamic_file_removal(self):
        self.shell.execute("touch notes.txt")
        self.shell.execute("rm notes.txt")
        self.assertNotIn(
            "notes.txt",
            self.provider.capture().directory_entries
        )

    def test_11_empty_directory(self):
        self.shell.execute("cd /projects")
        self.assertEqual(
            self.provider.capture().directory_count, 0
        )

    def test_12_history_count(self):
        self.shell.execute("pwd")
        self.shell.execute("whoami")
        self.assertEqual(
            self.provider.capture().history_count, 2
        )

    def test_13_theme_context(self):
        self.shell.session.set_theme("matrix")
        self.assertEqual(
            self.provider.capture().theme, "matrix"
        )

    def test_14_version_context(self):
        self.assertEqual(
            self.provider.capture().version,
            self.shell.session.environment["VERSION"]
        )

    def test_15_uptime_context(self):
        self.assertGreaterEqual(
            self.provider.capture().uptime_seconds, 0
        )

    def test_16_completed_download(self):
        self.shell.execute("download demo.zip 25")
        self.assertEqual(
            self.provider.capture().completed_downloads, 1
        )

    def test_17_download_file_listing(self):
        self.shell.execute("download demo.zip 25")
        self.assertIn(
            "demo.zip",
            self.provider.capture().downloaded_files
        )

    def test_18_deleted_download_file(self):
        self.shell.execute("download demo.zip 25")
        self.shell.execute("rm /downloads/demo.zip")
        snapshot = self.provider.capture()

        self.assertEqual(snapshot.completed_downloads, 1)
        self.assertNotIn(
            "demo.zip", snapshot.downloaded_files
        )

    def test_19_cancelled_download(self):

        engine = self.shell.download_commands.engine

        def interrupt(seconds):
            raise KeyboardInterrupt

        engine._sleep = interrupt

        self.shell.execute("download cancelled.zip 25")

        snapshot = self.provider.capture()

        self.assertEqual(snapshot.cancelled_downloads, 1)
        self.assertEqual(snapshot.completed_downloads, 0)
        self.assertNotIn(
            "cancelled.zip", snapshot.downloaded_files
        )

    def test_20_memory_count(self):
        self.memory.remember("Question", "Answer")
        self.assertEqual(
            self.provider.capture().memory_count, 1
        )

    def test_21_last_question(self):
        self.memory.remember("First question", "Answer")
        self.memory.remember("Second question", "Answer")

        self.assertEqual(
            self.provider.capture().last_question,
            "Second question"
        )

    def test_22_optional_memory(self):
        provider = ContextProvider(self.shell)

        self.assertEqual(provider.capture().memory_count, 0)
        self.assertIsNone(provider.capture().last_question)

    def test_23_snapshot_immutability(self):
        snapshot = self.provider.capture()

        with self.assertRaises(FrozenInstanceError):
            snapshot.username = "changed"

    def test_24_snapshot_stability(self):
        before = self.provider.capture()

        self.shell.execute("cd /projects")

        after = self.provider.capture()

        self.assertEqual(before.current_directory, "/")
        self.assertEqual(after.current_directory, "/projects")

    def test_25_contextual_directory_answer(self):
        self.shell.execute("cd /projects")
        self.assertIn(
            "/projects",
            self.provider.answer("Where am I?")
        )

    def test_26_contextual_command_answer(self):
        count = len(self.shell.registry.list_commands())

        self.assertIn(
            str(count),
            self.provider.answer(
                "How many commands are available?"
            )
        )

    def test_27_contextual_memory_answer(self):
        self.memory.remember("Explain Mozilla", "Answer")

        self.assertIn(
            "Explain Mozilla",
            self.provider.answer(
                "What was my last question?"
            )
        )

    def test_28_unknown_and_invalid_questions(self):
        self.assertIsNone(
            self.provider.answer("unrecognized question")
        )

        with self.assertRaises(TypeError):
            self.provider.answer(None)

        with self.assertRaises(ValueError):
            self.provider.answer(" ")

    def test_29_read_only_context(self):

        before = self.shell.session.get_history()
        tree = self.shell.fs.tree("/")

        self.provider.answer("Show my system status")
        self.provider.answer("What files are here?")
        self.provider.capture()

        self.assertEqual(
            before, self.shell.session.get_history()
        )

        self.assertEqual(tree, self.shell.fs.tree("/"))

    def test_30_session_isolation_and_status(self):

        self.shell.execute("touch private.txt")

        other = ContextProvider(MoxyShell())

        self.assertNotIn(
            "private.txt",
            other.capture().directory_entries
        )

        status = self.provider.answer("System status")

        self.assertIn("MOXYSHELL SESSION STATUS", status)
        self.assertIn("Offline simulation", status)

        self.shell.execute("exit")

        self.assertFalse(self.provider.capture().running)


if __name__ == "__main__":
    unittest.main(verbosity=2)

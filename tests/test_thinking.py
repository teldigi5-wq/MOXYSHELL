import unittest
from io import StringIO
from os import terminal_size

from moxyshell.ui.thinking import ThinkingRenderer


class TerminalStream(StringIO):

    def isatty(self):
        return True


class ThinkingRendererTests(unittest.TestCase):

    def setUp(self):
        self.output = TerminalStream()
        self.delays = []

    def renderer(self, columns=80):
        return ThinkingRenderer(
            stream=self.output,
            sleeper=self.delays.append,
            terminal_size=lambda **kwargs:
                terminal_size((columns, 24))
        )

    def test_01_non_interactive_output(self):
        output = StringIO()

        renderer = ThinkingRenderer(
            stream=output,
            sleeper=self.delays.append
        )

        renderer.animate()

        self.assertEqual(
            output.getvalue(),
            "[MoxyAI] Thinking...\n"
        )

        self.assertEqual(self.delays, [])

    def test_02_interactive_animation(self):
        self.renderer().animate(steps=4)

        output = self.output.getvalue()

        for frame in ("|", "/", "-", "\\"):
            self.assertIn(
                f"[MoxyAI] {frame} Thinking",
                output
            )

    def test_03_animation_timing(self):
        self.renderer().animate(
            steps=5,
            delay=0.05
        )

        self.assertEqual(
            self.delays,
            [0.05] * 5
        )

    def test_04_narrow_terminal(self):
        self.renderer(columns=15).animate(
            steps=8
        )

        for line in self.output.getvalue().split("\r"):
            self.assertLessEqual(
                len(line),
                14
            )

    def test_05_extremely_narrow_terminal(self):
        self.renderer(columns=1).animate(
            steps=4
        )

        for line in self.output.getvalue().split("\r"):
            self.assertEqual(line, "")

    def test_06_animation_cleanup(self):
        self.renderer().animate(steps=1)

        message = "[MoxyAI] | Thinking."

        self.assertTrue(
            self.output.getvalue().endswith(
                "\r" + " " * len(message) + "\r"
            )
        )

    def test_07_interruption_cleanup(self):

        def interrupt(seconds):
            raise KeyboardInterrupt

        renderer = ThinkingRenderer(
            stream=self.output,
            sleeper=interrupt
        )

        with self.assertRaises(KeyboardInterrupt):
            renderer.animate()

        message = "[MoxyAI] | Thinking."

        self.assertTrue(
            self.output.getvalue().endswith(
                "\r" + " " * len(message) + "\r"
            )
        )

    def test_08_zero_steps(self):
        self.renderer().animate(steps=0)

        self.assertEqual(self.delays, [])

        self.assertEqual(
            self.output.getvalue(),
            "\r\r"
        )


if __name__ == "__main__":
    unittest.main()

import shutil
import sys
import time


class ThinkingRenderer:

    FRAMES = ("|", "/", "-", "\\")

    def __init__(
        self,
        stream=None,
        sleeper=time.sleep,
        terminal_size=shutil.get_terminal_size
    ):
        self.stream = (
            stream if stream is not None else sys.stdout
        )
        self.sleeper = sleeper
        self.terminal_size = terminal_size

    def animate(self, steps=8, delay=0.08):

        if not self.stream.isatty():
            self.stream.write("[MoxyAI] Thinking...\n")
            self.stream.flush()
            return

        columns = self.terminal_size(
            fallback=(80, 24)
        ).columns

        width = max(0, columns - 1)
        last_length = 0

        try:
            for index in range(steps):

                frame = self.FRAMES[
                    index % len(self.FRAMES)
                ]

                message = (
                    f"[MoxyAI] {frame} Thinking"
                    + "." * (index % 3 + 1)
                )

                message = message[:width]

                padding = " " * max(
                    0, last_length - len(message)
                )

                self.stream.write(
                    "\r" + message + padding
                )

                self.stream.flush()

                last_length = len(message)

                self.sleeper(delay)

        finally:
            self.stream.write(
                "\r" + " " * last_length + "\r"
            )
            self.stream.flush()
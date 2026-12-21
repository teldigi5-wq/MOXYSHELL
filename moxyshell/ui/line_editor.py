import os
import re
import sys
import shutil
import unicodedata

from contextlib import ExitStack

from moxyshell.core.completion import CompletionEngine
from moxyshell.core.history import HistoryNavigator
from moxyshell.core.line_buffer import LineBuffer
from moxyshell.ui.posix_keys import PosixKeyReader


ANSI_PATTERN = re.compile(
    r"\x1b\[[0-9;]*m"
)


class InteractiveLineEditor:

    WINDOWS_KEYS = {
        "H": "UP",
        "P": "DOWN",
        "K": "LEFT",
        "M": "RIGHT",
        "G": "HOME",
        "O": "END",
        "S": "DELETE"
    }

    def __init__(
        self,
        shell,
        stream=None,
        key_reader=None,
        terminal_width=None
    ):

        self.shell = shell
        self.completion = CompletionEngine(shell)

        self.stream = stream
        self.key_reader = key_reader

        self.terminal_width = (
            terminal_width
            if terminal_width is not None
            else lambda: shutil.get_terminal_size(
                fallback=(80, 24)
            ).columns
        )

    @property
    def output(self):

        return (
            self.stream
            if self.stream is not None
            else sys.stdout
        )

    def supported(self):

        if self.key_reader is not None:
            return True

        try:

            if not sys.stdin.isatty():
                return False

            if not self.output.isatty():
                return False

        except (AttributeError, OSError, ValueError):

            return False

        if os.name == "nt":

            return bool(
                os.environ.get("WT_SESSION")
                or os.environ.get("TERM_PROGRAM") == "vscode"
                or os.environ.get("ANSICON")
            )

        if os.name == "posix":

            terminal = os.environ.get("TERM", "")

            if terminal.lower() in ("", "dumb"):

                return False

            try:

                import termios

                termios.tcgetattr(
                    sys.stdin.fileno()
                )

            except Exception:

                # Capability detection only.
                return False

            return True

        return False

    @staticmethod
    def character_width(character):

        if unicodedata.combining(character):
            return 0

        if unicodedata.east_asian_width(
            character
        ) in ("W", "F"):
            return 2

        return 1

    @classmethod
    def display_width(cls, text):

        plain = ANSI_PATTERN.sub("", text)

        return sum(
            cls.character_width(character)
            for character in plain
        )

    def read_key(self):

        if self.key_reader is not None:
            return self.key_reader()

        import msvcrt

        character = msvcrt.getwch()

        if character in ("\x00", "\xe0"):

            return self.WINDOWS_KEYS.get(
                msvcrt.getwch(),
                "IGNORE"
            )

        return character

    def redraw(self, prompt, buffer):

        width = max(
            2,
            self.terminal_width()
        )

        if self.display_width(prompt) >= width - 3:
            prompt = "$ "

        prompt_width = self.display_width(prompt)

        available = max(
            1,
            width - prompt_width - 1
        )

        start = 0

        while (
            start < buffer.cursor
            and self.display_width(
                buffer.text[start:buffer.cursor]
            ) >= available
        ):
            start += 1

        visible = ""

        for character in buffer.text[start:]:

            candidate = visible + character

            if self.display_width(candidate) > available:
                break

            visible = candidate

        cursor_column = (
            prompt_width
            + self.display_width(
                buffer.text[start:buffer.cursor]
            )
        )

        self.output.write(
            "\r\033[2K" + prompt + visible
        )

        self.output.write("\r")

        if cursor_column:
            self.output.write(
                f"\033[{cursor_column}C"
            )

        self.output.flush()

    def read(self, prompt):

        if not self.supported():
            return input(prompt)

        if (
            self.key_reader is None
            and os.name == "posix"
        ):

            with ExitStack() as stack:

                try:

                    reader = PosixKeyReader(
                        sys.stdin.fileno()
                    )

                    stack.enter_context(
                        reader.session()
                    )

                except Exception:

                    # Fall back only when setup fails.
                    return input(prompt)

                return self._read_interactive(
                    prompt,
                    reader.read_key
                )

        return self._read_interactive(
            prompt,
            self.read_key
        )

    def _read_interactive(self, prompt, read_key):

        buffer = LineBuffer()

        history = HistoryNavigator(
            self.shell.session.get_history()
        )

        self.redraw(prompt, buffer)

        while True:

            key = read_key()

            if key in ("\r", "\n"):

                buffer.end()

                self.redraw(prompt, buffer)

                self.output.write("\n")
                self.output.flush()

                return buffer.text

            if key == "\x03":
                raise KeyboardInterrupt

            if key in ("\x1a", "\x04") and not buffer.text:
                raise EOFError

            if key == "\x08":

                buffer.backspace()

            elif key in ("DELETE", "\x04"):

                buffer.delete()

            elif key == "LEFT":

                buffer.left()

            elif key == "RIGHT":

                buffer.right()

            elif key == "HOME":

                buffer.home()

            elif key == "END":

                buffer.end()

            elif key == "UP":

                buffer.replace(
                    history.previous(buffer.text)
                )

            elif key == "DOWN":

                buffer.replace(
                    history.next(buffer.text)
                )

            elif key == "\x15":

                buffer.clear()

            elif key == "\t":

                if buffer.cursor == len(buffer.text):

                    completion = (
                        self.completion.complete(
                            buffer.text
                        )
                    )

                    buffer.replace(completion.text)

                    if len(completion.candidates) > 1:

                        self.output.write(
                            "\n"
                            + "\n".join(
                                completion.candidates
                            )
                            + "\n"
                        )

            elif len(key) == 1 and key.isprintable():

                buffer.insert(key)

            self.redraw(prompt, buffer)

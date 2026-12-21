import os
import select

from contextlib import contextmanager


class PosixKeyReader:

    ESCAPE_TIMEOUT = 0.08
    MAX_SEQUENCE_LENGTH = 32

    ESCAPE_KEYS = {
        b"[A": "UP",
        b"[B": "DOWN",
        b"[C": "RIGHT",
        b"[D": "LEFT",

        b"[H": "HOME",
        b"[F": "END",

        b"[1~": "HOME",
        b"[4~": "END",
        b"[7~": "HOME",
        b"[8~": "END",

        b"[3~": "DELETE",

        b"OA": "UP",
        b"OB": "DOWN",
        b"OC": "RIGHT",
        b"OD": "LEFT",

        b"OH": "HOME",
        b"OF": "END"
    }

    def __init__(
        self,
        fd,
        read_byte=None,
        wait_ready=None
    ):

        self.fd = fd

        self.read_byte = (
            read_byte
            if read_byte is not None
            else lambda: os.read(self.fd, 1)
        )

        self.wait_ready = (
            wait_ready
            if wait_ready is not None
            else self.ready
        )

    def ready(self, timeout):

        readable, _, _ = select.select(
            [self.fd],
            [],
            [],
            timeout
        )

        return bool(readable)

    @contextmanager
    def session(self):

        # Imported lazily to preserve Windows compatibility.

        import termios
        import tty

        original = termios.tcgetattr(
            self.fd
        )

        try:

            tty.setcbreak(
                self.fd,
                termios.TCSANOW
            )

            active = termios.tcgetattr(
                self.fd
            )

            # Handle Ctrl+C as a keyboard event.
            # Disable terminal flow-control shortcuts.

            active[3] &= ~termios.ISIG
            active[0] &= ~termios.IXON

            termios.tcsetattr(
                self.fd,
                termios.TCSANOW,
                active
            )

            yield self

        finally:

            # Restore terminal settings even after interruption.

            termios.tcsetattr(
                self.fd,
                termios.TCSANOW,
                original
            )

    def read_escape(self):

        sequence = bytearray()

        if not self.wait_ready(
            self.ESCAPE_TIMEOUT
        ):

            return "IGNORE"

        first = self.read_byte()

        if not first:

            return "IGNORE"

        if first not in (b"[", b"O"):

            return "IGNORE"

        sequence.extend(first)

        for _ in range(
            self.MAX_SEQUENCE_LENGTH - 1
        ):

            if not self.wait_ready(
                self.ESCAPE_TIMEOUT
            ):

                return "IGNORE"

            part = self.read_byte()

            if not part:

                return "IGNORE"

            sequence.extend(part)

            value = part[0]

            # CSI and SS3 final bytes.

            if 0x40 <= value <= 0x7E:

                return self.ESCAPE_KEYS.get(
                    bytes(sequence),
                    "IGNORE"
                )

        return "IGNORE"

    def read_unicode(self, first):

        value = first[0]

        if value < 0x80:

            return first.decode("ascii")

        if 0xC2 <= value <= 0xDF:

            length = 2

        elif 0xE0 <= value <= 0xEF:

            length = 3

        elif 0xF0 <= value <= 0xF4:

            length = 4

        else:

            return "\ufffd"

        data = bytearray(first)

        for _ in range(length - 1):

            part = self.read_byte()

            if not part:

                return "\ufffd"

            data.extend(part)

        return bytes(data).decode(
            "utf-8",
            errors="replace"
        )

    def read_key(self):

        first = self.read_byte()

        if not first:

            raise EOFError

        if first == b"\x1b":

            return self.read_escape()

        if first == b"\x7f":

            return "\x08"

        if first == b"\x1a":

            # Do not suspend the shell with terminal mode active.

            return "IGNORE"

        return self.read_unicode(first)

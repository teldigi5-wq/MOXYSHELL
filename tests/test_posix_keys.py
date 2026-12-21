import os
import sys
import unittest

from collections import deque

from moxyshell.ui.posix_keys import PosixKeyReader


class PosixKeyReaderTests(unittest.TestCase):

    def assert_terminal_restored(self, before, after):

        if sys.platform == "darwin":

            import termios

            # macOS PTYs may toggle the transient PENDIN (retype
            # pending input) bit after tcsetattr. All persistent
            # terminal attributes must still be restored exactly.
            mask = getattr(termios, "PENDIN", 0x20000000)

            self.assertEqual(before[:3], after[:3])
            self.assertEqual(
                before[3] & ~mask,
                after[3] & ~mask
            )
            self.assertEqual(before[4:], after[4:])

        else:

            self.assertEqual(before, after)

    def reader(self, data):

        events = deque(
            bytes([byte])
            for byte in data
        )

        return PosixKeyReader(
            fd=-1,
            read_byte=lambda: (
                events.popleft()
                if events else b""
            ),
            wait_ready=lambda timeout: bool(events)
        )

    def test_01_ascii_input(self):

        self.assertEqual(
            self.reader(b"a").read_key(),
            "a"
        )

    def test_02_unicode_input(self):

        for character in (
            "\u00e9",
            "\u0d85",
            "\u4e2d",
            "\U0001f98a"
        ):

            with self.subTest(
                character=character
            ):

                self.assertEqual(
                    self.reader(
                        character.encode("utf-8")
                    ).read_key(),
                    character
                )

    def test_03_enter_keys(self):

        self.assertEqual(
            self.reader(b"\r").read_key(),
            "\r"
        )

        self.assertEqual(
            self.reader(b"\n").read_key(),
            "\n"
        )

    def test_04_arrow_keys(self):

        keys = {
            b"\x1b[A": "UP",
            b"\x1b[B": "DOWN",
            b"\x1b[C": "RIGHT",
            b"\x1b[D": "LEFT"
        }

        for sequence, expected in keys.items():

            with self.subTest(sequence=sequence):

                self.assertEqual(
                    self.reader(sequence).read_key(),
                    expected
                )

    def test_05_home_and_end(self):

        keys = {
            b"\x1b[H": "HOME",
            b"\x1b[F": "END",
            b"\x1b[1~": "HOME",
            b"\x1b[4~": "END",
            b"\x1b[7~": "HOME",
            b"\x1b[8~": "END"
        }

        for sequence, expected in keys.items():

            with self.subTest(sequence=sequence):

                self.assertEqual(
                    self.reader(sequence).read_key(),
                    expected
                )

    def test_06_delete_key(self):

        self.assertEqual(
            self.reader(
                b"\x1b[3~"
            ).read_key(),
            "DELETE"
        )

    def test_07_application_cursor_keys(self):

        keys = {
            b"\x1bOA": "UP",
            b"\x1bOB": "DOWN",
            b"\x1bOC": "RIGHT",
            b"\x1bOD": "LEFT",
            b"\x1bOH": "HOME",
            b"\x1bOF": "END"
        }

        for sequence, expected in keys.items():

            with self.subTest(sequence=sequence):

                self.assertEqual(
                    self.reader(sequence).read_key(),
                    expected
                )

    def test_08_escape_timeout(self):

        self.assertEqual(
            self.reader(b"\x1b").read_key(),
            "IGNORE"
        )

    def test_09_unknown_escape_sequence(self):

        self.assertEqual(
            self.reader(
                b"\x1b[99~"
            ).read_key(),
            "IGNORE"
        )

    def test_10_unknown_alt_key(self):

        self.assertEqual(
            self.reader(
                b"\x1bx"
            ).read_key(),
            "IGNORE"
        )

    def test_11_backspace_normalization(self):

        self.assertEqual(
            self.reader(b"\x7f").read_key(),
            "\x08"
        )

        self.assertEqual(
            self.reader(b"\x08").read_key(),
            "\x08"
        )

    def test_12_control_keys(self):

        for key in (
            "\x03",
            "\x04",
            "\x15",
            "\t"
        ):

            self.assertEqual(
                self.reader(
                    key.encode("ascii")
                ).read_key(),
                key
            )

    def test_13_suspend_key(self):

        self.assertEqual(
            self.reader(b"\x1a").read_key(),
            "IGNORE"
        )

    def test_14_end_of_input(self):

        with self.assertRaises(EOFError):

            self.reader(b"").read_key()

    def test_15_incomplete_escape(self):

        self.assertEqual(
            self.reader(
                b"\x1b["
            ).read_key(),
            "IGNORE"
        )

    def test_16_multiple_events(self):

        reader = self.reader(
            b"a\x1b[Db\n"
        )

        self.assertEqual(reader.read_key(), "a")
        self.assertEqual(reader.read_key(), "LEFT")
        self.assertEqual(reader.read_key(), "b")
        self.assertEqual(reader.read_key(), "\n")

    def test_17_invalid_utf8(self):

        self.assertEqual(
            self.reader(b"\xff").read_key(),
            "\ufffd"
        )

    @unittest.skipUnless(
        os.name == "posix",
        "Requires a POSIX pseudo-terminal"
    )
    def test_18_terminal_mode_activation(self):

        import pty
        import termios

        master, slave = pty.openpty()

        try:

            reader = PosixKeyReader(slave)

            with reader.session():

                active = termios.tcgetattr(slave)

                self.assertFalse(
                    active[3] & termios.ECHO
                )

                self.assertFalse(
                    active[3] & termios.ICANON
                )

                self.assertFalse(
                    active[3] & termios.ISIG
                )

        finally:

            os.close(master)
            os.close(slave)

    @unittest.skipUnless(
        os.name == "posix",
        "Requires a POSIX pseudo-terminal"
    )
    def test_19_terminal_restoration(self):

        import pty
        import termios

        master, slave = pty.openpty()

        try:

            before = termios.tcgetattr(slave)

            reader = PosixKeyReader(slave)

            with reader.session():
                pass

            after = termios.tcgetattr(slave)

            self.assert_terminal_restored(before, after)

        finally:

            os.close(master)
            os.close(slave)

    @unittest.skipUnless(
        os.name == "posix",
        "Requires a POSIX pseudo-terminal"
    )
    def test_20_interruption_restoration(self):

        import pty
        import termios

        master, slave = pty.openpty()

        try:

            before = termios.tcgetattr(slave)

            reader = PosixKeyReader(slave)

            with self.assertRaises(KeyboardInterrupt):

                with reader.session():

                    raise KeyboardInterrupt

            after = termios.tcgetattr(slave)

            self.assert_terminal_restored(before, after)

        finally:

            os.close(master)
            os.close(slave)


if __name__ == "__main__":

    unittest.main(verbosity=2)

import os
import sys
import unittest

from io import StringIO
from unittest.mock import Mock, MagicMock, patch

from moxyshell.core.shell import MoxyShell

from moxyshell.ui.line_editor import InteractiveLineEditor
from moxyshell.ui.posix_keys import PosixKeyReader


class CrossPlatformEditorTests(unittest.TestCase):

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

    def setUp(self):

        self.shell = MoxyShell()
        self.output = StringIO()

    def editor(self, events=None):

        reader = None

        if events is not None:

            keys = iter(events)

            reader = lambda: next(keys)

        return InteractiveLineEditor(
            self.shell,
            stream=self.output,
            key_reader=reader,
            terminal_width=lambda: 80
        )

    def test_01_injected_backend(self):

        editor = self.editor(
            ["p", "w", "d", "\r"]
        )

        self.assertTrue(editor.supported())

        self.assertEqual(
            editor.read("$ "),
            "pwd"
        )

    def test_02_posix_backend_selection(self):

        editor = self.editor()

        backend = MagicMock()

        backend.read_key.side_effect = [
            "l", "s", "\n"
        ]

        with patch.object(
            editor,
            "supported",
            return_value=True
        ):

            with patch(
                'moxyshell.ui.line_editor.os.name',
                "posix"
            ):

                with patch(
                    'moxyshell.ui.line_editor.sys.stdin'
                ) as stdin:

                    stdin.fileno.return_value = 7

                    with patch(
                        'moxyshell.ui.line_editor.PosixKeyReader',
                        return_value=backend
                    ) as factory:

                        self.assertEqual(
                            editor.read("$ "),
                            "ls"
                        )

        factory.assert_called_once_with(7)

        backend.session.return_value.__enter__ \
            .assert_called_once()

        backend.session.return_value.__exit__ \
            .assert_called_once()

    def test_03_windows_backend_preserved(self):

        editor = self.editor()

        with patch.object(
            editor,
            "supported",
            return_value=True
        ):

            with patch(
                'moxyshell.ui.line_editor.os.name',
                "nt"
            ):

                with patch.object(
                    editor,
                    "read_key",
                    side_effect=["l", "s", "\r"]
                ):

                    self.assertEqual(
                        editor.read("$ "),
                        "ls"
                    )

    def test_04_redirected_input_fallback(self):

        editor = self.editor()

        with patch.object(
            editor,
            "supported",
            return_value=False
        ):

            with patch(
                "builtins.input",
                return_value="echo fallback"
            ):

                self.assertEqual(
                    editor.read("$ "),
                    "echo fallback"
                )

    def test_05_posix_setup_failure_fallback(self):

        editor = self.editor()

        backend = MagicMock()

        backend.session.return_value.__enter__ \
            .side_effect = OSError("Terminal unavailable")

        with patch.object(
            editor,
            "supported",
            return_value=True
        ):

            with patch(
                'moxyshell.ui.line_editor.os.name',
                "posix"
            ):

                with patch(
                    'moxyshell.ui.line_editor.sys.stdin'
                ):

                    with patch(
                        'moxyshell.ui.line_editor.PosixKeyReader',
                        return_value=backend
                    ):

                        with patch(
                            "builtins.input",
                            return_value="pwd"
                        ):

                            self.assertEqual(
                                editor.read("$ "),
                                "pwd"
                            )

    def test_06_posix_ctrl_d_empty(self):

        editor = self.editor(["\x04"])

        with self.assertRaises(EOFError):

            editor.read("$ ")

    def test_07_posix_ctrl_d_delete(self):

        editor = self.editor([
            "a", "b", "c",
            "HOME", "\x04", "\n"
        ])

        self.assertEqual(
            editor.read("$ "),
            "bc"
        )

    def test_08_windows_eof_preserved(self):

        editor = self.editor(["\x1a"])

        with self.assertRaises(EOFError):

            editor.read("$ ")

    def test_09_posix_ctrl_c(self):

        editor = self.editor(["\x03"])

        with self.assertRaises(KeyboardInterrupt):

            editor.read("$ ")

    def test_10_posix_tab_completion(self):

        editor = self.editor([
            "m", "k", "d", "\t", "\n"
        ])

        self.assertEqual(
            editor.read("$ "),
            "mkdir "
        )

    def test_11_posix_history(self):

        self.shell.execute("echo Hello")
        self.shell.execute("pwd")

        editor = self.editor([
            "UP", "UP", "\n"
        ])

        self.assertEqual(
            editor.read("$ "),
            "echo Hello"
        )

    def test_12_ignore_unknown_events(self):

        editor = self.editor([
            "a", "IGNORE", "b", "\n"
        ])

        self.assertEqual(
            editor.read("$ "),
            "ab"
        )

    @unittest.skipUnless(
        os.name == "posix",
        "Requires a POSIX pseudo-terminal"
    )
    def test_13_real_terminal_completion(self):

        import pty
        import termios

        master, slave = pty.openpty()

        try:

            before = termios.tcgetattr(slave)

            reader = PosixKeyReader(slave)

            editor = self.editor()

            with reader.session():

                os.write(master, b"mkd\t\r")

                result = editor._read_interactive(
                    "$ ",
                    reader.read_key
                )

            self.assertEqual(result, "mkdir ")

            self.assert_terminal_restored(
                before,
                termios.tcgetattr(slave)
            )

        finally:

            os.close(master)
            os.close(slave)

    @unittest.skipUnless(
        os.name == "posix",
        "Requires a POSIX pseudo-terminal"
    )
    def test_14_real_terminal_eof(self):

        import pty
        import termios

        master, slave = pty.openpty()

        try:

            before = termios.tcgetattr(slave)

            reader = PosixKeyReader(slave)

            editor = self.editor()

            with self.assertRaises(EOFError):

                with reader.session():

                    os.write(master, b"\x04")

                    editor._read_interactive(
                        "$ ",
                        reader.read_key
                    )

            self.assert_terminal_restored(
                before,
                termios.tcgetattr(slave)
            )

        finally:

            os.close(master)
            os.close(slave)


if __name__ == "__main__":

    unittest.main(verbosity=2)

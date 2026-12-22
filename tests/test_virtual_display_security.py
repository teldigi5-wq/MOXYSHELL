import re
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch, PropertyMock

from moxyshell.core.completion import CompletionResult
from moxyshell.core.line_buffer import LineBuffer
from moxyshell.core.shell import MoxyShell
from moxyshell.services.download import DownloadResult
from moxyshell.ui.banner import render_prompt
from moxyshell.ui.line_editor import InteractiveLineEditor
from moxyshell.ui.output import OutputRenderer
from moxyshell.ui.progress import ProgressRenderer
from moxyshell.ui.safe_text import safe_terminal_text
from moxyshell.ui.terminal import TerminalRenderer


class VirtualDisplaySecurityTests(unittest.TestCase):
    def setUp(self):
        self.shell = MoxyShell()
        self.stream = StringIO()
        self.terminal = TerminalRenderer(self.stream)
        self.renderer = OutputRenderer(self.terminal)

    def test_control_families(self):
        raw = "\x1b]52;test\x07\r\b\x9b\x7f\u202e\u2066\ud800"
        self.assertEqual(safe_terminal_text(raw),
                         r"\x1b]52;test\x07\x0d\x08\x9b\x7f\u202e\u2066\ud800")

    def test_unicode_and_layout(self):
        raw = "සිංහල 日本語 café 👩\u200d💻\n\ttext"
        self.assertEqual(safe_terminal_text(raw), raw)
        self.assertEqual(safe_terminal_text("\n\t\u2028", single_line=True),
                         r"\x0a\x09\u2028")

    def test_plain_and_colored_output(self):
        raw = "Error: \x1b[2J\x9d"
        for supported in (False, True):
            with patch.object(TerminalRenderer, "color_supported",
                              new_callable=PropertyMock, return_value=supported):
                for command in ("cat x", "echo x", "ls", "history", "my-alias"):
                    rendered = self.renderer.render(command, raw, "ember")
                    plain = re.sub(r"\x1b\[[0-9;]*m", "", rendered)
                    self.assertEqual(plain, r"Error: \x1b[2J\x9d")

    def test_storage_and_pipeline_unchanged(self):
        raw = "hello\x1b[31m\x07\u202e"
        self.shell.fs.write_file("/notes.txt", raw)
        result = self.shell.execute("cat /notes.txt")
        self.assertEqual(result, raw)
        self.assertEqual(self.renderer.render("cat /notes.txt", result, "ember"),
                         r"hello\x1b[31m\x07\u202e")
        self.shell.execute("cat /notes.txt > /copy.txt")
        self.assertEqual(self.shell.fs.read_file("/copy.txt"), raw)
        self.assertEqual(self.shell.fs.read_file("/notes.txt"), raw)

    def test_theme_styling_is_added_at_display(self):
        with patch.object(TerminalRenderer, "color_supported",
                          new_callable=PropertyMock, return_value=True):
            result = self.shell.execute("theme")
            self.assertNotIn("\x1b", result)
            rendered = self.renderer.render("theme", result, "ember")
            self.assertIn("\x1b[", rendered)
            self.assertEqual(re.sub(r"\x1b\[[0-9;]*m", "", rendered), result)
            selection = self.shell.execute("theme forest")
            self.assertEqual(selection, "Theme selected: Forest")
            self.assertIn("\x1b[", self.renderer.render("theme forest", selection, "forest"))

    def test_prompt_fields_single_line(self):
        self.shell.session.username = "x\x1b[2J"
        self.shell.session.current_directory = "/foo\nbar\u202e"
        prompt = render_prompt(self.terminal, self.shell.session)
        self.assertEqual(prompt, r"x\x1b[2J@moxy:/foo\x0abar\u202e $ ")

    def test_history_redraw_keeps_buffer_and_cursor(self):
        raw = "echo \x1b[2J"
        self.shell.session.add_history(raw)
        keys = iter(("UP", "\r"))
        editor = InteractiveLineEditor(self.shell, self.stream,
                                       key_reader=lambda: next(keys),
                                       terminal_width=lambda: 80)
        self.assertEqual(editor.read("$ "), raw)
        output = self.stream.getvalue()
        self.assertIn(r"echo \x1b[2J", output)
        self.assertNotIn("\x1b[2J", output)
        self.assertIn("\x1b[14C", output)

    def test_narrow_viewport_uses_escaped_width(self):
        editor = InteractiveLineEditor(self.shell, self.stream,
                                       terminal_width=lambda: 9)
        buffer = LineBuffer("a\x1bb", 3)
        editor.redraw("$ ", buffer)
        self.assertIn(r"\x1bb", self.stream.getvalue())
        self.assertNotIn("a\x1b", self.stream.getvalue())
        self.assertEqual(buffer.text, "a\x1bb")

    def test_completion_names_escaped(self):
        keys = iter(("\t", "\r"))
        editor = InteractiveLineEditor(self.shell, self.stream,
                                       key_reader=lambda: next(keys))
        with patch.object(editor.completion, "complete",
                          return_value=CompletionResult("ls ", ("a\x1b[2J", "b\nc"))):
            self.assertEqual(editor.read("$ "), "ls ")
        self.assertIn(r"a\x1b[2J" + "\n" + r"b\x0ac", self.stream.getvalue())
        self.assertNotIn("\x1b[2J", self.stream.getvalue())

    def test_progress_labels_escaped(self):
        progress = ProgressRenderer(stream=self.stream)
        filename = "package\x1b[2J\nbad"
        progress.start(filename, 1)
        progress.finish(DownloadResult(filename, 1, 1, 1, "x\x07", ""))
        output = self.stream.getvalue()
        self.assertEqual(output.count(r"package\x1b[2J\x0abad"), 2)
        self.assertIn(r"[STATUS] x\x07", output)

    def test_offline_chat_response_escaped(self):
        command = self.shell.moxyai_commands
        with patch("builtins.input", side_effect=["hello", "/exit"]), \
                patch.object(command, "_respond", return_value="answer\x1b[2J"), \
                redirect_stdout(self.stream):
            command.chat()
        self.assertIn(r"answer\x1b[2J", self.stream.getvalue())
        self.assertNotIn("\x1b[2J", self.stream.getvalue())


if __name__ == "__main__":
    unittest.main()

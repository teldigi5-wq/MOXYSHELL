import shlex
import unittest
from io import StringIO
from unittest.mock import patch

from moxyshell.core.completion import CompletionEngine
from moxyshell.core.pipeline import PipelineParser
from moxyshell.core.shell import MoxyShell
from moxyshell.ui.line_editor import InteractiveLineEditor


class ContextCompletionTests(unittest.TestCase):
    def setUp(self):
        self.shell = MoxyShell()
        self.shell.execute("mkdir /completion-demo")
        self.shell.execute("cd /completion-demo")
        self.shell.execute("touch notes.txt")
        self.shell.execute("touch 'two words.txt'")
        self.shell.execute("touch 'pipe|name.txt'")
        self.shell.execute("mkdir nested")
        self.engine = CompletionEngine(self.shell)

    def assertCompletion(self, text, expected):
        self.assertEqual(self.engine.complete(text).text, expected)

    def assertNoCompletion(self, text):
        result = self.engine.complete(text)
        self.assertEqual(result.text, text)
        self.assertEqual(result.candidates, ())

    def test_content_and_extra_operands_are_not_paths(self):
        for text in ("write notes.txt not", "append notes.txt not",
                     "cat notes.txt not", "cp notes.txt nested/ not",
                     "find -name not", "find . -name not", "echo not"):
            with self.subTest(text=text):
                self.assertNoCompletion(text)
        self.assertCompletion("write not", "write notes.txt ")

    def test_directory_and_second_operand(self):
        self.assertCompletion("cd ne", "cd nested/")
        self.assertNoCompletion("cd not")
        self.assertCompletion("cp notes.txt ne", "cp notes.txt nested/")
        self.assertCompletion("cp -r nested not", "cp -r nested notes.txt ")

    def test_flags_and_option_values(self):
        self.assertCompletion("mkdir -", "mkdir -p ")
        self.assertCompletion("find . -n", "find . -name ")
        self.assertCompletion("head -", "head -n ")
        self.assertNoCompletion("head -n not")
        self.assertCompletion("head -n 3 not", "head -n 3 notes.txt ")
        self.assertNoCompletion("grep -i not")
        self.assertCompletion("grep -i needle not", "grep -i needle notes.txt ")
        self.assertNoCompletion("cut -d not")
        self.assertNoCompletion("cut -d : -f not")
        self.assertCompletion("cut -d : -f 1 not", "cut -d : -f 1 notes.txt ")
        self.assertNoCompletion("clear-history --")
        self.assertNoCompletion("load --")
        self.assertNoCompletion("head --unknown not")

    def test_aliases_include_implicit_arguments(self):
        self.shell.execute("alias read cat")
        self.shell.execute("alias first 'head -n 2'")
        self.shell.execute("alias record 'write notes.txt'")
        self.shell.execute("alias second first")
        self.assertCompletion("read not", "read notes.txt ")
        self.assertCompletion("second not", "second notes.txt ")
        self.assertNoCompletion("record not")
        self.shell.execute("alias loop loop")
        self.assertNoCompletion("loop not")

    def test_dynamic_command_and_theme_names(self):
        self.shell.execute("alias myread cat")
        self.assertCompletion("which myr", "which myread ")
        self.assertCompletion("help MKD", "help mkdir ")
        self.assertCompletion("theme vio", "theme violet ")
        self.assertCompletion("unalias myr", "unalias myread ")
        self.assertCompletion("env HOM", "env HOME ")

    def test_pipeline_and_redirect_completion(self):
        self.assertCompletion("cat notes.txt|gre", "cat notes.txt|grep ")
        self.assertCompletion("echo hi | tee not", "echo hi | tee notes.txt ")
        self.assertCompletion("echo hi|tee -a -- not", "echo hi|tee -a -- notes.txt ")
        self.assertNoCompletion("echo hi|grep x not")
        self.assertNoCompletion("echo hi|cd")
        self.assertCompletion("echo hi >>not", "echo hi >>notes.txt ")
        self.assertCompletion("grep hi < not", "grep hi < notes.txt ")
        self.assertNoCompletion("echo hi > notes.txt not")
        self.assertNoCompletion("echo hi > notes.txt | gre")

    def test_quoted_and_escaped_operators_remain_literal(self):
        self.assertCompletion("cat 'two w", "cat 'two words.txt' ")
        self.assertCompletion("cat pipe", "cat 'pipe|name.txt' ")
        self.assertCompletion(r"cat pipe\|na", "cat 'pipe|name.txt' ")
        self.assertNoCompletion("echo 'quoted | gre")
        self.assertNoCompletion(r"echo escaped\|gre")
        plan = PipelineParser.parse(self.engine.complete("echo hi >two").text)
        self.assertEqual(plan.destination, "two words.txt")
        self.assertEqual(shlex.split(self.engine.complete("cat pipe").text)[1], "pipe|name.txt")

    def test_completion_never_executes_or_changes_virtual_state(self):
        before = self.shell.session.get_history()
        with patch.object(self.shell, "execute", side_effect=AssertionError("execution")), \
             patch.object(self.shell.registry, "execute", side_effect=AssertionError("execution")):
            self.assertCompletion("rm not", "rm notes.txt ")
            self.assertCompletion("echo hi >not", "echo hi >notes.txt ")
        self.assertEqual(before, self.shell.session.get_history())
        self.assertEqual(self.shell.fs.read_file("notes.txt", "/completion-demo"), "")

    def test_tab_in_interactive_editor(self):
        events = iter(list("echo hi|tee not") + ["\t", "\r"])
        editor = InteractiveLineEditor(self.shell, stream=StringIO(),
                                       key_reader=lambda: next(events))
        self.assertEqual(editor.read("$ "), "echo hi|tee notes.txt ")


if __name__ == "__main__":
    unittest.main()

import unittest

from moxyshell.vfs.filesystem import VirtualFileSystem
from moxyshell.services.text import TextEngine


class TextEngineTests(unittest.TestCase):

    def setUp(self):

        self.fs = VirtualFileSystem()

        self.fs.mkdir(
            "/projects/demo/src",
            parents=True
        )

        self.content = (
            "Mozilla\n"
            "Python\n"
            "mozilla explorer\n"
            "Open source\n"
        )

        self.fs.write_file(
            "/projects/demo/notes.txt",
            self.content
        )

        self.fs.write_file(
            "/projects/demo/src/main.py",
            "print('Hello')\n"
        )

        self.engine = TextEngine(
            self.fs,
            "/projects/demo"
        )

    def test_01_literal_grep(self):

        self.assertEqual(
            self.engine.grep(
                ["Mozilla", "notes.txt"]
            ),
            "Mozilla\n"
        )

    def test_02_case_insensitive_grep(self):

        self.assertEqual(
            self.engine.grep(
                ["-i", "Mozilla", "notes.txt"]
            ),
            "Mozilla\nmozilla explorer\n"
        )

    def test_03_numbered_grep(self):

        self.assertEqual(
            self.engine.grep(
                ["-i", "-n", "Mozilla", "notes.txt"]
            ),
            "1:Mozilla\n3:mozilla explorer\n"
        )

    def test_04_inverted_grep(self):

        self.assertEqual(
            self.engine.grep(
                ["-i", "-v", "Mozilla", "notes.txt"]
            ),
            "Python\nOpen source\n"
        )

    def test_05_no_matching_lines(self):

        self.assertEqual(
            self.engine.grep(
                ["missing", "notes.txt"]
            ),
            ""
        )

    def test_06_grep_piped_input(self):

        self.assertEqual(
            self.engine.grep(
                ["Mozilla"],
                stdin=self.content
            ),
            "Mozilla\n"
        )

    def test_07_default_head(self):

        self.assertEqual(
            self.engine.head(
                ["notes.txt"]
            ),
            self.content
        )

    def test_08_head_line_limit(self):

        self.assertEqual(
            self.engine.head(
                ["-n", "2", "notes.txt"]
            ),
            "Mozilla\nPython\n"
        )

    def test_09_tail_line_limit(self):

        self.assertEqual(
            self.engine.tail(
                ["-n", "2", "notes.txt"]
            ),
            "mozilla explorer\nOpen source\n"
        )

    def test_10_zero_lines(self):

        for command in (
            self.engine.head,
            self.engine.tail
        ):

            self.assertEqual(
                command(
                    ["-n", "0", "notes.txt"]
                ),
                ""
            )

    def test_11_invalid_line_counts(self):

        for value in (
            "-1",
            "invalid",
            "10001"
        ):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    self.engine.head(
                        ["-n", value, "notes.txt"]
                    )

    def test_12_wc_line_count(self):

        self.assertEqual(
            self.engine.wc(
                ["-l", "notes.txt"]
            ),
            "4\n"
        )

    def test_13_wc_word_count(self):

        self.assertEqual(
            self.engine.wc(
                ["-w", "notes.txt"]
            ),
            "6\n"
        )

    def test_14_wc_utf8_bytes(self):

        text = "Mozilla \u2764 \u03a9"

        self.assertEqual(
            self.engine.wc(
                ["-c"],
                stdin=text
            ),
            f"{len(text.encode('utf-8'))}\n"
        )

    def test_15_wc_combined_counts(self):

        result = self.engine.wc(
            [],
            stdin="Hello Mozilla\n"
        )

        self.assertEqual(
            result,
            "1 2 14\n"
        )

    def test_16_find_by_extension(self):

        self.assertEqual(
            self.engine.find(
                [".", "-name", "*.py"]
            ),
            "/projects/demo/src/main.py\n"
        )

    def test_17_find_recursive_paths(self):

        result = self.engine.find(["."])

        for path in (
            "/projects/demo",
            "/projects/demo/notes.txt",
            "/projects/demo/src",
            "/projects/demo/src/main.py"
        ):

            self.assertIn(path, result)

    def test_18_missing_file_rejection(self):

        with self.assertRaises(FileNotFoundError):

            self.engine.grep(
                ["Mozilla", "missing.txt"]
            )

    def test_19_ambiguous_input_rejection(self):

        with self.assertRaises(ValueError):

            self.engine.head(
                ["notes.txt"],
                stdin="Piped content"
            )

    def test_20_processing_chain(self):

        filtered = self.engine.process(
            "grep",
            ["-i", "Mozilla"],
            stdin=self.content
        )

        first = self.engine.process(
            "head",
            ["-n", "1"],
            stdin=filtered
        )

        count = self.engine.process(
            "wc",
            ["-l"],
            stdin=first
        )

        self.assertEqual(
            count,
            "1\n"
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

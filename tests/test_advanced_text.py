import unittest

from moxyshell.services.advanced_text import AdvancedTextEngine


class AdvancedTextTests(unittest.TestCase):

    def setUp(self):

        self.engine = AdvancedTextEngine()

    def test_01_sort_ascending(self):

        self.assertEqual(
            self.engine.sort(
                "Mozilla\nFirefox\nPython\n"
            ),
            "Firefox\nMozilla\nPython\n"
        )

    def test_02_sort_reverse(self):

        self.assertEqual(
            self.engine.sort(
                "b\na\nc\n",
                reverse=True
            ),
            "c\nb\na\n"
        )

    def test_03_sort_unique(self):

        self.assertEqual(
            self.engine.sort(
                "b\na\nb\na\n",
                unique=True
            ),
            "a\nb\n"
        )

    def test_04_sort_empty_input(self):

        self.assertEqual(
            self.engine.sort(""),
            ""
        )

    def test_05_sort_missing_final_newline(self):

        self.assertEqual(
            self.engine.sort("b\na"),
            "a\nb\n"
        )

    def test_06_uniq_consecutive_duplicates(self):

        self.assertEqual(
            self.engine.uniq(
                "a\na\nb\nb\na\n"
            ),
            "a\nb\na\n"
        )

    def test_07_uniq_count(self):

        self.assertEqual(
            self.engine.uniq(
                "a\na\nb\n",
                count=True
            ),
            "2 a\n1 b\n"
        )

    def test_08_sort_and_uniq(self):

        sorted_text = self.engine.sort(
            "Mozilla\nPython\nMozilla\n"
        )

        self.assertEqual(
            self.engine.uniq(
                sorted_text,
                count=True
            ),
            "2 Mozilla\n1 Python\n"
        )

    def test_09_cut_single_field(self):

        self.assertEqual(
            self.engine.cut(
                "Mozilla,Firefox,OpenSource\n",
                ",",
                "2"
            ),
            "Firefox\n"
        )

    def test_10_cut_multiple_fields(self):

        self.assertEqual(
            self.engine.cut(
                "a,b,c,d\n",
                ",",
                "1,3"
            ),
            "a,c\n"
        )

    def test_11_cut_field_range(self):

        self.assertEqual(
            self.engine.cut(
                "a,b,c,d\n",
                ",",
                "2-4"
            ),
            "b,c,d\n"
        )

    def test_12_cut_field_order(self):

        self.assertEqual(
            self.engine.parse_fields(
                "3,1,2,1"
            ),
            (1, 2, 3)
        )

    def test_13_cut_invalid_fields(self):

        for selection in (
            "",
            "0",
            "-1",
            "a",
            "3-1",
            "1,,2",
            "10001",
            "1-99999",
            "1-2-3"
        ):

            with self.subTest(
                selection=selection
            ):

                with self.assertRaises(ValueError):

                    self.engine.parse_fields(
                        selection
                    )

    def test_14_cut_invalid_delimiter(self):

        for delimiter in (
            "",
            "::",
            "\n",
            "\x00"
        ):

            with self.subTest(
                delimiter=delimiter
            ):

                with self.assertRaises(ValueError):

                    self.engine.cut(
                        "a,b",
                        delimiter,
                        "1"
                    )

    def test_15_cut_undelimited_lines(self):

        self.assertEqual(
            self.engine.cut(
                "hello\n",
                ",",
                "2"
            ),
            "hello\n"
        )

    def test_16_rev_lines(self):

        self.assertEqual(
            self.engine.rev(
                "MOXY\nPython\n"
            ),
            "YXOM\nnohtyP\n"
        )

    def test_17_blank_lines(self):

        self.assertEqual(
            self.engine.rev("abc\n\n"),
            "cba\n\n"
        )

    def test_18_invalid_content_type(self):

        with self.assertRaises(TypeError):

            self.engine.sort(None)

    def test_19_utf8_text(self):

        self.assertEqual(
            self.engine.rev(
                "\u00e9abc\n"
            ),
            "cba\u00e9\n"
        )

    def test_20_empty_transformations(self):

        self.assertEqual(
            self.engine.uniq(""),
            ""
        )

        self.assertEqual(
            self.engine.rev(""),
            ""
        )

        self.assertEqual(
            self.engine.cut("", ",", "1"),
            ""
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

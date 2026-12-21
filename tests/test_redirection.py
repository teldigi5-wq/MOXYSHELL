import unittest

from moxyshell.core.shell import MoxyShell


class RedirectionTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

        self.fs = self.shell.fs

    def run_command(self, command):

        return self.shell.execute(command)

    def test_01_file_creation(self):

        result = self.run_command(
            "echo Hello > notes.txt"
        )

        self.assertIn(
            "[OK]",
            result
        )

        self.assertEqual(
            self.fs.read_file("/notes.txt"),
            "Hello\n"
        )

    def test_02_file_overwrite(self):

        self.fs.write_file(
            "/notes.txt",
            "Old content"
        )

        self.run_command(
            "echo New > notes.txt"
        )

        self.assertEqual(
            self.fs.read_file("/notes.txt"),
            "New\n"
        )

    def test_03_file_append(self):

        self.run_command(
            "echo First > notes.txt"
        )

        self.run_command(
            "echo Second >> notes.txt"
        )

        self.assertEqual(
            self.fs.read_file("/notes.txt"),
            "First\nSecond\n"
        )

    def test_04_append_creates_missing_file(self):

        self.run_command(
            "echo Hello >> notes.txt"
        )

        self.assertEqual(
            self.fs.read_file("/notes.txt"),
            "Hello\n"
        )

    def test_05_cat_preserves_exact_content(self):

        content = "Line one\nLine two"

        self.fs.write_file(
            "/source.txt",
            content
        )

        self.run_command(
            "cat source.txt > backup.txt"
        )

        self.assertEqual(
            self.fs.read_file("/backup.txt"),
            content
        )

    def test_06_error_like_file_content(self):

        self.fs.write_file(
            "/source.txt",
            "Error: example text"
        )

        self.run_command(
            "cat source.txt > backup.txt"
        )

        self.assertEqual(
            self.fs.read_file("/backup.txt"),
            "Error: example text"
        )

    def test_07_directory_listing(self):

        self.run_command(
            "ls > files.txt"
        )

        result = self.fs.read_file(
            "/files.txt"
        )

        self.assertIn("projects/", result)

        self.assertIn("downloads/", result)

    def test_08_tree_redirection(self):

        self.run_command(
            "tree /home > tree.txt"
        )

        self.assertIn(
            "welcome.txt",
            self.fs.read_file("/tree.txt")
        )

    def test_09_working_directory(self):

        self.run_command(
            "cd /projects"
        )

        self.run_command(
            "pwd > location.txt"
        )

        self.assertEqual(
            self.fs.read_file(
                "/projects/location.txt"
            ),
            "/projects\n"
        )

    def test_10_quoted_destination(self):

        self.run_command(
            'echo Hello > "my notes.txt"'
        )

        self.assertEqual(
            self.fs.read_file(
                "/my notes.txt"
            ),
            "Hello\n"
        )

    def test_11_root_destination_rejection(self):

        result = self.run_command(
            "echo Hello > /"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertTrue(
            self.fs.is_directory("/")
        )

    def test_12_directory_destination_rejection(self):

        result = self.run_command(
            "echo Hello > /projects"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

    def test_13_missing_parent_rejection(self):

        result = self.run_command(
            "echo Hello > /missing/file.txt"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertFalse(
            self.fs.exists("/missing")
        )

    def test_14_failed_source_preserves_destination(self):

        self.fs.write_file(
            "/notes.txt",
            "Important content"
        )

        result = self.run_command(
            "cat missing.txt > notes.txt"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertEqual(
            self.fs.read_file("/notes.txt"),
            "Important content"
        )

    def test_15_mutating_command_rejection(self):

        before = self.fs.tree("/")

        result = self.run_command(
            "mkdir forbidden > output.txt"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertEqual(
            self.fs.tree("/"),
            before
        )

        result = self.run_command(
            "exit > output.txt"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertTrue(
            self.shell.session.running
        )

    def test_16_alias_redirection(self):

        self.run_command(
            "alias greet echo Hello"
        )

        self.run_command(
            "greet > welcome.txt"
        )

        self.assertEqual(
            self.fs.read_file("/welcome.txt"),
            "Hello\n"
        )

    def test_17_unknown_source(self):

        result = self.run_command(
            "unknownxyz > output.txt"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertFalse(
            self.fs.exists("/output.txt")
        )

    def test_18_literal_operator_handling(self):

        self.assertEqual(
            self.run_command(
                'echo "A | B > C"'
            ),
            "A | B > C"
        )

        self.run_command(
            'echo "A > B" > notes.txt'
        )

        self.assertEqual(
            self.fs.read_file("/notes.txt"),
            "A > B\n"
        )

    def test_19_mutating_pipeline_rejection(self):

        result = self.run_command(
            "echo Hello | mkdir forbidden > output.txt"
        )

        self.assertTrue(
            result.startswith("Error:")
        )

        self.assertFalse(
            self.fs.exists("/output.txt")
        )

    def test_20_single_history_entry(self):

        command = "echo Hello > notes.txt"

        self.run_command(command)

        self.assertEqual(
            self.shell.session.get_history(),
            [command]
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

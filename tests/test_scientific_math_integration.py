import math
import unittest

from unittest.mock import Mock

from moxyshell.core.shell import MoxyShell
from moxyshell.services.moxyai.knowledge import KnowledgeBase


class ScientificMathIntegrationTests(unittest.TestCase):

    def setUp(self):

        self.shell = MoxyShell()

        self.shell.moxyai_commands.renderer = Mock()

    def run_command(self, command):

        return self.shell.execute(command)

    def test_01_standard_calculator(self):

        self.assertEqual(
            self.run_command("calc 10 + 20"),
            "30"
        )

    def test_02_standard_limits_preserved(self):

        self.assertTrue(
            self.run_command(
                "calc 2 ** 1000"
            ).startswith("Error:")
        )

    def test_03_scientific_large_integer(self):

        self.assertEqual(
            self.run_command(
                "calc --scientific 2 ** 1000"
            ),
            str(2 ** 1000)
        )

    def test_04_scientific_square_root(self):

        self.assertEqual(
            self.run_command(
                "calc --scientific sqrt(144)"
            ),
            "12"
        )

    def test_05_scientific_trigonometry(self):

        result = float(
            self.run_command(
                "calc --scientific sin(30)"
            )
        )

        self.assertAlmostEqual(result, 0.5)

    def test_06_scientific_logarithm(self):

        self.assertEqual(
            self.run_command(
                "calc --scientific log(1000)"
            ),
            "3"
        )

    def test_07_large_factorial(self):

        self.assertEqual(
            self.run_command(
                "calc --scientific factorial(100)"
            ),
            str(math.factorial(100))
        )

    def test_08_number_theory(self):

        self.assertEqual(
            self.run_command(
                "calc --scientific gcd(120,84)"
            ),
            "12"
        )

    def test_09_statistics(self):

        self.assertEqual(
            self.run_command(
                "calc --scientific mean(87,92,65,100,78)"
            ),
            "84.4"
        )

    def test_10_combinatorics(self):

        self.assertEqual(
            self.run_command(
                "calc --scientific comb(100,50)"
            ),
            str(math.comb(100,50))
        )

    def test_11_custom_precision(self):

        result = self.run_command(
            "calc --precision 100 1 / 7"
        )

        self.assertEqual(
            len(result.split(".")[1]),
            100
        )

    def test_12_maximum_precision(self):

        result = self.run_command(
            "calc --precision 200 1 / 7"
        )

        self.assertEqual(
            len(result.split(".")[1]),
            200
        )

    def test_13_combined_options(self):

        first = self.run_command(
            "calc --scientific --precision 100 1 / 7"
        )

        second = self.run_command(
            "calc --precision 100 --scientific 1 / 7"
        )

        self.assertEqual(first, second)

    def test_14_invalid_precision(self):

        for command in (
            "calc --precision",
            "calc --precision abc 1 / 7",
            "calc --precision 0 1 / 7",
            "calc --precision 201 1 / 7"
        ):

            with self.subTest(command=command):

                self.assertTrue(
                    self.run_command(
                        command
                    ).startswith("Error:")
                )

    def test_15_invalid_options(self):

        for command in (
            "calc --unknown 1 + 2",
            "calc --scientific --scientific 2 + 2",
            "calc --precision 50 --precision 100 1 / 7"
        ):

            with self.subTest(command=command):

                self.assertTrue(
                    self.run_command(
                        command
                    ).startswith("Error:")
                )

    def test_16_missing_expression(self):

        for command in (
            "calc",
            "calc --scientific",
            "calc --precision 100"
        ):

            with self.subTest(command=command):

                self.assertTrue(
                    self.run_command(
                        command
                    ).startswith("Error:")
                )

    def test_17_unsupported_function_protection(self):

        before = self.shell.fs.tree("/")

        for command in (
            "calc --scientific open(1)",
            "calc --scientific print(1)",
            "calc --scientific factorial(10000)",
            "calc --scientific 2 ** 1000000"
        ):

            with self.subTest(command=command):

                self.assertTrue(
                    self.run_command(
                        command
                    ).startswith("Error:")
                )

        self.assertEqual(
            self.shell.fs.tree("/"),
            before
        )

        self.assertTrue(
            self.shell.session.running
        )

    def test_18_mathematics_reference(self):

        result = self.run_command(
            "calc --help"
        )

        for text in (
            "MOXY MATH",
            "--scientific",
            "--precision",
            "factorial",
            "variance",
            "degrees"
        ):

            self.assertIn(text, result)

    def test_19_moxyai_awareness(self):

        result = self.run_command(
            'moxyai ask "How do I use calc?"'
        )

        self.assertIn(
            "Command: calc",
            result
        )

        self.assertIn(
            "--scientific",
            result
        )

        self.assertIn(
            "--precision",
            result
        )

    def test_20_command_count_preserved(self):

        registered = set(
            self.shell.registry.list_commands()
        )

        documented = set(
            KnowledgeBase().list_commands()
        )

        self.assertEqual(
            len(registered),
            58
        )

        self.assertEqual(
            registered,
            documented
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

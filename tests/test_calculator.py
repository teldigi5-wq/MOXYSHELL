import unittest

from unittest.mock import Mock

from moxyshell.services.calculator import CalculatorEngine
from moxyshell.services.moxyai.knowledge import KnowledgeBase

from moxyshell.core.shell import MoxyShell
from moxyshell.core.completion import CompletionEngine


class CalculatorTests(unittest.TestCase):

    def setUp(self):

        self.engine = CalculatorEngine()

    def test_01_addition(self):

        self.assertEqual(
            self.engine.calculate("10 + 20"),
            "30"
        )

    def test_02_subtraction(self):

        self.assertEqual(
            self.engine.calculate("10 - 25"),
            "-15"
        )

    def test_03_multiplication(self):

        self.assertEqual(
            self.engine.calculate("12 * 12"),
            "144"
        )

    def test_04_division(self):

        self.assertEqual(
            self.engine.calculate("100 / 4"),
            "25"
        )

    def test_05_floor_division(self):

        self.assertEqual(
            self.engine.calculate("17 // 5"),
            "3"
        )

    def test_06_modulus(self):

        self.assertEqual(
            self.engine.calculate("17 % 5"),
            "2"
        )

    def test_07_exponentiation(self):

        self.assertEqual(
            self.engine.calculate("2 ** 10"),
            "1024"
        )

    def test_08_operator_precedence(self):

        self.assertEqual(
            self.engine.calculate("2 + 3 * 4"),
            "14"
        )

    def test_09_parentheses(self):

        self.assertEqual(
            self.engine.calculate("(25 + 75) * 4"),
            "400"
        )

    def test_10_decimal_numbers(self):

        self.assertEqual(
            self.engine.calculate("0.1 + 0.2"),
            "0.3"
        )

    def test_11_negative_numbers(self):

        self.assertEqual(
            self.engine.calculate("-5 * -4"),
            "20"
        )

    def test_12_scientific_notation(self):

        self.assertEqual(
            self.engine.calculate("1e3 + 2e2"),
            "1200"
        )

    def test_13_division_by_zero(self):

        for expression in (
            "1 / 0",
            "1 // 0",
            "1 % 0",
            "0 ** -1"
        ):

            with self.subTest(
                expression=expression
            ):

                with self.assertRaises(ValueError):

                    self.engine.calculate(
                        expression
                    )

    def test_14_invalid_expressions(self):

        for expression in (
            "",
            "1 +",
            "(1 + 2",
            "1..2",
            "2 *** 3"
        ):

            with self.subTest(
                expression=expression
            ):

                with self.assertRaises(ValueError):

                    self.engine.calculate(
                        expression
                    )

    def test_15_function_call_rejection(self):

        for expression in (
            "abs(-5)",
            "print(1)",
            "e(2)"
        ):

            with self.subTest(
                expression=expression
            ):

                with self.assertRaises(ValueError):

                    self.engine.calculate(
                        expression
                    )

    def test_16_non_arithmetic_rejection(self):

        for expression in (
            "True",
            "[1, 2]",
            "(1, 2)",
            "1 < 2",
            "2 ^ 3",
            "1;2"
        ):

            with self.subTest(
                expression=expression
            ):

                with self.assertRaises(ValueError):

                    self.engine.calculate(
                        expression
                    )

    def test_17_exponent_limit(self):

        with self.assertRaises(ValueError):

            self.engine.calculate(
                "2 ** 1000000"
            )

    def test_18_magnitude_limit(self):

        with self.assertRaises(ValueError):

            self.engine.calculate(
                "10 ** 100 * 100"
            )

    def test_19_expression_length_limit(self):

        with self.assertRaises(ValueError):

            self.engine.calculate(
                "1+" * 512 + "1"
            )

    def test_20_expression_complexity_limit(self):

        with self.assertRaises(ValueError):

            self.engine.calculate(
                "+".join(["1"] * 100)
            )

    def test_21_non_finite_rejection(self):

        with self.assertRaises(ValueError):

            self.engine.calculate(
                "1e999"
            )

    def test_22_complex_number_rejection(self):

        with self.assertRaises(ValueError):

            self.engine.calculate(
                "(-1) ** 0.5"
            )

    def test_23_shell_integration(self):

        shell = MoxyShell()

        self.assertEqual(
            shell.execute(
                "calc (25 + 75) * 4"
            ),
            "400"
        )

        self.assertTrue(
            shell.execute(
                "calc 1 / 0"
            ).startswith("Error:")
        )

        self.assertTrue(
            shell.session.running
        )

    def test_24_registration_and_knowledge(self):

        shell = MoxyShell()

        shell.moxyai_commands.renderer = Mock()

        self.assertEqual(
            len(shell.registry.list_commands()),
            58
        )

        self.assertEqual(
            set(shell.registry.list_commands()),
            set(KnowledgeBase().list_commands())
        )

        self.assertIn(
            "UTILITIES [6]",
            shell.execute("help")
        )

        self.assertIn(
            "Command: calc",
            shell.execute("help calc")
        )

        self.assertIn(
            "Command: calc",
            shell.execute(
                'moxyai ask "How do I use calc?"'
            )
        )

        completion = CompletionEngine(shell)

        self.assertEqual(
            completion.complete("cal").text,
            "calc "
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

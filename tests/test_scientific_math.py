import unittest

from decimal import Decimal
from moxyshell.services.scientific_math import ScientificMathEngine


class ScientificMathTests(unittest.TestCase):

    def setUp(self):

        self.engine = ScientificMathEngine()

    def test_01_large_integer(self):

        self.assertEqual(
            self.engine.calculate("2 ** 1000"),
            str(2 ** 1000)
        )

    def test_02_large_multiplication(self):

        left = 98765432109876543210
        right = 12345678901234567890

        self.assertEqual(
            self.engine.calculate(
                f"{left} * {right}"
            ),
            str(left * right)
        )

    def test_03_exact_decimal_addition(self):

        self.assertEqual(
            self.engine.calculate("0.1 + 0.2"),
            "0.3"
        )

    def test_04_high_precision_division(self):

        result = self.engine.calculate(
            "1 / 7",
            precision=100
        )

        self.assertEqual(
            len(result.split(".")[1]),
            100
        )

        self.assertTrue(
            result.startswith("0.142857")
        )

    def test_05_square_root(self):

        self.assertEqual(
            self.engine.calculate("sqrt(144)"),
            "12"
        )

    def test_06_common_logarithm(self):

        self.assertEqual(
            self.engine.calculate("log(1000)"),
            "3"
        )

    def test_07_custom_logarithm(self):

        result = Decimal(
            self.engine.calculate("log(1024, 2)")
        )

        self.assertLess(
            abs(result - Decimal(10)),
            Decimal("1e-40")
        )

    def test_08_natural_logarithm(self):

        self.assertEqual(
            self.engine.calculate("ln(1)"),
            "0"
        )

    def test_09_exponential(self):

        self.assertEqual(
            self.engine.calculate("exp(0)"),
            "1"
        )

    def test_10_sine(self):

        result = float(
            self.engine.calculate("sin(30)")
        )

        self.assertAlmostEqual(result, 0.5)

    def test_11_cosine(self):

        self.assertEqual(
            self.engine.calculate("cos(0)"),
            "1"
        )

    def test_12_tangent(self):

        result = float(
            self.engine.calculate("tan(45)")
        )

        self.assertAlmostEqual(result, 1.0)

    def test_13_nested_functions(self):

        self.assertEqual(
            self.engine.calculate(
                "sqrt(abs(-144)) + log(100)"
            ),
            "14"
        )

    def test_14_constants(self):

        self.assertTrue(
            self.engine.calculate("pi").startswith(
                "3.14159"
            )
        )

        self.assertTrue(
            self.engine.calculate("e").startswith(
                "2.71828"
            )
        )

    def test_15_invalid_domains(self):

        for expression in (
            "sqrt(-1)",
            "ln(0)",
            "log(-10)",
            "log(10, 1)",
            "tan(90)",
            "1 / 0"
        ):

            with self.subTest(
                expression=expression
            ):

                with self.assertRaises(ValueError):

                    self.engine.calculate(
                        expression
                    )

    def test_16_precision_limits(self):

        for precision in (0, 15, 201, 10000):

            with self.subTest(
                precision=precision
            ):

                with self.assertRaises(ValueError):

                    self.engine.calculate(
                        "1 / 7",
                        precision=precision
                    )

    def test_17_exponent_limit(self):

        with self.assertRaises(ValueError):

            self.engine.calculate(
                "2 ** 1000000"
            )

    def test_18_magnitude_limit(self):

        with self.assertRaises(ValueError):

            self.engine.calculate(
                "10 ** 2000 * 10"
            )

    def test_19_unsupported_operations(self):

        for expression in (
            "print(1)",
            "open(1)",
            "unknown(1)",
            "sqrt(4, 5)",
            "pi.real",
            "1;2",
            "True"
        ):

            with self.subTest(
                expression=expression
            ):

                with self.assertRaises(ValueError):

                    self.engine.calculate(
                        expression
                    )

    def test_20_expression_limits(self):

        for expression in (
            "1+" * 2048 + "1",
            "+".join(["1"] * 200)
        ):

            with self.subTest(
                expression=expression
            ):

                with self.assertRaises(ValueError):

                    self.engine.calculate(
                        expression
                    )


if __name__ == "__main__":

    unittest.main(verbosity=2)

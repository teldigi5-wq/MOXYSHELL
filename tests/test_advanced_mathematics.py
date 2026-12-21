import math
import unittest

from decimal import Decimal

from moxyshell.services.scientific_math import ScientificMathEngine


class AdvancedMathematicsTests(unittest.TestCase):

    def setUp(self):

        self.engine = ScientificMathEngine()

    def calculate(self, expression):

        return self.engine.calculate(expression)

    def test_01_factorial(self):

        self.assertEqual(
            self.calculate("factorial(10)"),
            "3628800"
        )

    def test_02_large_factorial(self):

        self.assertEqual(
            self.calculate("factorial(100)"),
            str(math.factorial(100))
        )

    def test_03_factorial_zero(self):

        self.assertEqual(
            self.calculate("factorial(0)"),
            "1"
        )

    def test_04_factorial_limits(self):

        for expression in (
            "factorial(-1)",
            "factorial(501)",
            "factorial(2.5)"
        ):

            with self.subTest(expression=expression):

                with self.assertRaises(ValueError):

                    self.calculate(expression)

    def test_05_gcd(self):

        self.assertEqual(
            self.calculate("gcd(120,84)"),
            "12"
        )

    def test_06_multiple_gcd(self):

        self.assertEqual(
            self.calculate("gcd(24,36,60)"),
            "12"
        )

    def test_07_lcm(self):

        self.assertEqual(
            self.calculate("lcm(12,18)"),
            "36"
        )

    def test_08_multiple_lcm(self):

        self.assertEqual(
            self.calculate("lcm(4,6,10)"),
            "60"
        )

    def test_09_combinations(self):

        self.assertEqual(
            self.calculate("comb(10,3)"),
            "120"
        )

    def test_10_permutations(self):

        self.assertEqual(
            self.calculate("perm(10,3)"),
            "720"
        )

    def test_11_invalid_combinatorics(self):

        for expression in (
            "comb(5,6)",
            "perm(5,-1)",
            "comb(501,2)",
            "perm(2.5,1)"
        ):

            with self.subTest(expression=expression):

                with self.assertRaises(ValueError):

                    self.calculate(expression)

    def test_12_prime_numbers(self):

        for number in (2, 3, 5, 97, 104729):

            with self.subTest(number=number):

                self.assertEqual(
                    self.calculate(
                        f"isprime({number})"
                    ),
                    "1"
                )

    def test_13_composite_numbers(self):

        for number in (-5, 0, 1, 4, 49, 100):

            with self.subTest(number=number):

                self.assertEqual(
                    self.calculate(
                        f"isprime({number})"
                    ),
                    "0"
                )

    def test_14_prime_input_limit(self):

        with self.assertRaises(ValueError):

            self.calculate(
                "isprime(1000000001)"
            )

    def test_15_mean(self):

        self.assertEqual(
            self.calculate("mean(10,20,30)"),
            "20"
        )

    def test_16_decimal_mean(self):

        self.assertEqual(
            self.calculate("mean(0.1,0.2,0.3)"),
            "0.2"
        )

    def test_17_median(self):

        self.assertEqual(
            self.calculate("median(1,3,9,11)"),
            "6"
        )

    def test_18_variance(self):

        self.assertEqual(
            self.calculate("variance(1,2,3)"),
            "1"
        )

    def test_19_population_variance(self):

        result = Decimal(
            self.calculate("pvariance(1,2,3)")
        )

        self.assertAlmostEqual(
            float(result),
            2 / 3
        )

    def test_20_standard_deviation(self):

        self.assertEqual(
            self.calculate("stdev(1,2,3)"),
            "1"
        )

    def test_21_population_standard_deviation(self):

        self.assertEqual(
            self.calculate("pstdev(2,2,2)"),
            "0"
        )

    def test_22_aggregate_functions(self):

        expected = {
            "min(10,20,30)": "10",
            "max(10,20,30)": "30",
            "sum(10,20,30)": "60",
            "count(10,20,30)": "3"
        }

        for expression, result in expected.items():

            with self.subTest(expression=expression):

                self.assertEqual(
                    self.calculate(expression),
                    result
                )

    def test_23_invalid_statistics_arguments(self):

        for expression in (
            "mean()",
            "median()",
            "stdev(1)",
            "variance(1)",
            "gcd(10)"
        ):

            with self.subTest(expression=expression):

                with self.assertRaises(ValueError):

                    self.calculate(expression)

        expression = (
            "sum("
            + ",".join(["1"] * 65)
            + ")"
        )

        with self.assertRaises(ValueError):

            self.calculate(expression)

    def test_24_nested_mathematics(self):

        self.assertEqual(
            self.calculate(
                "factorial(5) + gcd(120,84) + mean(10,20,30)"
            ),
            "152"
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)

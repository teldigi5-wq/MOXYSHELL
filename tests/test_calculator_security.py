"""Numeric bounds and isolation of the calculator's Decimal policy."""
import ast
import unittest
from decimal import Decimal, DefaultContext, getcontext, ROUND_DOWN
from unittest.mock import patch

from moxyshell.core.shell import MoxyShell
from moxyshell.services.calculator import CalculatorEngine as Basic
from moxyshell.services.scientific_math import ScientificMathEngine as Science


class CalculatorSecurityTests(unittest.TestCase):
    def test_scientific_underflow_not_silent_zero(self):
        for expression in ("1e-2000 * 1e-2000", "exp(-100000)",
                           "1e-2000 / 10", "10 ** -2000 / 10",
                           "(-1e-2000) * 1e-2000"):
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                Science.calculate(expression)

    def test_exact_zero_and_cancellation_allowed(self):
        for expression in ("0", "0e-999999999", "0e999999999", "-0.0",
                           "0e-999999999 * 1e2000", "1e-2000 - 1e-2000"):
            with self.subTest(expression=expression):
                self.assertEqual(Science.calculate(expression), "0")

    def test_extreme_zero_scale_canonicalized(self):
        value = Science.validate(Decimal("0e-999999999"))
        self.assertEqual(value.as_tuple(), Decimal(0).as_tuple())

    def test_boundary_nonzero_magnitude_remains_supported(self):
        self.assertEqual(Science.calculate("1e-2000"), "0." + "0" * 1999 + "1")
        self.assertEqual(Science.calculate("1e2000"), "1" + "0" * 2000)

    def test_rounding_is_independent_of_decimal_default_context(self):
        original = DefaultContext.rounding
        try:
            DefaultContext.rounding = ROUND_DOWN
            self.assertEqual(Science.calculate("2/3", precision=16), "0.6666666666666667")
        finally:
            DefaultContext.rounding = original

    def test_inexact_trap_does_not_leak_from_default_context(self):
        from decimal import Inexact
        original = DefaultContext.traps[Inexact]
        try:
            DefaultContext.traps[Inexact] = True
            self.assertEqual(Science.calculate("2/3", precision=16), "0.6666666666666667")
        finally:
            DefaultContext.traps[Inexact] = original

    def test_calculation_does_not_alter_caller_context(self):
        caller = getcontext()
        before = caller.copy()
        Science.calculate("1/7", precision=100)
        with self.assertRaises(ValueError):
            Science.calculate("exp(-100000)")
        self.assertIs(getcontext(), caller)
        self.assertEqual(caller.prec, before.prec)
        self.assertEqual(caller.rounding, before.rounding)
        self.assertEqual(caller.traps, before.traps)
        self.assertEqual(caller.flags, before.flags)

    def test_function_argument_limit_precedes_child_evaluation(self):
        expression = "sum(" + ",".join(["1/0"] + ["1"] * 64) + ")"
        with self.assertRaisesRegex(ValueError, "argument limit"):
            Science.calculate(expression)

    def test_integer_power_preflight_does_not_construct_huge_result(self):
        with patch.dict(Basic.BINARY_OPERATORS, {ast.Pow: lambda *_: self.fail("power evaluated")}):
            with self.assertRaisesRegex(ValueError, "magnitude"):
                Basic.calculate("99999999999999999999**100")

    def test_integer_power_boundary_remains_supported(self):
        self.assertEqual(Basic.calculate("10**100"), "1" + "0"*100)
        self.assertEqual(Basic.calculate("(-2)**10"), "1024")
        self.assertEqual(Basic.calculate("2**-3"), "0.125")

    def test_trigonometric_angle_underflow_is_rejected(self):
        for name in ("sin", "cos", "tan"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "underflow"):
                Science.calculate(f"{name}(1e-2000)")
        self.assertEqual(Science.calculate("sin(0)"), "0")
        self.assertEqual(Science.calculate("cos(0)"), "1")

    def test_shell_underflow_is_error_and_session_recovers(self):
        shell = MoxyShell()
        self.assertTrue(shell.execute("calc --scientific 1e-2000*1e-2000").startswith("Error:"))
        self.assertEqual(shell.execute("calc --scientific 2+3"), "5")

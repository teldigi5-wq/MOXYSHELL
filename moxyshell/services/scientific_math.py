import ast
import math
import operator
import re
import statistics

from decimal import (
    Decimal,
    DecimalException,
    Context,
    DivisionByZero, InvalidOperation, Overflow, Underflow, Subnormal,
    ROUND_HALF_EVEN,
    localcontext
)


class ScientificMathEngine:

    DEFAULT_PRECISION = 50
    MAX_PRECISION = 200

    MAX_LENGTH = 2048
    MAX_NODES = 256
    MAX_DEPTH = 32

    MAX_FUNCTION_ARGS = 64
    MAX_FACTORIAL = 500
    MAX_PRIME_INPUT = 1000000000

    MAX_EXPONENT = 2000
    MAX_MAGNITUDE = 10 ** 2000

    OPERATORS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul
    }

    @classmethod
    def validate(cls, value):

        if type(value) not in (int, Decimal):

            raise ValueError(
                "Only real numbers are supported"
            )

        if isinstance(value, Decimal):

            if not value.is_finite():

                raise ValueError(
                    "Non-finite number"
                )

            # Canonicalize signed/scale-bearing zero. Otherwise a zero
            # literal with a huge exponent can carry that scale across calls.
            if not value:
                return Decimal(0)

            magnitude = value.copy_abs()

            if value.adjusted() < -2000:

                raise ValueError(
                    "Minimum magnitude limit exceeded"
                )

        else:

            magnitude = abs(value)

        if magnitude > cls.MAX_MAGNITUDE:

            raise ValueError(
                "Maximum magnitude limit exceeded"
            )

        return value

    @staticmethod
    def decimal(value):

        return Decimal(value)

    @classmethod
    def integer(cls, value):

        if isinstance(value, Decimal):

            if value != value.to_integral_value():

                raise ValueError(
                    "An integer is required"
                )

        return int(value)

    @classmethod
    def power(cls, left, right):

        exponent = cls.integer(right)

        if abs(exponent) > cls.MAX_EXPONENT:

            raise ValueError(
                "Exponent limit exceeded"
            )

        if type(left) is int and exponent >= 0:

            if abs(left) > 1:

                minimum_bits = (
                    (abs(left).bit_length() - 1)
                    * exponent
                )

                if minimum_bits > cls.MAX_MAGNITUDE.bit_length():

                    raise ValueError(
                        "Power result exceeds magnitude limit"
                    )

            return cls.validate(
                left ** exponent
            )

        return cls.validate(
            Decimal(left) ** exponent
        )


    @classmethod
    def integer_function(cls, name, args):

        values = [
            cls.integer(value)
            for value in args
        ]

        if name == "factorial":

            if len(values) != 1:

                raise ValueError(
                    "factorial requires one integer"
                )

            number = values[0]

            if not 0 <= number <= cls.MAX_FACTORIAL:

                raise ValueError(
                    "Factorial input must be 0 to 500"
                )

            return math.factorial(number)

        if name in ("comb", "perm"):

            if len(values) != 2:

                raise ValueError(
                    f"{name} requires two integers"
                )

            n, r = values

            if not 0 <= r <= n <= cls.MAX_FACTORIAL:

                raise ValueError(
                    "Require 0 <= r <= n <= 500"
                )

            if name == "comb":

                return math.comb(n, r)

            return math.perm(n, r)

        if name == "gcd":

            if len(values) < 2:

                raise ValueError(
                    "gcd requires at least two integers"
                )

            return math.gcd(*values)

        if name == "lcm":

            if len(values) < 2:

                raise ValueError(
                    "lcm requires at least two integers"
                )

            result = 1

            for value in values:

                result = cls.validate(
                    math.lcm(result, value)
                )

            return result

        if name == "isprime":

            if len(values) != 1:

                raise ValueError(
                    "isprime requires one integer"
                )

            number = values[0]

            if abs(number) > cls.MAX_PRIME_INPUT:

                raise ValueError(
                    "Prime checking input limit exceeded"
                )

            if number < 2:
                return 0

            if number == 2:
                return 1

            if number % 2 == 0:
                return 0

            limit = math.isqrt(number)

            for divisor in range(3, limit + 1, 2):

                if number % divisor == 0:
                    return 0

            return 1

        raise ValueError(
            f"Unsupported integer function: {name}"
        )

    @classmethod
    def statistics_function(cls, name, args):

        if not args:

            raise ValueError(
                f"{name} requires numeric arguments"
            )

        if name == "count":

            return len(args)

        if name == "min":

            return min(args)

        if name == "max":

            return max(args)

        if name == "sum":

            result = 0

            for value in args:

                result = cls.validate(
                    result + value
                )

            return result

        values = [
            Decimal(value)
            for value in args
        ]

        if name in ("variance", "stdev"):

            if len(values) < 2:

                raise ValueError(
                    f"{name} requires at least two values"
                )

        functions = {
            "mean": statistics.mean,
            "median": statistics.median,
            "variance": statistics.variance,
            "pvariance": statistics.pvariance,
            "stdev": statistics.stdev,
            "pstdev": statistics.pstdev
        }

        if name not in functions:

            raise ValueError(
                f"Unsupported statistical function: {name}"
            )

        return functions[name](values)


    @classmethod
    def scientific_function(cls, name, args):

        if len(args) > cls.MAX_FUNCTION_ARGS:

            raise ValueError(
                "Maximum function argument limit exceeded"
            )

        if name in (
            "factorial", "comb", "perm",
            "gcd", "lcm", "isprime"
        ):

            return cls.integer_function(
                name,
                args
            )

        if name in (
            "mean", "median", "variance",
            "pvariance", "stdev", "pstdev",
            "min", "max", "sum", "count"
        ):

            return cls.statistics_function(
                name,
                args
            )


        if name == "abs" and len(args) == 1:

            value = args[0]

            if isinstance(value, Decimal):

                return value.copy_abs()

            return abs(value)

        if name == "sqrt" and len(args) == 1:

            return Decimal(args[0]).sqrt()

        if name == "ln" and len(args) == 1:

            return Decimal(args[0]).ln()

        if name == "exp" and len(args) == 1:

            return Decimal(args[0]).exp()

        if name == "log" and len(args) in (1, 2):

            value = Decimal(args[0])

            if len(args) == 1:

                return value.log10()

            base = Decimal(args[1])

            if base <= 0 or base == 1:

                raise ValueError(
                    "Invalid logarithm base"
                )

            return value.ln() / base.ln()

        if name in ("sin", "cos", "tan") and len(args) == 1:

            if abs(args[0]) > 10 ** 12:

                raise ValueError(
                    "Trigonometric angle limit exceeded"
                )

            angle = math.radians(
                float(args[0])
            )

            if args[0] and angle == 0:
                raise ValueError("Trigonometric angle underflow")

            if name == "sin":

                result = math.sin(angle)

            elif name == "cos":

                result = math.cos(angle)

            else:

                if abs(math.cos(angle)) < 1e-14:

                    raise ValueError(
                        "Undefined tangent"
                    )

                result = math.tan(angle)

            return Decimal(
                format(result, ".15g")
            )

        raise ValueError(
            f"Unsupported function or arguments: {name}"
        )

    @classmethod
    def evaluate(cls, node, source, depth=0):

        if depth > cls.MAX_DEPTH:

            raise ValueError(
                "Expression nesting limit exceeded"
            )

        if isinstance(node, ast.Constant):

            if type(node.value) is int:

                return cls.validate(node.value)

            if type(node.value) is float:

                literal = ast.get_source_segment(
                    source,
                    node
                )

                return cls.validate(
                    Decimal(literal)
                )

            raise ValueError(
                "Unsupported numeric literal"
            )

        if isinstance(node, ast.Name):

            if node.id == "pi":

                return Decimal(str(math.pi))

            if node.id == "e":

                return Decimal(1).exp()

            raise ValueError(
                f"Unknown constant: {node.id}"
            )

        if isinstance(node, ast.UnaryOp):

            value = cls.evaluate(
                node.operand,
                source,
                depth + 1
            )

            if isinstance(node.op, ast.UAdd):

                return value

            if isinstance(node.op, ast.USub):

                if isinstance(value, Decimal):

                    return value.copy_negate()

                return -value

            raise ValueError(
                "Unsupported unary operator"
            )

        if isinstance(node, ast.BinOp):

            left = cls.evaluate(
                node.left,
                source,
                depth + 1
            )

            right = cls.evaluate(
                node.right,
                source,
                depth + 1
            )

            if isinstance(node.op, ast.Pow):

                return cls.power(
                    left,
                    right
                )

            if isinstance(node.op, ast.Div):

                return cls.validate(
                    Decimal(left) / Decimal(right)
                )

            if isinstance(node.op, ast.FloorDiv):

                return cls.validate(
                    cls.integer(left)
                    // cls.integer(right)
                )

            if isinstance(node.op, ast.Mod):

                return cls.validate(
                    cls.integer(left)
                    % cls.integer(right)
                )

            operation = cls.OPERATORS.get(
                type(node.op)
            )

            if operation is None:

                raise ValueError(
                    "Unsupported arithmetic operator"
                )

            return cls.validate(
                operation(left, right)
            )

        if isinstance(node, ast.Call):

            if (
                not isinstance(node.func, ast.Name)
                or node.keywords
            ):

                raise ValueError(
                    "Unsupported function call"
                )

            if len(node.args) > cls.MAX_FUNCTION_ARGS:
                raise ValueError("Maximum function argument limit exceeded")

            args = [
                cls.evaluate(
                    arg,
                    source,
                    depth + 1
                )
                for arg in node.args
            ]

            return cls.validate(
                cls.scientific_function(
                    node.func.id,
                    args
                )
            )

        raise ValueError(
            "Unsupported mathematical expression"
        )

    @classmethod
    def calculate(cls, expression, precision=50):

        if not isinstance(expression, str):

            raise TypeError(
                "Expression must be text"
            )

        if (
            type(precision) is not int
            or not 16 <= precision <= cls.MAX_PRECISION
        ):

            raise ValueError(
                "Precision must be between 16 and 200"
            )

        expression = expression.strip()

        if not expression:

            raise ValueError(
                "Expression cannot be empty"
            )

        if len(expression) > cls.MAX_LENGTH:

            raise ValueError(
                "Expression length limit exceeded"
            )

        if not re.fullmatch(
            r"[0-9A-Za-z_+\-*/%.,() \t]+",
            expression
        ):

            raise ValueError(
                "Invalid mathematical characters"
            )

        try:

            tree = ast.parse(
                expression,
                mode="eval"
            )

        except (SyntaxError, RecursionError):

            raise ValueError(
                "Invalid mathematical expression"
            ) from None

        if sum(
            1 for _ in ast.walk(tree)
        ) > cls.MAX_NODES:

            raise ValueError(
                "Expression complexity limit exceeded"
            )

        # Use an explicit policy rather than inheriting global Decimal
        # defaults. In particular never silently round an underflow to zero.
        context = Context(
            prec=precision,
            rounding=ROUND_HALF_EVEN,
            Emax=2000,
            Emin=-2000,
            capitals=1,
            clamp=0,
            flags=[],
            traps=[InvalidOperation, DivisionByZero, Overflow, Underflow, Subnormal]
        )

        try:

            with localcontext(context):

                result = cls.validate(
                    cls.evaluate(
                        tree.body,
                        expression
                    )
                )

                if isinstance(result, int):

                    return str(result)

                if result == 0:

                    return "0"

                text = format(result, "f")

                if "." in text:

                    text = text.rstrip("0").rstrip(".")

                return text

        except (DecimalException, ZeroDivisionError, OverflowError):

            raise ValueError(
                "Invalid or out-of-range mathematical operation"
            ) from None

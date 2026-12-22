import ast
import math
import operator
import re


class CalculatorEngine:

    MAX_EXPRESSION_LENGTH = 512
    MAX_NODES = 128
    MAX_DEPTH = 32
    MAX_EXPONENT = 100
    MAX_MAGNITUDE = 10 ** 100

    BINARY_OPERATORS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow
    }

    UNARY_OPERATORS = {
        ast.UAdd: operator.pos,
        ast.USub: operator.neg
    }

    @classmethod
    def validate_number(cls, value):

        if type(value) not in (int, float):

            raise ValueError(
                "Only real numbers are supported"
            )

        if isinstance(value, float):

            if not math.isfinite(value):

                raise ValueError(
                    "Non-finite result is not supported"
                )

        if abs(value) > cls.MAX_MAGNITUDE:

            raise ValueError(
                "Numeric magnitude limit exceeded"
            )

        return value

    @classmethod
    def evaluate_node(cls, node, depth=0):

        if depth > cls.MAX_DEPTH:

            raise ValueError(
                "Expression nesting limit exceeded"
            )

        if isinstance(node, ast.Constant):

            return cls.validate_number(node.value)

        if isinstance(node, ast.UnaryOp):

            operation = cls.UNARY_OPERATORS.get(
                type(node.op)
            )

            if operation is None:

                raise ValueError(
                    "Unsupported unary operator"
                )

            value = cls.evaluate_node(
                node.operand,
                depth + 1
            )

            return cls.validate_number(
                operation(value)
            )

        if isinstance(node, ast.BinOp):

            operation = cls.BINARY_OPERATORS.get(
                type(node.op)
            )

            if operation is None:

                raise ValueError(
                    "Unsupported arithmetic operator"
                )

            left = cls.evaluate_node(
                node.left,
                depth + 1
            )

            right = cls.evaluate_node(
                node.right,
                depth + 1
            )

            if isinstance(node.op, ast.Pow):

                if abs(right) > cls.MAX_EXPONENT:

                    raise ValueError(
                        "Exponent limit exceeded"
                    )

                # An integer-power lower bound avoids constructing an
                # intermediate known to exceed the allowed magnitude.
                if (type(left) is int and type(right) is int
                        and right > 0 and abs(left) > 1
                        and (abs(left).bit_length() - 1) * right
                            >= cls.MAX_MAGNITUDE.bit_length()):
                    raise ValueError("Numeric magnitude limit exceeded")

            try:

                result = operation(
                    left,
                    right
                )

            except ZeroDivisionError:

                raise ValueError(
                    "Division by zero"
                ) from None

            except OverflowError:

                raise ValueError(
                    "Arithmetic overflow"
                ) from None

            return cls.validate_number(result)

        raise ValueError(
            "Unsupported expression"
        )

    @classmethod
    def calculate(cls, expression):

        if not isinstance(expression, str):

            raise TypeError(
                "Expression must be text"
            )

        expression = expression.strip()

        if not expression:

            raise ValueError(
                "Expression cannot be empty"
            )

        if len(expression) > cls.MAX_EXPRESSION_LENGTH:

            raise ValueError(
                "Expression length limit exceeded"
            )

        if not re.fullmatch(
            r"[0-9eE+\-*/%.() \t]+",
            expression
        ):

            raise ValueError(
                "Invalid arithmetic characters"
            )

        try:

            tree = ast.parse(
                expression,
                mode="eval"
            )

        except (SyntaxError, RecursionError):

            raise ValueError(
                "Invalid arithmetic expression"
            ) from None

        if sum(
            1 for _ in ast.walk(tree)
        ) > cls.MAX_NODES:

            raise ValueError(
                "Expression complexity limit exceeded"
            )

        result = cls.evaluate_node(
            tree.body
        )

        if isinstance(result, int):

            return str(result)

        if result == 0:

            return "0"

        return format(result, ".15g")

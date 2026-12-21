import posixpath

from moxyshell.services.calculator import CalculatorEngine
from moxyshell.services.scientific_math import ScientificMathEngine


class UtilityCommands:

    DESCRIPTIONS = {
        "basename": "Extract the final path component",
        "dirname": "Extract the parent directory path",
        "which": "Inspect registered commands and aliases",
        "env": "Display virtual environment variables",
        "clear-history": "Clear session command history",
        "calc": "Evaluate arithmetic and scientific expressions"
    }

    def __init__(self, shell):

        self.shell = shell
        self.session = shell.session

    def register(self, registry):

        handlers = {
            "basename": self.basename,
            "dirname": self.dirname,
            "which": self.which,
            "env": self.env,
            "clear-history": self.clear_history,
            "calc": self.calc
        }

        for name, handler in handlers.items():

            registry.register(
                name,
                handler,
                self.DESCRIPTIONS[name]
            )

    @staticmethod
    def path_argument(args, command):

        if len(args) != 1 or not args[0]:

            raise ValueError(
                f"Usage: {command} <path>"
            )

        path = args[0]

        if "\x00" in path:

            raise ValueError(
                "Invalid virtual path"
            )

        return path.rstrip("/") or "/"

    def basename(self, args):

        path = self.path_argument(
            args,
            "basename"
        )

        if path == "/":
            return "/"

        return posixpath.basename(path)

    def dirname(self, args):

        path = self.path_argument(
            args,
            "dirname"
        )

        return posixpath.dirname(path) or "."

    def which(self, args):

        if len(args) != 1:

            raise ValueError(
                "Usage: which <command>"
            )

        name = args[0].lower()

        if self.shell.registry.exists(name):

            return f"Built-in command: {name}"

        if name in self.session.aliases:

            expansion = self.session.aliases[name]

            return f"Alias: {name} -> {expansion}"

        return f"Unknown command: {name}"

    def env(self, args):

        environment = self.session.environment

        if not args:

            return "\n".join(
                f"{name}={value}"
                for name, value in sorted(
                    environment.items()
                )
            )

        if len(args) != 1:

            raise ValueError(
                "Usage: env [variable]"
            )

        name = args[0]

        if name not in environment:

            raise ValueError(
                f"Unknown virtual variable: {name}"
            )

        return str(environment[name])


    @staticmethod
    def calc(args):

        args = list(args)

        if args == ["--help"]:

            return "\n".join([
                "MOXY MATH",
                "Scientific Mathematics Engine",
                "",
                "Usage:",
                "  calc <expression>",
                "  calc --scientific <expression>",
                "  calc --precision <digits> <expression>",
                "",
                "Scientific functions:",
                "  sqrt, abs, sin, cos, tan",
                "  log, ln, exp, pi, e",
                "",
                "Number theory and combinatorics:",
                "  factorial, gcd, lcm",
                "  comb, perm, isprime",
                "",
                "Statistics:",
                "  mean, median, variance, pvariance",
                "  stdev, pstdev, min, max, sum, count",
                "",
                "Precision: 16-200 significant digits",
                "Trigonometric mode: degrees",
                "External dependencies: None"
            ])

        scientific = False

        precision = (
            ScientificMathEngine.DEFAULT_PRECISION
        )

        options = set()

        while args:

            option = args[0]

            if option == "--":

                args.pop(0)
                break

            if option not in (
                "--scientific",
                "--precision"
            ):

                if (
                    option.startswith("--")
                    and option[2:3].isalpha()
                ):

                    raise ValueError(
                        f"Unknown calc option: {option}"
                    )

                break

            if option in options:

                raise ValueError(
                    f"Duplicate calc option: {option}"
                )

            options.add(option)

            args.pop(0)

            scientific = True

            if option == "--precision":

                if not args:

                    raise ValueError(
                        "Missing precision value"
                    )

                value = args.pop(0)

                if (
                    not value.isascii()
                    or not value.isdigit()
                    or len(value) > 3
                ):

                    raise ValueError(
                        "Precision must be an integer"
                    )

                precision = int(value)

                if not 16 <= precision <= 200:

                    raise ValueError(
                        "Precision must be between 16 and 200"
                    )

        if not args:

            raise ValueError(
                "Usage: calc [--scientific] "
                "[--precision digits] <expression>"
            )

        expression = " ".join(args)

        if scientific:

            return ScientificMathEngine.calculate(
                expression,
                precision=precision
            )

        return CalculatorEngine.calculate(
            expression
        )


    def clear_history(self, args):

        if not args:

            return (
                "This clears the current session's "
                "command history.\n"
                "Use: clear-history --yes"
            )

        if args != ["--yes"]:

            raise ValueError(
                "Usage: clear-history --yes"
            )

        count = len(
            self.session.get_history()
        )

        self.session.clear_history()

        return (
            f"[OK] Command history cleared: "
            f"{count} entries"
        )

import shlex

from dataclasses import dataclass


@dataclass(frozen=True)
class PipelinePlan:

    stages: tuple[str, ...]

    destination: str | None = None

    append: bool = False

    input_path: str | None = None

    @property
    def is_compound(self):

        return (
            len(self.stages) > 1
            or self.destination is not None
            or self.input_path is not None
        )


class PipelineParser:

    MAX_STAGES = 16

    MAX_LENGTH = 65536

    @staticmethod
    def _scan(source):

        segments = []

        operators = []

        buffer = []

        quote = None

        escaped = False

        index = 0

        while index < len(source):

            char = source[index]

            if escaped:

                buffer.append(char)

                escaped = False

                index += 1

                continue

            if char == "\\" and quote != "'":

                buffer.append(char)

                escaped = True

                index += 1

                continue

            if quote is not None:

                buffer.append(char)

                if char == quote:

                    quote = None

                index += 1

                continue

            if char in ("'", '"'):

                quote = char

                buffer.append(char)

                index += 1

                continue

            if char in ("|", ">", "<"):

                segments.append(
                    "".join(buffer).strip()
                )

                buffer.clear()

                operator = char

                if (
                    char == ">"
                    and index + 1 < len(source)
                    and source[index + 1] == ">"
                ):

                    operator = ">>"

                    index += 1

                operators.append(operator)

                index += 1

                continue

            buffer.append(char)

            index += 1

        if escaped:

            raise ValueError(
                "No escaped character"
            )

        if quote is not None:

            raise ValueError(
                "No closing quotation"
            )

        segments.append(
            "".join(buffer).strip()
        )

        return segments, operators

    @classmethod
    def parse(cls, source):

        if not isinstance(source, str):

            raise TypeError(
                "Pipeline input must be a string"
            )

        if len(source) > cls.MAX_LENGTH:

            raise ValueError(
                "Maximum command length exceeded"
            )

        if not source.strip():

            return PipelinePlan(())

        segments, operators = cls._scan(
            source
        )

        stages = []

        destination = None

        append = False

        if any(not item for item in segments):

            raise ValueError(
                "Empty pipeline stage or destination"
            )


        input_path = None

        if "<" in operators:

            if (
                operators.count("<") != 1
                or operators[0] != "<"
            ):

                raise ValueError(
                    "Input redirection must occur once "
                    "before the first pipe or output redirection"
                )

            targets = shlex.split(
                segments[1]
            )

            if (
                len(targets) != 1
                or not targets[0]
            ):

                raise ValueError(
                    "Input redirection requires one source file"
                )

            input_path = targets[0]

            segments = [
                segments[0]
            ] + segments[2:]

            operators = operators[1:]


        for index, operator in enumerate(operators):

            if operator == "|":

                stages.append(
                    segments[index]
                )

                continue

            if operator in (">", ">>"):

                if index != len(operators) - 1:

                    raise ValueError(
                        "Redirection must appear at the end"
                    )

                stages.append(
                    segments[index]
                )

                targets = shlex.split(
                    segments[index + 1]
                )

                if (
                    len(targets) != 1
                    or not targets[0]
                ):

                    raise ValueError(
                        "Redirection requires one destination"
                    )

                destination = targets[0]

                append = operator == ">>"

        if destination is None:

            stages.append(
                segments[-1]
            )

        if len(stages) > cls.MAX_STAGES:

            raise ValueError(
                "Maximum pipeline stages exceeded"
            )

        for stage in stages:

            tokens = shlex.split(stage)

            if not tokens or not tokens[0]:

                raise ValueError(
                    "Missing pipeline command"
                )

        return PipelinePlan(
            stages=tuple(stages),
            destination=destination,
            append=append,
            input_path=input_path
        )

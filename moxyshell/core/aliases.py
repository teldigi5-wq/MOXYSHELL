from moxyshell.core.parser import parse_command
from moxyshell.core.limits import validate_arguments


class AliasResolver:

    MAX_DEPTH = 16

    @classmethod
    def expand(cls, name, arguments, aliases):

        current_name = name
        current_arguments = list(arguments)

        validate_arguments(current_name, current_arguments)
        visited = set()

        for _ in range(cls.MAX_DEPTH):

            if current_name not in aliases:
                return current_name, current_arguments

            if current_name in visited:
                raise ValueError(
                    f"Circular alias detected: {current_name}"
                )

            visited.add(current_name)

            target, extra_arguments = parse_command(
                aliases[current_name]
            )

            if target is None:
                raise ValueError(
                    f"Invalid alias: {current_name}"
                )

            current_name = target

            current_arguments = (
                extra_arguments + current_arguments
            )
            validate_arguments(current_name, current_arguments)

        if current_name not in aliases:
            return current_name, current_arguments

        raise ValueError(
            "Maximum alias expansion depth exceeded"
        )

import shlex

from moxyshell.core.limits import validate_command, validate_arguments


def parse_command(raw_input: str):
    validate_command(raw_input)
    raw_input = raw_input.strip()

    if not raw_input:
        return None, []

    try:
        parts = shlex.split(raw_input)
    except ValueError as error:
        raise ValueError(f"Invalid syntax: {error}") from error

    if not parts:
        return None, []

    command = parts[0].lower()
    arguments = parts[1:]

    validate_arguments(command, arguments)
    return command, arguments
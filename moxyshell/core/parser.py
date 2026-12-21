import shlex


def parse_command(raw_input: str):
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

    return command, arguments
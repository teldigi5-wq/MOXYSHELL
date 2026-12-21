"""Shared budgets for command parsing and session-owned input data."""

MAX_COMMAND_LENGTH = 65_536
MAX_ARGUMENTS = 4_096
MAX_HISTORY_ENTRIES = 1_000
MAX_HISTORY_CHARS = 1_048_576
MAX_ALIASES = 1_000
MAX_ALIAS_CHARS = 1_048_576
MAX_VFS_DEPTH = 64
MAX_VFS_NODES = 10_000
MAX_VFS_BYTES = 16 * 1024 * 1024
MAX_DOWNLOAD_HISTORY = 1_000


def validate_command(source, *, max_length=MAX_COMMAND_LENGTH):
    if not isinstance(source, str):
        raise TypeError("Command input must be a string")
    if len(source) > max_length:
        raise ValueError("Maximum command length exceeded")


def validate_arguments(name, arguments):
    if len(arguments) > MAX_ARGUMENTS:
        raise ValueError("Maximum command arguments exceeded")
    # The expanded token payload (including separators), not shell quoting.
    length = len(name) + sum(len(arg) + 1 for arg in arguments)
    if length > MAX_COMMAND_LENGTH:
        raise ValueError("Maximum expanded command length exceeded")


def validate_alias_budget(aliases):
    if len(aliases) > MAX_ALIASES:
        raise ValueError("Too many aliases")
    if sum(len(name) + len(value) for name, value in aliases.items()) > MAX_ALIAS_CHARS:
        raise ValueError("Maximum alias storage exceeded")

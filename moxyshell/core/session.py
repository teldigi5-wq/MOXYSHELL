
from dataclasses import dataclass, field
from datetime import datetime, timezone
from time import monotonic

from moxyshell import __version__
from moxyshell.core import limits


@dataclass
class ShellSession:
    username: str = "guest"
    hostname: str = "moxy"
    current_directory: str = "/"
    theme: str = "ember"
    running: bool = True

    history: list[str] = field(default_factory=list)
    aliases: dict[str, str] = field(default_factory=dict)

    environment: dict[str, str] = field(
        default_factory=lambda: {
            "HOME": "/",
            "SHELL": "MOXYSHELL",
            "VERSION": __version__,
            "MODE": "VIRTUAL"
        }
    )

    started_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    _started_monotonic: float = field(
        default_factory=monotonic,
        repr=False
    )

    def add_history(self, command: str):
        limits.validate_command(command)
        command = command.strip()

        if not command:
            return

        self.history.append(command)
        # Retain the newest entries within both the count and text budgets.
        total = sum(map(len, self.history))
        while (
            len(self.history) > limits.MAX_HISTORY_ENTRIES
            or total > limits.MAX_HISTORY_CHARS
        ):
            total -= len(self.history.pop(0))

    def get_history(self):
        return self.history.copy()

    def clear_history(self):
        self.history.clear()

    def get_prompt(self):
        return (
            f"{self.username}@{self.hostname}:"
            f"{self.current_directory} $ "
        )

    def set_theme(self, theme: str):
        theme = theme.strip().lower()

        if not theme:
            raise ValueError("Theme cannot be empty")

        self.theme = theme

    def set_alias(self, name: str, command: str):
        name = name.strip().lower()
        command = command.strip()

        if not name or not command:
            raise ValueError("Invalid alias")

        if any(char.isspace() for char in name):
            raise ValueError("Alias cannot contain spaces")

        limits.validate_command(command)
        proposed = dict(self.aliases)
        proposed[name] = command
        limits.validate_alias_budget(proposed)
        self.aliases[name] = command

    def remove_alias(self, name: str):
        return self.aliases.pop(
            name.strip().lower(), None
        )

    def get_uptime(self):
        return max(0.0, monotonic() - self._started_monotonic)

    def stop(self):
        self.running = False

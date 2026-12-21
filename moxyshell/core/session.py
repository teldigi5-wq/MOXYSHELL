
from dataclasses import dataclass, field
from datetime import datetime, timezone
from time import monotonic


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
            "VERSION": "0.1.0",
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
        command = command.strip()

        if command:
            self.history.append(command)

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

        self.aliases[name] = command

    def remove_alias(self, name: str):
        return self.aliases.pop(
            name.strip().lower(), None
        )

    def get_uptime(self):
        return max(0.0, monotonic() - self._started_monotonic)

    def stop(self):
        self.running = False

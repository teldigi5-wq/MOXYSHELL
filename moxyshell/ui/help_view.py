from moxyshell.services.moxyai.knowledge import KnowledgeBase


COMMAND_GROUPS = (
    (
        "FILESYSTEM",
        (
            "ls", "cd", "pwd", "mkdir",
            "touch", "cat", "write", "append",
            "cp", "mv", "rm", "rmdir",
            "tree", "stat", "du"
        )
    ),
    (
        "SYSTEM",
        (
            "help", "clear", "history", "echo",
            "date", "time", "whoami", "uptime",
            "version", "theme", "alias",
            "unalias", "save", "load", "state", "exit"
        )
    ),
    (
        "TEXT PROCESSING",
        (
            "tee",
            "sort", "uniq", "cut", "rev",
            "grep", "find", "head", "tail", "wc"
        )
    ),
    (
        "DOWNLOADS",
        (
            "download", "downloads",
            "download-history", "download-info"
        )
    ),
    (
        "MOXYAI",
        (
            "moxyai", "moxyai-mode",
            "moxyai-history", "moxyai-reset",
            "moxyai-info"
        )
    ),
    (
        "UTILITIES",
        (
            "basename", "dirname", "which",
            "env", "clear-history", "calc"
        )
    ),
    (
        "LEARNING",
        ("tutorial",)
    ),
    (
        "WORKSPACE",
        (
            "mozkit",
        )
    )
)


class HelpRenderer:

    def __init__(self, registry):

        self.registry = registry
        self.knowledge = KnowledgeBase()

    def render(self):

        registered = set(
            self.registry.list_commands()
        )

        width = max(
            map(len, registered),
            default=12
        )

        lines = [
            f"Available commands: {len(registered)}",
            "=" * 40
        ]

        displayed = set()

        for group, commands in COMMAND_GROUPS:

            available = [
                name for name in commands
                if name in registered
                and name not in displayed
            ]

            if not available:
                continue

            lines.extend((
                "",
                f"{group} [{len(available)}]",
                "-" * 40
            ))

            for name in available:

                description = (
                    self.registry.get(name)["description"]
                )

                lines.append(
                    f"  {name:<{width}}  {description}"
                )

                displayed.add(name)

        remaining = sorted(
            registered - displayed
        )

        if remaining:

            lines.extend((
                "",
                f"OTHER [{len(remaining)}]",
                "-" * 40
            ))

            for name in remaining:

                description = (
                    self.registry.get(name)["description"]
                )

                lines.append(
                    f"  {name:<{width}}  {description}"
                )

        lines.extend((
            "",
            "Use 'help <command>' for detailed usage."
        ))

        return "\n".join(lines)

    def detail(self, name):

        name = name.strip().lower()

        if not self.registry.exists(name):

            return f"Unknown command: {name}"

        entry = self.knowledge.get_command(name)

        if entry is not None:
            return entry.render()

        command = self.registry.get(name)

        return (
            f"Command: {name}\n\n"
            f"{command['description']}"
        )

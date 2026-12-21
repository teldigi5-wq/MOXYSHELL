import re
import shlex

from moxyshell.core.parser import parse_command


class AliasCommands:

    def __init__(self, shell):

        self.shell = shell
        self.session = shell.session

    def register(self, registry):

        registry.register(
            "alias",
            self.alias,
            "Create or list command aliases"
        )

        registry.register(
            "unalias",
            self.unalias,
            "Remove a command alias"
        )

    def alias(self, args):

        if not args:

            if not self.session.aliases:
                return "No command aliases configured."

            lines = ["COMMAND ALIASES", ""]

            for name, command in sorted(
                self.session.aliases.items()
            ):

                lines.append(
                    f"  {name:<15} {command}"
                )

            return "\n".join(lines)

        if len(args) == 1:

            name = args[0].lower()

            if name not in self.session.aliases:
                return f"Unknown alias: {name}"

            return (
                f"{name} = {self.session.aliases[name]}"
            )

        name = args[0].lower()

        if not re.fullmatch(
            r"[a-z][a-z0-9_-]{0,39}",
            name
        ):
            raise ValueError("Invalid alias name")

        if self.shell.registry.exists(name):

            raise ValueError(
                f"Cannot replace built-in command: {name}"
            )

        expansion = (
            args[1]
            if len(args) == 2
            else shlex.join(args[1:])
        )

        target, _ = parse_command(expansion)

        if target is None:
            raise ValueError(
                "Alias expansion cannot be empty"
            )

        self.session.set_alias(name, expansion)

        return f"[OK] Alias created: {name} -> {expansion}"

    def unalias(self, args):

        if len(args) != 1:
            return "Usage: unalias <name>"

        name = args[0].lower()

        removed = self.session.remove_alias(name)

        if removed is None:
            return f"Unknown alias: {name}"

        return f"[OK] Alias removed: {name}"

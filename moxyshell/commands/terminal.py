
from moxyshell.ui.themes import ThemeManager
from moxyshell.ui.terminal import TerminalRenderer


class TerminalCommands:

    def __init__(self, shell):

        self.shell = shell
        self.renderer = TerminalRenderer()

    def register(self, registry):

        registry.register(
            "clear",
            self.clear,
            "Clear the terminal screen"
        )

        registry.register(
            "theme",
            self.theme,
            "List or select terminal color themes"
        )

    def clear(self, args):

        if args:
            return "Usage: clear"

        if not self.renderer.clear_screen():
            return "Screen clearing unavailable."

        return None

    def theme(self, args):

        if not args:

            current = self.shell.session.theme

            lines = [
                "MOXYSHELL TERMINAL THEMES",
                "",
                f"Current theme: {current}",
                ""
            ]

            for theme in ThemeManager.list_themes():

                marker = (
                    "*" if current == theme.name else " "
                )

                title = self.renderer.colorize(
                    theme.title,
                    theme.accent,
                    bold=True
                )

                lines.append(
                    f"{marker} {theme.name:<12} {title}"
                )

            lines.extend((
                "",
                "Usage: theme <name>"
            ))

            return "\n".join(lines)

        if len(args) != 1:
            return "Usage: theme <name>"

        selected = ThemeManager.get_theme(args[0])

        self.shell.session.set_theme(selected.name)

        return self.renderer.colorize(
            f"Theme selected: {selected.title}",
            selected.accent,
            bold=True
        )

import re

from moxyshell.core.parser import parse_command
from moxyshell.ui.themes import ThemeManager
from moxyshell.ui.safe_text import safe_terminal_text


class OutputRenderer:

    RAW_COMMANDS = frozenset({
        "cat",
        "echo"
    })

    GROUP_PATTERN = re.compile(
        r"^(FILESYSTEM|SYSTEM|DOWNLOADS|"
        r"MOXYAI|WORKSPACE|OTHER) \[\d+\]$"
    )

    def __init__(self, renderer):

        self.renderer = renderer

    def render(self, raw_command, result, theme):

        if result is None:
            return None

        if not isinstance(result, str):
            return result

        result = safe_terminal_text(result)

        palette = ThemeManager.get_theme(theme)

        try:
            command, args = parse_command(raw_command)

        except ValueError:
            command = None

        if command in self.RAW_COMMANDS:
            return result

        lines = []

        for part in result.splitlines(keepends=True):

            line = part.rstrip("\r\n")

            ending = part[len(line):]

            color, bold = self.classify(
                command,
                line,
                palette
            )

            if color is not None:

                line = self.renderer.colorize(
                    line,
                    color,
                    bold=bold
                )

            lines.append(line + ending)

        return "".join(lines)

    def classify(self, command, line, palette):

        stripped = line.strip()

        if not stripped:
            return None, False

        if stripped.startswith((
            "Error:",
            "[ERROR]",
            "Unknown command:",
            "Unknown MozKit action:"
        )):
            return palette.error, False

        if stripped.startswith((
            "[CANCELLED]",
            "[BLOCKED]",
            "[WARNING]",
            "Usage:",
            "Did you mean"
        )):
            return palette.warning, False

        if stripped.startswith((
            "[OK]",
            "[PASS]",
            "[COMPLETE]",
            "[READY]",
            "Directory created:",
            "File ready:",
            "File written:",
            "File updated:"
        )):
            return palette.success, False

        if command == "theme":
            for theme in ThemeManager.list_themes():
                if line in (f"* {theme.name:<12} {theme.title}",
                            f"  {theme.name:<12} {theme.title}",
                            f"Theme selected: {theme.title}"):
                    return theme.accent, True

        if command == "help":

            if self.GROUP_PATTERN.fullmatch(stripped):
                return palette.accent, True

            if stripped.startswith((
                "Available commands:",
                "Command:",
                "Syntax:",
                "Examples:"
            )):
                return palette.accent, True

        if command and command.startswith("moxyai"):

            if stripped.startswith((
                "MOXYAI [",
                "MOXYAI ",
                "Suggested commands:"
            )):
                return palette.accent, True

            if stripped == "Offline simulation":
                return palette.secondary, False

        if command == "mozkit":

            if stripped.startswith((
                "MOZKIT ",
                "PRESET:",
                "AVAILABLE WORKSPACE PRESETS"
            )):
                return palette.accent, True

        if stripped.startswith((
            "Copied:",
            "Moved:",
            "Removed:"
        )):
            return palette.success, False

        if stripped and set(stripped) <= {"-", "="}:
            return palette.secondary, False

        return None, False

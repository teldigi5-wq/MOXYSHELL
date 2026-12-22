
import os
import re
import sys
import shutil

from moxyshell.ui.themes import ThemeManager
from moxyshell.ui.safe_text import safe_terminal_text


class TerminalRenderer:

    RESET = "\033[0m"
    BOLD = "\033[1m"

    def __init__(self, stream=None):

        self.stream = stream

    @property
    def output(self):

        return (
            self.stream
            if self.stream is not None
            else sys.stdout
        )

    @property
    def color_supported(self):

        if not self.output.isatty():
            return False

        if "NO_COLOR" in os.environ:
            return False

        if os.environ.get("TERM") == "dumb":
            return False

        if os.name == "nt":

            return bool(
                os.environ.get("WT_SESSION")
                or os.environ.get("TERM_PROGRAM") == "vscode"
                or os.environ.get("ANSICON")
            )

        return True

    @staticmethod
    def rgb(hex_color):

        if not re.fullmatch(
            r"#[0-9A-Fa-f]{6}",
            hex_color
        ):
            raise ValueError("Invalid hexadecimal color")

        return tuple(
            int(hex_color[index:index + 2], 16)
            for index in (1, 3, 5)
        )

    def colorize(self, text, hex_color, bold=False):

        text = safe_terminal_text(text)

        red, green, blue = self.rgb(hex_color)

        if not self.color_supported:
            return text

        color = f"\033[38;2;{red};{green};{blue}m"

        prefix = self.BOLD if bold else ""

        return prefix + color + text + self.RESET

    def terminal_width(self):

        return shutil.get_terminal_size(
            fallback=(80, 24)
        ).columns

    def divider(self, theme="default"):

        palette = ThemeManager.get_theme(theme)

        width = max(
            1,
            min(self.terminal_width() - 1, 72)
        )

        return self.colorize(
            "-" * width,
            palette.secondary
        )

    def clear_screen(self):

        if not self.output.isatty():
            return False

        if os.name == "nt" and not (
            os.environ.get("WT_SESSION")
            or os.environ.get("TERM_PROGRAM") == "vscode"
            or os.environ.get("ANSICON")
        ):
            return os.system("cls") == 0

        if os.environ.get("TERM") == "dumb":
            return False

        self.output.write("\033[2J\033[H")
        self.output.flush()

        return True

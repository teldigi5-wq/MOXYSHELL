import sys
import shutil

from moxyshell.ui.terminal import TerminalRenderer
from moxyshell.ui.safe_text import safe_terminal_text
from moxyshell.ui.themes import ThemeManager

from math import ceil, isfinite


class ProgressRenderer:

    def __init__(
        self,
        width=30,
        stream=None,
        terminal_width=None,
        theme_provider=None
    ):
        if (
            isinstance(width, bool)
            or not isinstance(width, int)
            or not 10 <= width <= 80
        ):
            raise ValueError(
                "Progress width must be between 10 and 80"
            )

        if terminal_width is not None:
            if (
                isinstance(terminal_width, bool)
                or not isinstance(terminal_width, int)
                or terminal_width < 2
            ):
                raise ValueError(
                    "Terminal width must be at least 2"
                )

        self.width = width
        self.stream = (
            sys.stdout if stream is None else stream
        )

        self.terminal_width = terminal_width
        self.theme_provider = theme_provider
        self.terminal_renderer = TerminalRenderer(
            stream=self.stream
        )
        self._last_length = 0
        self._last_reported_percent = -10

    def is_interactive(self):
        return bool(
            getattr(
                self.stream,
                "isatty",
                lambda: False
            )()
        )

    def get_terminal_width(self):
        if self.terminal_width is not None:
            return self.terminal_width

        return max(
            2,
            shutil.get_terminal_size(
                fallback=(100, 24)
            ).columns
        )

    def build_bar(self, percentage, width=None):
        width = self.width if width is None else width

        if (
            isinstance(width, bool)
            or not isinstance(width, int)
            or width < 1
        ):
            raise ValueError("Invalid progress bar width")

        percentage = float(percentage)

        if not isfinite(percentage):
            raise ValueError("Percentage must be finite")

        percentage = max(
            0.0,
            min(100.0, percentage)
        )

        filled = int(width * percentage / 100)

        if percentage >= 100:
            return "=" * width

        return (
            "=" * filled
            + ">"
            + "." * (width - filled - 1)
        )

    def format_eta(self, seconds):
        seconds = max(0, ceil(seconds))

        if seconds < 60:
            return f"{seconds}s"

        minutes, seconds = divmod(seconds, 60)

        if minutes < 60:
            return f"{minutes}m {seconds:02d}s"

        hours, minutes = divmod(minutes, 60)

        return (
            f"{hours}h {minutes:02d}m "
            f"{seconds:02d}s"
        )

    def format_progress(self, progress):
        bar = self.build_bar(
            progress.percentage
        )

        return (
            f"[{bar}] "
            f"{progress.percentage:6.2f}% | "
            f"{progress.downloaded_mb:.2f}/"
            f"{progress.total_mb:.2f} MB | "
            f"{progress.speed_mbps:.2f} MB/s | "
            f"ETA {self.format_eta(progress.eta_seconds)}"
        )

    def format_adaptive(self, progress):
        available = self.get_terminal_width() - 1

        percentage = progress.percentage
        eta = self.format_eta(progress.eta_seconds)

        full = self.format_progress(progress)

        if len(full) <= available:
            return full

        suffixes = [
            (
                f" {percentage:.2f}% | "
                f"{progress.downloaded_mb:.2f}/"
                f"{progress.total_mb:.2f} MB | "
                f"{progress.speed_mbps:.2f} MB/s | "
                f"ETA {eta}"
            ),
            (
                f" {percentage:.1f}% | "
                f"{progress.speed_mbps:.1f} MB/s | "
                f"ETA {eta}"
            ),
            f" {percentage:.1f}% | ETA {eta}",
            f" {percentage:.1f}%",
        ]

        for suffix in suffixes:
            bar_width = min(
                self.width,
                available - len(suffix) - 2
            )

            if bar_width >= 5:
                bar = self.build_bar(
                    percentage,
                    width=bar_width
                )

                return f"[{bar}]{suffix}"

        for candidate in (
            f"{percentage:.1f}% | ETA {eta}",
            f"{percentage:.1f}%",
            f"{percentage:.0f}%",
            f"{percentage:.0f}",
            "*"
        ):
            if len(candidate) <= available:
                return candidate

        return ""


    def get_palette(self):

        if self.theme_provider is None:
            return None

        if not self.terminal_renderer.color_supported:
            return None

        return ThemeManager.get_theme(
            self.theme_provider()
        )

    def style_status(self, message, role):

        palette = self.get_palette()

        if palette is None:
            return message

        color = getattr(palette, role)

        return self.terminal_renderer.colorize(
            message,
            color,
            bold=True
        )

    def style_progress(self, line):

        palette = self.get_palette()

        if palette is None:
            return line

        if not line.startswith("[") or "]" not in line:

            return self.terminal_renderer.colorize(
                line,
                palette.accent
            )

        bar, separator, details = line.partition("]")

        bar = bar[1:]

        encoding = (
            getattr(self.stream, "encoding", None)
            or "utf-8"
        )

        use_blocks = True

        try:
            "\u2588\u2593\u2591".encode(encoding)

        except (UnicodeError, LookupError):
            use_blocks = False

        characters = {
            "=": "\u2588",
            ">": "\u2593",
            ".": "\u2591"
        }

        parts = []

        for character in bar:

            display = (
                characters.get(character, character)
                if use_blocks
                else character
            )

            color = (
                palette.secondary
                if character == "."
                else palette.accent
            )

            parts.append(
                self.terminal_renderer.colorize(
                    display,
                    color
                )
            )

        return (
            "".join((
                "[",
                *parts,
                separator
            ))
            + self.terminal_renderer.colorize(
                details,
                palette.foreground
            )
        )

    def start(self, filename, total_mb):
        self._last_length = 0
        self._last_reported_percent = -10

        self.stream.write(
            "\n" + self.style_status(
                "[SIM] Initializing virtual transfer",
                "accent"
            ) + "\n"
            f"Package : {safe_terminal_text(filename, single_line=True)}\n"
            f"Size    : {total_mb:.2f} MB\n"
            "Source  : Virtual repository\n"
            "Mode    : Offline simulation\n"
            "Press Ctrl+C to cancel.\n\n"
        )

        self.stream.flush()

    def render(self, progress):
        if not self.is_interactive():
            percent = int(progress.percentage)

            if (
                percent >= self._last_reported_percent + 10
                or percent == 100
            ):
                self.stream.write(
                    self.format_progress(progress) + "\n"
                )

                self.stream.flush()
                self._last_reported_percent = percent

            return

        line = self.format_adaptive(progress)

        available = self.get_terminal_width() - 1

        padding = " " * max(
            0,
            min(self._last_length, available)
            - len(line)
        )

        self.stream.write(
            "\r" + self.style_progress(line) + padding
        )

        self.stream.flush()
        self._last_length = len(line)

    def finish(self, result):
        self.stream.write("\n\n")

        if result.completed:
            self.stream.write(
                self.style_status(
                    "[COMPLETE] Transfer successful",
                    "success"
                ) + "\n"
            )

        elif result.cancelled:
            self.stream.write(
                self.style_status(
                    "[CANCELLED] Transfer interrupted",
                    "warning"
                ) + "\n"
            )

        else:
            self.stream.write(
                f"[STATUS] {safe_terminal_text(result.status, single_line=True)}\n"
            )

        self.stream.write(
            f"Package     : {safe_terminal_text(result.filename, single_line=True)}\n"
            f"Transferred : "
            f"{result.downloaded_mb:.2f}/"
            f"{result.total_mb:.2f} MB\n"
            f"Duration    : "
            f"{result.elapsed_seconds:.2f}s\n"
            f"Avg. speed  : "
            f"{result.average_speed:.2f} MB/s\n"
        )

        self.stream.flush()

        self._last_length = 0
        self._last_reported_percent = -10

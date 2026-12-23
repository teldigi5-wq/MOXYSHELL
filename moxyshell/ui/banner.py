
import os
from textwrap import wrap

from moxyshell import __version__
from moxyshell.services.system_info import HostInfo

from moxyshell.ui.themes import ThemeManager
from moxyshell.ui.safe_text import safe_terminal_text
from moxyshell.ui.foxmark import render_fox


class StartupBanner:

    @staticmethod
    def render(renderer, session, command_count, *, native_shell=None):
        return StartupBanner._render(renderer, session.theme, session.environment["VERSION"],
                                     command_count, native_shell=native_shell)

    @staticmethod
    def render_native(renderer, shell, *, compact=False):
        if not compact:
            return StartupBanner._render(renderer, "ember", __version__, None, native_shell=shell)
        width = max(1, min(renderer.terminal_width() - 1, 72))
        lines = (f"MOXYSHELL {__version__} | {shell} | Native / Real system",
                 "Commands can change or delete real files. Type exit to leave.")
        return "\n".join(line for text in lines for line in wrap(
            safe_terminal_text(text, single_line=True), width=width))

    @staticmethod
    def _render(renderer, theme, version, command_count, *, native_shell=None):

        palette = ThemeManager.get_theme(theme)

        width = max(
            1,
            min(renderer.terminal_width() - 1, 72)
        )

        lines = []

        def add(text, color, bold=False):

            for line in wrap(
                safe_terminal_text(text, single_line=True),
                width=width
            ):
                lines.append(
                    renderer.colorize(
                        line,
                        color,
                        bold=bold
                    )
                )

        lines.append(
            renderer.divider(theme)
        )


        if width >= 57 and renderer.color_supported:

            fox = render_fox(columns=28)


            glyph_o = (
                " ##### ",
                "##   ##",
                "##   ##",
                "##   ##",
                "##   ##",
                "##   ##",
                "##   ##",
                "##   ##",
                " ##### "
            )

            glyph_x = (
                "##   ##",
                "##   ##",
                " ## ## ",
                "  ###  ",
                "   #   ",
                "  ###  ",
                " ## ## ",
                "##   ##",
                "##   ##"
            )

            glyph_y = (
                "##   ##",
                "##   ##",
                " ## ## ",
                "  ###  ",
                "  ###  ",
                "  ###  ",
                "  ###  ",
                "  ###  ",
                "  ###  "
            )

            letters = tuple(
                ("  ".join(row)).replace("#", "\u2588")
                for row in zip(glyph_o, glyph_x, glyph_y)
            )

            start_row = max(
                0, (len(fox) - 11) // 2
            )

            for index, row in enumerate(fox):

                offset = index - start_row

                if 0 <= offset < len(letters):

                    text = renderer.colorize(
                        letters[offset],
                        palette.foreground,
                        bold=True
                    )

                elif offset == 10:

                    text = renderer.colorize(
                        "S H E L L".center(25),
                        palette.accent,
                        bold=True
                    )

                else:
                    text = ""

                lines.append(row + "   " + text)

        else:

            add(
                "MOXYSHELL",
                palette.accent,
                bold=True
            )

        add(
            "Explore. Execute. Evolve.",
            palette.secondary
        )

        lines.append(
            renderer.divider(theme)
        )

        add(
            f"Version   : {version}",
            palette.foreground
        )

        if native_shell is None:
            add(
                f"Commands  : {command_count} available",
                palette.foreground
            )
        else:
            add(f"Shell     : {native_shell}", palette.foreground)

        add(
            f"Theme     : {palette.title}",
            palette.foreground
        )

        add(
            "Mode      : Virtual / Offline" if native_shell is None
            else "Mode      : Native / Real system",
            palette.foreground
        )

        if os.environ.get("MOXYSHELL_HIDE_HOST_INFO") != "1":

            lines.append("")

            for label, value in HostInfo.detect().rows():
                add(f"{label:<10}: {value}", palette.foreground)

            capability = (
                "Truecolor" if renderer.color_supported else "Plain text"
            )
            add(
                f"Terminal  : {capability}",
                palette.foreground
            )

        lines.append("")

        if native_shell is not None:
            add("AI        : moxyshell ai (opt-in, text only)", palette.success)
            lines.append(renderer.divider(theme))
            add("Real system: commands can change or delete real files.", palette.secondary, bold=True)
            add("Runs with your current user permissions. Type exit to leave.", palette.secondary)
        else:
            add(
                "MoxyAI    : Local simulation ready",
                palette.success
            )

            add(
                "MozKit    : Workspace presets ready",
                palette.success
            )

            lines.append(
                renderer.divider(theme)
            )

            add(
                "Type 'help' to discover commands.",
                palette.secondary
            )

            add(
                "Type 'theme' to explore color themes.",
                palette.secondary
            )

        lines.append("")

        return "\n".join(lines)


def render_prompt(renderer, session):

    palette = ThemeManager.get_theme(
        session.theme
    )

    identity = renderer.colorize(
        safe_terminal_text(f"{session.username}@{session.hostname}", single_line=True),
        palette.accent,
        bold=True
    )

    directory = renderer.colorize(
        safe_terminal_text(session.current_directory, single_line=True),
        palette.secondary
    )

    symbol = renderer.colorize(
        "$",
        palette.foreground,
        bold=True
    )

    return f"{identity}:{directory} {symbol} "

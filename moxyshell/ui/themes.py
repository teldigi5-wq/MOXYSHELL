
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class TerminalTheme:

    name: str
    title: str
    accent: str
    secondary: str
    foreground: str
    success: str
    warning: str
    error: str


THEMES = MappingProxyType({

    "default": TerminalTheme(
        "default",
        "Classic",
        "#D1D5DB",
        "#9CA3AF",
        "#F3F4F6",
        "#4ADE80",
        "#FBBF24",
        "#F87171"
    ),

    "ember": TerminalTheme(
        "ember",
        "Ember",
        "#FF8C42",
        "#F7C86E",
        "#F1F1F3",
        "#4ADE80",
        "#FBBF24",
        "#FB7185"
    ),

    "midnight": TerminalTheme(
        "midnight",
        "Midnight",
        "#818CF8",
        "#38BDF8",
        "#E2E8F0",
        "#34D399",
        "#FBBF24",
        "#F87171"
    ),

    "arctic": TerminalTheme(
        "arctic",
        "Arctic",
        "#67E8F9",
        "#BAE6FD",
        "#F0F9FF",
        "#6EE7B7",
        "#FCD34D",
        "#FDA4AF"
    ),

    "forest": TerminalTheme(
        "forest",
        "Forest",
        "#4ADE80",
        "#A7F3D0",
        "#ECFDF5",
        "#86EFAC",
        "#FDE047",
        "#FCA5A5"
    ),

    "violet": TerminalTheme(
        "violet",
        "Violet",
        "#C084FC",
        "#F0ABFC",
        "#FAF5FF",
        "#86EFAC",
        "#FCD34D",
        "#FDA4AF"
    )

})


class ThemeManager:

    @staticmethod
    def list_themes():

        return tuple(THEMES.values())

    @staticmethod
    def get_theme(name):

        if not isinstance(name, str):
            raise TypeError("Theme name must be a string")

        normalized = name.strip().lower()

        if normalized not in THEMES:
            raise ValueError(f"Unknown theme: {name}")

        return THEMES[normalized]

    @staticmethod
    def exists(name):

        return (
            isinstance(name, str)
            and name.strip().lower() in THEMES
        )

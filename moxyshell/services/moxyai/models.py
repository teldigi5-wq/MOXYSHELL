from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from math import isfinite

from moxyshell import __version__


def utc_now():
    return datetime.now(timezone.utc)


class Intent(str, Enum):

    GREETING = "greeting"
    FAREWELL = "farewell"
    HELP = "help"
    COMMAND_HELP = "command_help"
    FILESYSTEM = "filesystem"
    DOWNLOAD = "download"
    SYSTEM_STATUS = "system_status"
    SECURITY = "security"
    PROGRAMMING = "programming"
    MOZILLA = "mozilla"
    MOZKIT = "mozkit"
    IDENTITY = "identity"
    PERSONALITY = "personality"
    MEMORY = "memory"
    MOTIVATION = "motivation"
    JOKE = "joke"
    THANKS = "thanks"
    UNKNOWN = "unknown"


class Personality(str, Enum):

    MOXY = "moxy"
    ARCHITECT = "architect"
    SENTINEL = "sentinel"
    EXPLORER = "explorer"
    NOVA = "nova"


@dataclass(frozen=True)
class MoxyRequest:

    text: str

    timestamp: datetime = field(
        default_factory=utc_now
    )

    def __post_init__(self):

        if not isinstance(self.text, str):
            raise TypeError(
                "Request text must be a string"
            )

        cleaned = self.text.strip()

        if not cleaned:
            raise ValueError(
                "Request cannot be empty"
            )

        if len(cleaned) > 1000:
            raise ValueError(
                "Request exceeds 1000 characters"
            )

        if any(ord(char) < 32 or ord(char) == 127
               for char in cleaned):
            raise ValueError(
                "Invalid control character"
            )

        object.__setattr__(
            self,
            "text",
            cleaned
        )

    @property
    def normalized(self):
        return " ".join(
            self.text.lower().split()
        )


@dataclass(frozen=True)
class IntentMatch:

    intent: Intent

    confidence: float = 0.0

    keywords: tuple[str, ...] = ()

    target: str | None = None

    def __post_init__(self):

        if not isinstance(self.intent, Intent):
            raise TypeError(
                "Invalid intent type"
            )

        if (
            isinstance(self.confidence, bool)
            or not isinstance(
                self.confidence, (int, float)
            )
            or not isfinite(self.confidence)
            or not 0.0 <= self.confidence <= 1.0
        ):
            raise ValueError(
                "Confidence must be between 0 and 1"
            )

        if not isinstance(self.keywords, tuple):
            raise TypeError(
                "Keywords must be a tuple"
            )

        if not all(
            isinstance(word, str)
            for word in self.keywords
        ):
            raise TypeError(
                "Keywords must contain strings"
            )

        if (
            self.target is not None
            and not isinstance(self.target, str)
        ):
            raise TypeError(
                "Target must be a string"
            )


@dataclass(frozen=True)
class MoxyContext:

    username: str = "guest"

    hostname: str = "moxy"

    current_directory: str = "/"

    theme: str = "ember"

    shell_version: str = __version__

    available_commands: tuple[str, ...] = ()

    recent_commands: tuple[str, ...] = ()

    file_count: int = 0

    directory_count: int = 0

    completed_downloads: int = 0

    cancelled_downloads: int = 0

    uptime_seconds: float = 0.0

    @property
    def command_count(self):
        return len(self.available_commands)

    @property
    def total_downloads(self):
        return (
            self.completed_downloads
            + self.cancelled_downloads
        )


@dataclass(frozen=True)
class MoxyResponse:

    text: str

    intent: Intent = Intent.UNKNOWN

    personality: Personality = Personality.MOXY

    confidence: float = 0.0

    suggestions: tuple[str, ...] = ()

    timestamp: datetime = field(
        default_factory=utc_now
    )

    def __post_init__(self):

        if not isinstance(self.text, str):
            raise TypeError(
                "Response text must be a string"
            )

        if not self.text.strip():
            raise ValueError(
                "Response cannot be empty"
            )

        if not isinstance(self.intent, Intent):
            raise TypeError(
                "Invalid response intent"
            )

        if not isinstance(
            self.personality,
            Personality
        ):
            raise TypeError(
                "Invalid personality"
            )

        if (
            isinstance(self.confidence, bool)
            or not isinstance(
                self.confidence, (int, float)
            )
            or not isfinite(self.confidence)
            or not 0.0 <= self.confidence <= 1.0
        ):
            raise ValueError(
                "Confidence must be between 0 and 1"
            )

        if not isinstance(
            self.suggestions, tuple
        ):
            raise TypeError(
                "Suggestions must be a tuple"
            )

        if not all(
            isinstance(item, str)
            for item in self.suggestions
        ):
            raise TypeError(
                "Suggestions must contain strings"
            )

    @property
    def has_suggestions(self):
        return bool(self.suggestions)

    @property
    def simulated(self):
        return True


@dataclass(frozen=True)
class ConversationTurn:

    request: MoxyRequest

    response: MoxyResponse

    timestamp: datetime = field(
        default_factory=utc_now
    )

    def __post_init__(self):

        if not isinstance(
            self.request, MoxyRequest
        ):
            raise TypeError(
                "Invalid conversation request"
            )

        if not isinstance(
            self.response, MoxyResponse
        ):
            raise TypeError(
                "Invalid conversation response"
            )

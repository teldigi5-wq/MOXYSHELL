import re

from moxyshell.services.moxyai.models import (
    Intent,
    IntentMatch,
    MoxyRequest,
)


class IntentRecognizer:

    RULES = {
        Intent.GREETING: (
            "hello", "hi", "hey",
            "good morning", "good evening"
        ),

        Intent.FAREWELL: (
            "goodbye", "bye", "see you",
            "good night"
        ),

        Intent.HELP: (
            "help", "assist me",
            "what can you do",
            "available commands"
        ),

        Intent.FILESYSTEM: (
            "create a file", "create a directory",
            "file system", "filesystem",
            "file", "files", "directory",
            "folder", "folders"
        ),

        Intent.DOWNLOAD: (
            "download", "downloads",
            "transfer", "package",
            "download history"
        ),

        Intent.SYSTEM_STATUS: (
            "system status", "shell status",
            "system information", "uptime",
            "workspace status",
            "how many commands",
            "current directory"
        ),

        Intent.SECURITY: (
            "security", "password",
            "encryption", "privacy",
            "vulnerability", "secure",
            "authentication"
        ),

        Intent.PROGRAMMING: (
            "programming", "coding",
            "python", "javascript",
            "algorithm", "debug",
            "software development"
        ),

        Intent.MOZILLA: (
            "mozilla", "firefox",
            "open web", "open source"
        ),

        Intent.MOZKIT: (
            "mozkit", "moz kit"
        ),

        Intent.IDENTITY: (
            "who are you", "what are you",
            "your name", "introduce yourself",
            "are you real", "are you an ai"
        ),

        Intent.PERSONALITY: (
            "personality", "assistant mode",
            "change mode", "switch mode",
            "change personality"
        ),

        Intent.MEMORY: (
            "remember", "memory",
            "conversation history",
            "previous question",
            "what did i ask"
        ),

        Intent.MOTIVATION: (
            "motivate me", "motivation",
            "inspire me", "give up",
            "keep going", "encourage me"
        ),

        Intent.JOKE: (
            "joke", "make me laugh",
            "something funny"
        ),

        Intent.THANKS: (
            "thanks", "thank you",
            "much appreciated"
        ),
    }

    DEFAULT_COMMANDS = (
        "ls", "mkdir", "touch", "cat",
        "cd", "pwd", "write", "append",
        "rm", "rmdir", "cp", "mv",
        "tree", "stat", "du", "echo",
        "help", "history", "exit",
        "whoami", "date", "time",
        "uptime", "version",
        "download", "downloads",
        "download-history", "download-info"
    )

    HELP_PATTERNS = (
        r"\bhow (?:do|can|should) i use\s+",
        r"\bhow to use\s+",
        r"\bhow does\s+",
        r"\bexplain\s+",
        r"\bhelp with\s+",
        r"\busage of\s+",
        r"\bsyntax of\s+",
        r"\bwhat does\s+",
        r"\bwhat is the\s+",
    )

    def __init__(self, commands=None):

        if commands is None:
            commands = self.DEFAULT_COMMANDS

        self.commands = tuple(
            sorted(
                {
                    command.lower().strip()
                    for command in commands
                    if isinstance(command, str)
                    and command.strip()
                },
                key=lambda item: (-len(item), item)
            )
        )

    @staticmethod
    def contains_phrase(text, phrase):

        pattern = (
            r"(?<![\w-])"
            + re.escape(phrase)
            + r"(?![\w-])"
        )

        return re.search(pattern, text) is not None

    def detect_command(self, text):

        for command in self.commands:

            escaped = re.escape(command)

            for prefix in self.HELP_PATTERNS:

                pattern = (
                    prefix
                    + escaped
                    + r"(?![\w-])"
                )

                if re.search(pattern, text):
                    return command

            pattern = (
                r"(?<![\w-])"
                + escaped
                + r"\s+command\b"
            )

            if re.search(pattern, text):
                return command

        return None

    def recognize(self, request):

        if isinstance(request, str):
            request = MoxyRequest(request)

        if not isinstance(request, MoxyRequest):
            raise TypeError(
                "Expected a string or MoxyRequest"
            )

        text = request.normalized

        target = self.detect_command(text)

        if target is not None:
            return IntentMatch(
                intent=Intent.COMMAND_HELP,
                confidence=0.95,
                keywords=(target,),
                target=target
            )

        candidates = []

        for intent, phrases in self.RULES.items():

            matches = tuple(
                phrase
                for phrase in phrases
                if self.contains_phrase(
                    text, phrase
                )
            )

            if not matches:
                continue

            longest = max(
                len(phrase.split())
                for phrase in matches
            )

            score = (
                longest * 3
                + min(len(matches), 3)
            )

            candidates.append(
                (score, intent, matches)
            )

        if not candidates:
            return IntentMatch(
                intent=Intent.UNKNOWN,
                confidence=0.0
            )

        # Prefer substantive requests over social
        # phrases when both are present.

        social = {
            Intent.GREETING,
            Intent.FAREWELL,
            Intent.THANKS
        }

        substantive = [
            item for item in candidates
            if item[1] not in social
        ]

        if substantive:
            candidates = substantive

        score, intent, matches = max(
            candidates,
            key=lambda item: item[0]
        )

        confidence = min(
            0.95,
            0.45 + score * 0.05
        )

        return IntentMatch(
            intent=intent,
            confidence=round(confidence, 2),
            keywords=matches
        )

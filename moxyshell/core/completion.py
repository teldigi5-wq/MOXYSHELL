import shlex

from dataclasses import dataclass
from os.path import commonprefix


@dataclass(frozen=True)
class CompletionResult:

    text: str
    candidates: tuple[str, ...]


class CompletionEngine:

    PATH_COMMANDS = frozenset({
        "ls", "cd", "cat", "touch",
        "mkdir", "rmdir", "rm",
        "cp", "mv", "write", "append",
        "stat", "tree", "du",
        "find", "head", "tail", "wc",
        "sort", "uniq", "cut", "rev", "tee",
        "basename", "dirname"
    })

    DIRECTORY_COMMANDS = frozenset({
        "cd", "mkdir", "rmdir"
    })

    def __init__(self, shell):

        self.shell = shell

    @staticmethod
    def split_fragment(text):

        start = 0
        quote = None
        escaped = False

        for index, char in enumerate(text):

            if escaped:
                escaped = False
                continue

            if char == "\\" and quote != "'":
                escaped = True
                continue

            if quote is not None:

                if char == quote:
                    quote = None

                continue

            if char in ("'", '"'):
                quote = char
                continue

            if char.isspace():
                start = index + 1

        fragment = text[start:]

        if escaped:
            raise ValueError(
                "Incomplete escape sequence"
            )

        if quote is not None:
            fragment += quote

        tokens = shlex.split(fragment)

        value = tokens[0] if tokens else ""

        return text[:start], value

    def command_candidates(self, prefix):

        names = set(
            self.shell.registry.list_commands()
        )

        names.update(
            self.shell.session.aliases
        )

        return tuple(
            name
            for name in sorted(names)
            if name.startswith(prefix.lower())
        )

    def path_candidates(
        self, fragment, directories_only=False
    ):

        fs = self.shell.fs
        cwd = self.shell.session.current_directory

        if fragment == "~":
            return ("~/",)

        parent, separator, prefix = (
            fragment.rpartition("/")
        )

        lead = parent + separator

        directory = lead or "."

        try:

            names = fs.list_directory(
                directory,
                cwd
            )

        except (OSError, ValueError):
            return ()

        candidates = []

        for name in names:

            if not name.startswith(prefix):
                continue

            path = lead + name

            is_directory = fs.is_directory(
                path,
                cwd
            )

            if directories_only and not is_directory:
                continue

            if is_directory:
                path += "/"

            candidates.append(path)

        return tuple(sorted(candidates))

    def complete(self, text):

        try:

            before, fragment = self.split_fragment(
                text
            )

            words = shlex.split(before)

        except ValueError:
            return CompletionResult(text, ())

        if not words:

            candidates = self.command_candidates(
                fragment
            )

        elif words[0].lower() in self.PATH_COMMANDS:

            candidates = self.path_candidates(
                fragment,
                directories_only=(
                    words[0].lower()
                    in self.DIRECTORY_COMMANDS
                )
            )

        else:

            return CompletionResult(text, ())

        if not candidates:
            return CompletionResult(text, ())

        if len(candidates) == 1:

            selected = candidates[0]

            completed = (
                before + shlex.quote(selected)
            )

            if not selected.endswith("/"):
                completed += " "

            return CompletionResult(
                completed,
                candidates
            )

        shared = commonprefix(candidates)

        if len(shared) > len(fragment):

            completed = (
                before + shlex.quote(shared)
            )

        else:
            completed = text

        return CompletionResult(
            completed,
            candidates
        )

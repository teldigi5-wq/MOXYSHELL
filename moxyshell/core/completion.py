import shlex

from dataclasses import dataclass
from os.path import commonprefix

from moxyshell.core.aliases import AliasResolver
from moxyshell.core.pipeline import PipelineParser
from moxyshell.core.limits import validate_command
from moxyshell.services.text import TextEngine
from moxyshell.ui.themes import ThemeManager


@dataclass(frozen=True)
class CompletionResult:

    text: str
    candidates: tuple[str, ...]


class CompletionEngine:

    SINGLE_PATH_COMMANDS = frozenset({
        "ls", "cd", "cat", "touch", "mkdir", "rmdir", "rm",
        "write", "append", "stat", "tree", "du", "basename", "dirname"
    })
    DIRECTORY_COMMANDS = frozenset({"ls", "cd", "mkdir", "rmdir"})
    FILE_FLAGS = {"mkdir": "-p", "rm": "-r", "cp": "-r"}
    STREAM_FLAGS = {
        "grep": ("-i", "-n", "-v"), "head": ("-n",), "tail": ("-n",),
        "wc": ("-l", "-w", "-c"), "sort": ("-r", "-u"),
        "uniq": ("-c",), "cut": ("-d", "-f"), "rev": (), "tee": ("-a",),
    }
    VALUE_FLAGS = {"head": {"-n"}, "tail": {"-n"}, "cut": {"-d", "-f"}}
    REPEAT_FLAGS = frozenset({"grep", "sort", "uniq", "cut"})
    END_OF_OPTIONS = frozenset({"grep", "sort", "uniq", "cut", "rev", "tee"})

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

            if char in " \t\r\n|<>":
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

    @staticmethod
    def matching(names, fragment, *, ignore_case=False):
        prefix = fragment.lower() if ignore_case else fragment
        return tuple(sorted(name for name in names if name.startswith(prefix)))

    def stream_candidates(self, command, args, fragment, piped):
        # Mirror the leading-option grammar of TextEngine: never complete
        # a count, delimiter, field specification or grep pattern as a path.
        allowed = self.STREAM_FLAGS[command]
        seen = set()
        remaining = list(args)
        options_open = True
        option_values = self.VALUE_FLAGS.get(command, ())
        while remaining and remaining[0].startswith("-"):
            flag = remaining.pop(0)
            if flag == "--" and command in self.END_OF_OPTIONS:
                options_open = False
                break
            if flag not in allowed:
                return ()
            seen.add(flag)
            if flag in option_values:
                if not remaining:
                    return ()
                remaining.pop(0)
            if command not in self.REPEAT_FLAGS:
                options_open = command == "tee"
                if command == "tee" and remaining[:1] == ["--"]:
                    remaining.pop(0)
                    options_open = False
                break

        if options_open and not remaining and fragment.startswith("-"):
            choices = set(allowed) - seen
            if command == "tee" and seen:
                choices.clear()
            if command in self.END_OF_OPTIONS:
                choices.add("--")
            return self.matching(choices, fragment)

        if command == "cut" and not {"-d", "-f"} <= seen:
            return ()
        required_position = 1 if command == "grep" else 0
        if len(remaining) != required_position:
            return ()
        if piped and command != "tee":
            return ()
        return self.path_candidates(fragment)

    def argument_candidates(self, command, args, fragment, piped):
        if command in self.STREAM_FLAGS:
            return self.stream_candidates(command, args, fragment, piped)
        if piped:
            return ()
        if command in self.SINGLE_PATH_COMMANDS or command in {"cp", "mv"}:
            flag = self.FILE_FLAGS.get(command)
            if flag and fragment.startswith("-") and flag not in args:
                options = self.matching((flag,), fragment)
                if options:
                    return options
            positions = [arg for arg in args if arg != flag]
            count = 2 if command in {"cp", "mv"} else 1
            if len(positions) < count:
                return self.path_candidates(fragment, command in self.DIRECTORY_COMMANDS)
        elif command == "find":
            if not args:
                if fragment.startswith("-"):
                    return self.matching(("-name",), fragment)
                return self.path_candidates(fragment)
            if len(args) == 1 and args[0] != "-name" and fragment.startswith("-"):
                return self.matching(("-name",), fragment)
        elif not args:
            if command == "which":
                return self.command_candidates(fragment)
            if command == "help":
                return self.matching(self.shell.registry.list_commands(), fragment, ignore_case=True)
            if command in {"alias", "unalias"}:
                return self.matching(self.shell.session.aliases, fragment, ignore_case=True)
            if command == "theme":
                return self.matching((theme.name for theme in ThemeManager.list_themes()),
                                     fragment, ignore_case=True)
            if command == "env":
                return self.matching(self.shell.session.environment, fragment)
            # Confirmation flags must be typed explicitly, not inserted by Tab.
        return ()

    def candidates_for(self, before, fragment):
        segments, operators = PipelineParser._scan(before)
        if operators:
            # Validate operator placement using a harmless placeholder;
            # this only parses text and never executes a command.
            PipelineParser.parse(before + "completion_placeholder")
        words = shlex.split(segments[-1])
        last_operator = operators[-1] if operators else None
        if last_operator in {"<", ">", ">>"}:
            return self.path_candidates(fragment) if not words else ()

        piped = last_operator == "|"
        if not words:
            names = self.command_candidates(fragment)
            if not piped:
                return names
            eligible = []
            for name in names:
                try:
                    target, _ = AliasResolver.expand(name, [], self.shell.session.aliases)
                except ValueError:
                    continue
                if target in TextEngine.STREAM_COMMANDS or target == "cat":
                    eligible.append(name)
            return tuple(eligible)

        command, args = AliasResolver.expand(
            words[0].lower(), words[1:], self.shell.session.aliases
        )
        return self.argument_candidates(command, args, fragment, piped)

    def complete(self, text):
        try:
            validate_command(text)
            before, fragment = self.split_fragment(text)
            candidates = self.candidates_for(before, fragment)
        except ValueError:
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

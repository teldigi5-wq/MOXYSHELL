from fnmatch import fnmatchcase

from moxyshell.vfs.models import VirtualDirectory
from moxyshell.services.advanced_text import AdvancedTextEngine


class TextEngine:

    MAX_LINES = 10000

    STREAM_COMMANDS = frozenset({
        "grep",
        "head",
        "tail",
        "wc",
        "sort",
        "uniq",
        "cut",
        "rev",
        "tee"
    })

    def __init__(self, filesystem, cwd="/"):

        self.fs = filesystem

        self.cwd = cwd

    def read_source(self, args, stdin=None):

        if stdin is not None:

            if args:

                raise ValueError(
                    "Cannot combine piped input with a filename"
                )

            return stdin

        if len(args) != 1:

            raise ValueError(
                "Specify one virtual file or piped input"
            )

        return self.fs.read_file(
            args[0],
            self.cwd
        )

    def grep(self, args, stdin=None):

        args = list(args)

        ignore_case = False

        numbered = False

        invert = False

        while args and args[0].startswith("-"):

            option = args.pop(0)

            if option == "--":
                break

            if option == "-i":

                ignore_case = True

            elif option == "-n":

                numbered = True

            elif option == "-v":

                invert = True

            else:

                raise ValueError(
                    f"Unknown grep option: {option}"
                )

        if not args:

            raise ValueError(
                "Usage: grep [-i] [-n] [-v] <pattern> [file]"
            )

        pattern = args.pop(0)

        content = self.read_source(
            args,
            stdin
        )

        if ignore_case:

            pattern = pattern.casefold()

        matches = []

        for number, line in enumerate(
            content.splitlines(keepends=True),
            start=1
        ):

            searchable = line.rstrip("\r\n")

            if ignore_case:

                searchable = searchable.casefold()

            matched = pattern in searchable

            if invert:

                matched = not matched

            if matched:

                if numbered:

                    line = f"{number}:{line}"

                matches.append(line)

        return "".join(matches)

    def _line_arguments(self, args):

        args = list(args)

        count = 10

        if args and args[0] == "-n":

            if len(args) < 2:

                raise ValueError(
                    "Missing line count"
                )

            args.pop(0)

            try:

                count = int(args.pop(0))

            except ValueError:

                raise ValueError(
                    "Line count must be an integer"
                ) from None

        elif args and args[0].startswith("-"):

            raise ValueError(
                f"Unknown option: {args[0]}"
            )

        if not 0 <= count <= self.MAX_LINES:

            raise ValueError(
                "Line count must be between 0 and 10000"
            )

        return count, args

    def head(self, args, stdin=None):

        count, args = self._line_arguments(args)

        content = self.read_source(
            args,
            stdin
        )

        lines = content.splitlines(
            keepends=True
        )

        return "".join(
            lines[:count]
        )

    def tail(self, args, stdin=None):

        count, args = self._line_arguments(args)

        content = self.read_source(
            args,
            stdin
        )

        if count == 0:

            return ""

        lines = content.splitlines(
            keepends=True
        )

        return "".join(
            lines[-count:]
        )

    def wc(self, args, stdin=None):

        args = list(args)

        option = None

        if args and args[0].startswith("-"):

            option = args.pop(0)

            if option not in (
                "-l",
                "-w",
                "-c"
            ):

                raise ValueError(
                    f"Unknown wc option: {option}"
                )

        content = self.read_source(
            args,
            stdin
        )

        lines = content.count("\n")

        words = len(content.split())

        size = len(
            content.encode("utf-8")
        )

        if option == "-l":

            return f"{lines}\n"

        if option == "-w":

            return f"{words}\n"

        if option == "-c":

            return f"{size}\n"

        return f"{lines} {words} {size}\n"

    def find(self, args, stdin=None):

        if stdin is not None:

            raise ValueError(
                "find does not accept piped input"
            )

        args = list(args)

        path = "."

        pattern = "*"

        if args and args[0] != "-name":

            path = args.pop(0)

        if args:

            if len(args) != 2 or args[0] != "-name":

                raise ValueError(
                    "Usage: find [path] [-name pattern]"
                )

            pattern = args[1]

        start = self.fs.normalize_path(
            path,
            self.cwd
        )

        root = self.fs.resolve(start)

        stack = [(start, root)]

        matches = []

        while stack:

            current, node = stack.pop()

            if fnmatchcase(node.name, pattern):

                matches.append(current)

            if isinstance(node, VirtualDirectory):

                for name in reversed(
                    node.list_names()
                ):

                    child_path = (
                        current.rstrip("/")
                        + "/"
                        + name
                    )

                    stack.append((
                        child_path,
                        node.children[name]
                    ))

        return (
            "\n".join(matches) + "\n"
            if matches else ""
        )


    @staticmethod
    def _advanced_flags(args, allowed):

        args = list(args)
        flags = set()

        while args and args[0].startswith("-"):

            option = args.pop(0)

            if option == "--":
                break

            if option not in allowed:

                raise ValueError(
                    f"Unknown option: {option}"
                )

            flags.add(option)

        return flags, args

    def sort(self, args, stdin=None):

        flags, args = self._advanced_flags(
            args,
            {"-r", "-u"}
        )

        content = self.read_source(
            args,
            stdin
        )

        return AdvancedTextEngine.sort(
            content,
            reverse="-r" in flags,
            unique="-u" in flags
        )

    def uniq(self, args, stdin=None):

        flags, args = self._advanced_flags(
            args,
            {"-c"}
        )

        content = self.read_source(
            args,
            stdin
        )

        return AdvancedTextEngine.uniq(
            content,
            count="-c" in flags
        )

    def cut(self, args, stdin=None):

        args = list(args)

        delimiter = None
        fields = None

        while args and args[0].startswith("-"):

            option = args.pop(0)

            if option == "--":
                break

            if option not in ("-d", "-f"):

                raise ValueError(
                    f"Unknown cut option: {option}"
                )

            if not args:

                raise ValueError(
                    f"Missing value for {option}"
                )

            value = args.pop(0)

            if option == "-d":
                delimiter = value

            else:
                fields = value

        if delimiter is None or fields is None:

            raise ValueError(
                "Usage: cut -d <delimiter> "
                "-f <fields> [file]"
            )

        content = self.read_source(
            args,
            stdin
        )

        return AdvancedTextEngine.cut(
            content,
            delimiter,
            fields
        )

    def rev(self, args, stdin=None):

        _, args = self._advanced_flags(
            args,
            set()
        )

        content = self.read_source(
            args,
            stdin
        )

        return AdvancedTextEngine.rev(content)



    def tee(self, args, stdin=None):

        args = list(args)

        append = False

        if args and args[0] == "-a":

            append = True
            args.pop(0)

        if args and args[0] == "--":

            args.pop(0)

        elif args and args[0].startswith("-"):

            raise ValueError(
                f"Unknown tee option: {args[0]}"
            )

        if len(args) != 1 or not args[0]:

            raise ValueError(
                "Usage: tee [-a] <file>"
            )

        if stdin is None:

            raise ValueError(
                "tee requires piped or redirected input"
            )

        target = self.fs.normalize_path(
            args[0],
            self.cwd
        )

        if target == "/" or self.fs.is_directory(target):

            raise IsADirectoryError(target)

        if append:

            self.fs.append_file(
                target,
                stdin
            )

        else:

            self.fs.write_file(
                target,
                stdin
            )

        # Preserve the original stream for the next stage.
        return stdin


    def process(self, name, args, stdin=None):

        handlers = {
            "grep": self.grep,
            "head": self.head,
            "tail": self.tail,
            "wc": self.wc,
            "find": self.find,
            "sort": self.sort,
            "uniq": self.uniq,
            "cut": self.cut,
            "rev": self.rev,
            "tee": self.tee
        }

        if name not in handlers:

            raise ValueError(
                f"Unknown text command: {name}"
            )

        return handlers[name](
            args,
            stdin
        )

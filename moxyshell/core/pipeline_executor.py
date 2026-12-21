from moxyshell.core.parser import parse_command
from moxyshell.core.aliases import AliasResolver
from moxyshell.services.text import TextEngine


class PipelineExecutor:

    SOURCE_COMMANDS = frozenset({
        "echo",
        "cat",
        "ls",
        "pwd",
        "tree"
    })

    MAX_OUTPUT_BYTES = 16 * 1024 * 1024

    def __init__(self, shell):

        self.shell = shell

    def resolve_stage(self, stage):

        name, arguments = parse_command(stage)

        name, arguments = AliasResolver.expand(
            name,
            arguments,
            self.shell.session.aliases
        )

        if not self.shell.registry.exists(name):

            raise ValueError(
                f"Unknown command: {name}"
            )

        return name, arguments

    def source_output(self, name, args):

        fs = self.shell.fs

        cwd = self.shell.session.current_directory

        if name not in self.SOURCE_COMMANDS:

            raise ValueError(
                f"Command does not support redirection: {name}"
            )

        if name == "echo":

            return " ".join(args) + "\n"

        if name == "cat":

            if len(args) != 1:

                raise ValueError(
                    "Usage: cat <file>"
                )

            return fs.read_file(
                args[0],
                cwd
            )

        if name == "pwd":

            if args:

                raise ValueError(
                    "Usage: pwd"
                )

            return cwd + "\n"

        if name == "ls":

            if len(args) > 1:

                raise ValueError(
                    "Usage: ls [path]"
                )

            path = args[0] if args else "."

            directory = fs.normalize_path(
                path,
                cwd
            )

            names = fs.list_directory(
                directory
            )

            lines = []

            for filename in names:

                child = (
                    directory.rstrip("/")
                    + "/"
                    + filename
                )

                suffix = (
                    "/"
                    if fs.is_directory(child)
                    else ""
                )

                lines.append(
                    filename + suffix
                )

            return (
                "\n".join(lines) + "\n"
                if lines else ""
            )

        if name == "tree":

            if len(args) > 1:

                raise ValueError(
                    "Usage: tree [path]"
                )

            path = args[0] if args else "."

            return fs.tree(path, cwd) + "\n"

        raise ValueError(
            "Unsupported source command"
        )

    def redirect(self, destination, content, append=False):

        fs = self.shell.fs

        cwd = self.shell.session.current_directory

        target = fs.normalize_path(
            destination,
            cwd
        )

        if target == "/":

            raise IsADirectoryError(
                "Cannot redirect output to root"
            )

        if fs.is_directory(target):

            raise IsADirectoryError(target)

        if append:

            fs.append_file(
                target,
                content
            )

            return (
                f"[OK] Output appended: {target}"
            )

        fs.write_file(
            target,
            content
        )

        return (
            f"[OK] Output written: {target}"
        )


    def execute(self, plan):

        if not plan.stages:

            raise ValueError("Empty pipeline")

        stages = [
            self.resolve_stage(stage)
            for stage in plan.stages
        ]

        text_commands = TextEngine.STREAM_COMMANDS

        allowed_sources = (
            self.SOURCE_COMMANDS
            | text_commands
            | {"find"}
        )

        first_name, first_args = stages[0]

        if first_name not in allowed_sources:

            raise ValueError(
                f"Unsupported pipeline source: {first_name}"
            )

        for name, args in stages[1:]:

            if name not in text_commands | {"cat"}:

                raise ValueError(
                    f"Command cannot receive piped input: {name}"
                )

            if name == "cat" and args:

                raise ValueError(
                    "Piped cat does not accept a filename"
                )

        engine = TextEngine(
            self.shell.fs,
            self.shell.session.current_directory
        )

        if plan.input_path is not None:

            if first_name not in text_commands | {"cat"}:

                raise ValueError(
                    f"Command cannot receive redirected input: "
                    f"{first_name}"
                )

            if first_name == "cat" and first_args:

                raise ValueError(
                    "Redirected cat does not accept a filename"
                )

            content = self.shell.fs.read_file(
                plan.input_path,
                self.shell.session.current_directory
            )

            self.validate_output_size(content)

            if first_name != "cat":

                content = engine.process(
                    first_name,
                    first_args,
                    stdin=content
                )

        elif first_name in text_commands | {"find"}:

            content = engine.process(
                first_name,
                first_args
            )

        else:

            content = self.source_output(
                first_name,
                first_args
            )

        self.validate_output_size(content)

        for name, args in stages[1:]:

            if name == "cat":

                continue

            content = engine.process(
                name,
                args,
                stdin=content
            )

            self.validate_output_size(content)

        if plan.destination is not None:

            return self.redirect(
                plan.destination,
                content,
                append=plan.append
            )

        return content.removesuffix("\n")

    def validate_output_size(self, content):

        if len(content.encode("utf-8")) > self.MAX_OUTPUT_BYTES:

            raise ValueError(
                "Maximum pipeline output size exceeded"
            )

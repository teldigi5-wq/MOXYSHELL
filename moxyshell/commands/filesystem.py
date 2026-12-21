
class FileCommands:

    def __init__(self, shell):
        self.shell = shell
        self.fs = shell.fs

    @property
    def cwd(self):
        return self.shell.session.current_directory

    def register(self, registry):
        commands = [
            ("ls", self.ls, "List directory contents"),
            ("mkdir", self.mkdir, "Create directories"),
            ("touch", self.touch, "Create or update files"),
            ("cat", self.cat, "Read file contents"),
            ("cd", self.cd, "Change working directory"),
            ("write", self.write, "Write file contents"),
            ("append", self.append, "Append file contents"),
            ("rm", self.rm, "Remove files or directories"),
            ("rmdir", self.rmdir, "Remove empty directories"),
            ("cp", self.cp, "Copy files or directories"),
            ("mv", self.mv, "Move or rename files"),
            ("tree", self.tree, "Display directory hierarchy"),
            ("stat", self.stat, "Display file metadata"),
            ("du", self.du, "Display virtual storage usage"),
        ]

        for name, handler, description in commands:
            registry.register(name, handler, description)

    def ls(self, args):
        if len(args) > 1:
            return "Usage: ls [path]"

        path = args[0] if args else "."
        directory = self.fs.resolve(path, self.cwd)

        names = self.fs.list_directory(path, self.cwd)

        output = []

        for name in names:
            node = directory.get(name)
            suffix = "/" if node.is_directory else ""
            output.append(name + suffix)

        return "\n".join(output)

    def mkdir(self, args):
        parents = "-p" in args
        paths = [arg for arg in args if arg != "-p"]

        if len(paths) != 1:
            return "Usage: mkdir [-p] <path>"

        self.fs.mkdir(paths[0], self.cwd, parents)

        return f"Directory created: {paths[0]}"

    def touch(self, args):
        if len(args) != 1:
            return "Usage: touch <file>"

        self.fs.touch(args[0], self.cwd)

        return f"File ready: {args[0]}"

    def cat(self, args):
        if len(args) != 1:
            return "Usage: cat <file>"

        return self.fs.read_file(args[0], self.cwd)

    def cd(self, args):
        if len(args) > 1:
            return "Usage: cd [path]"

        path = args[0] if args else "~"

        new_path = self.fs.change_directory(
            path,
            self.cwd
        )

        self.shell.session.current_directory = new_path

        return None

    def write(self, args):
        if len(args) < 2:
            return "Usage: write <file> <content>"

        content = " ".join(args[1:])

        self.fs.write_file(
            args[0],
            content,
            self.cwd
        )

        return f"File written: {args[0]}"

    def append(self, args):
        if len(args) < 2:
            return "Usage: append <file> <content>"

        content = " ".join(args[1:])

        self.fs.append_file(
            args[0],
            content,
            self.cwd
        )

        return f"File updated: {args[0]}"

    def _protect_current_directory(self, path):
        target = self.fs.normalize_path(path, self.cwd)

        if target == "/":
            raise ValueError("Cannot modify root")

        if (
            self.cwd == target
            or self.cwd.startswith(target + "/")
        ):
            raise ValueError(
                "Cannot remove or move the current "
                "directory or its ancestors"
            )

    def rm(self, args):
        recursive = "-r" in args

        paths = [arg for arg in args if arg != "-r"]

        if len(paths) != 1:
            return "Usage: rm [-r] <path>"

        path = paths[0]

        self._protect_current_directory(path)

        if self.fs.is_directory(path, self.cwd):
            if not recursive:
                raise IsADirectoryError(
                    "Use rm -r or rmdir for directories"
                )

        self.fs.remove(path, self.cwd, recursive)

        return f"Removed: {path}"

    def rmdir(self, args):
        if len(args) != 1:
            return "Usage: rmdir <directory>"

        path = args[0]

        self._protect_current_directory(path)

        node = self.fs.resolve(path, self.cwd)

        if not node.is_directory:
            raise NotADirectoryError(path)

        self.fs.remove(path, self.cwd)

        return f"Directory removed: {path}"

    def cp(self, args):
        recursive = "-r" in args

        paths = [arg for arg in args if arg != "-r"]

        if len(paths) != 2:
            return "Usage: cp [-r] <source> <destination>"

        self.fs.copy(
            paths[0],
            paths[1],
            self.cwd,
            recursive
        )

        return f"Copied: {paths[0]} -> {paths[1]}"

    def mv(self, args):
        if len(args) != 2:
            return "Usage: mv <source> <destination>"

        self._protect_current_directory(args[0])

        self.fs.move(
            args[0],
            args[1],
            self.cwd
        )

        return f"Moved: {args[0]} -> {args[1]}"

    def tree(self, args):
        if len(args) > 1:
            return "Usage: tree [path]"

        path = args[0] if args else "."

        return self.fs.tree(path, self.cwd)

    def stat(self, args):
        if len(args) != 1:
            return "Usage: stat <path>"

        metadata = self.fs.stat(args[0], self.cwd)

        return "\n".join(
            f"{key.replace('_', ' ').title()}: {value}"
            for key, value in metadata.items()
        )

    def du(self, args):
        if len(args) > 1:
            return "Usage: du [path]"

        path = args[0] if args else "."

        metadata = self.fs.stat(path, self.cwd)

        return (
            f"{metadata['size']} bytes"
            f"  {metadata['path']}"
        )

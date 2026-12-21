from __future__ import annotations

from copy import deepcopy
from moxyshell.core.limits import MAX_VFS_DEPTH
from moxyshell.vfs.models import VirtualFile, VirtualDirectory


class VirtualFileSystem:

    def __init__(self):
        self.root = VirtualDirectory("/")
        self.home = "/home/guest"

        self._initialize()

    def _initialize(self):
        home = VirtualDirectory("home")
        guest = VirtualDirectory("guest")
        projects = VirtualDirectory("projects")
        downloads = VirtualDirectory("downloads")
        system = VirtualDirectory("system")

        self.root.add(home)
        self.root.add(projects)
        self.root.add(downloads)
        self.root.add(system)

        home.add(guest)

        guest.add(
            VirtualFile(
                "welcome.txt",
                "Welcome to MOXYSHELL!"
            )
        )

        system.add(
            VirtualFile(
                "version.txt",
                "MOXYSHELL v0.1.0"
            )
        )

    def normalize_path(self, path, cwd="/"):
        if not isinstance(path, str):
            raise TypeError("Path must be a string")

        if "\x00" in path:
            raise ValueError("Invalid null character")

        if "\\" in path:
            raise ValueError("Use forward slashes in paths")

        if not cwd.startswith("/"):
            raise ValueError("Working directory must be absolute")

        if path == "~":
            path = self.home

        elif path.startswith("~/"):
            path = self.home + path[1:]

        if not path.startswith("/"):
            path = cwd.rstrip("/") + "/" + path

        parts = []

        for part in path.split("/"):

            if part in ("", "."):
                continue

            if part == "..":
                if parts:
                    parts.pop()

                continue

            parts.append(part)

        if len(parts) > MAX_VFS_DEPTH:
            raise ValueError("Maximum filesystem depth exceeded")

        return "/" + "/".join(parts)

    @staticmethod
    def _check_subtree_depth(node, destination):
        # Root is depth 0. Inspect the whole subtree before copy/move so
        # rejecting a deep descendant cannot leave partially changed state.
        pending = [(node, destination.count("/"))]
        while pending:
            current, depth = pending.pop()
            if depth > MAX_VFS_DEPTH:
                raise ValueError("Maximum filesystem depth exceeded")
            if isinstance(current, VirtualDirectory):
                pending.extend((child, depth + 1)
                               for child in current.children.values())

    def resolve(self, path, cwd="/"):
        normalized = self.normalize_path(path, cwd)

        if normalized == "/":
            return self.root

        node = self.root

        for part in normalized.strip("/").split("/"):

            if not isinstance(node, VirtualDirectory):
                raise NotADirectoryError(part)

            node = node.get(part)

        return node

    def exists(self, path, cwd="/"):
        try:
            self.resolve(path, cwd)
            return True

        except (FileNotFoundError, NotADirectoryError):
            return False

    def is_file(self, path, cwd="/"):
        try:
            return isinstance(
                self.resolve(path, cwd),
                VirtualFile
            )

        except (FileNotFoundError, NotADirectoryError):
            return False

    def is_directory(self, path, cwd="/"):
        try:
            return isinstance(
                self.resolve(path, cwd),
                VirtualDirectory
            )

        except (FileNotFoundError, NotADirectoryError):
            return False

    def resolve_parent(self, path, cwd="/"):
        normalized = self.normalize_path(path, cwd)

        if normalized == "/":
            raise ValueError("Root has no parent")

        parent_path, name = normalized.rsplit("/", 1)

        parent = self.resolve(parent_path or "/")

        if not isinstance(parent, VirtualDirectory):
            raise NotADirectoryError(parent_path)

        return parent, name


    def mkdir(self, path, cwd="/", parents=False):
        normalized = self.normalize_path(path, cwd)

        if normalized == "/":
            if parents:
                return self.root
            raise FileExistsError(normalized)

        if not parents:
            parent, name = self.resolve_parent(path, cwd)
            node = VirtualDirectory(name)
            parent.add(node)
            return node

        node = self.root

        for part in normalized.strip("/").split("/"):
            if part not in node.children:
                node.add(VirtualDirectory(part))

            child = node.get(part)

            if not isinstance(child, VirtualDirectory):
                raise NotADirectoryError(part)

            node = child

        return node

    def touch(self, path, cwd="/"):
        parent, name = self.resolve_parent(path, cwd)

        if name in parent.children:
            node = parent.get(name)

            if not isinstance(node, VirtualFile):
                raise IsADirectoryError(path)

            node.write(node.read())
            return node

        node = VirtualFile(name)
        parent.add(node)
        return node

    def read_file(self, path, cwd="/"):
        node = self.resolve(path, cwd)

        if not isinstance(node, VirtualFile):
            raise IsADirectoryError(path)

        return node.read()

    def write_file(self, path, content, cwd="/"):
        if not isinstance(content, str):
            raise TypeError("Content must be a string")

        node = self.touch(path, cwd)
        node.write(content)

        return node

    def append_file(self, path, content, cwd="/"):
        if not isinstance(content, str):
            raise TypeError("Content must be a string")

        node = self.touch(path, cwd)
        node.append(content)

        return node

    def list_directory(self, path=".", cwd="/"):
        node = self.resolve(path, cwd)

        if not isinstance(node, VirtualDirectory):
            raise NotADirectoryError(path)

        return node.list_names()

    def change_directory(self, path, cwd="/"):
        normalized = self.normalize_path(path, cwd)
        node = self.resolve(normalized)

        if not isinstance(node, VirtualDirectory):
            raise NotADirectoryError(path)

        return normalized

    def remove(self, path, cwd="/", recursive=False):
        parent, name = self.resolve_parent(path, cwd)
        node = parent.get(name)

        if isinstance(node, VirtualDirectory):
            if node.children and not recursive:
                raise OSError("Directory is not empty")

        return parent.remove(name)

    def copy(self, source, destination, cwd="/",
             recursive=False):

        src = self.normalize_path(source, cwd)
        dst = self.normalize_path(destination, cwd)

        if src == "/":
            raise ValueError("Cannot copy root")

        node = self.resolve(src)

        if isinstance(node, VirtualDirectory):
            if not recursive:
                raise IsADirectoryError(source)

            if dst.startswith(src + "/"):
                raise ValueError(
                    "Cannot copy directory into itself"
                )

        parent, name = self.resolve_parent(dst)

        if name in parent.children:
            raise FileExistsError(dst)

        self._check_subtree_depth(node, dst)
        cloned = deepcopy(node)
        cloned.name = name

        parent.add(cloned)

        return cloned

    def move(self, source, destination, cwd="/"):
        src = self.normalize_path(source, cwd)
        dst = self.normalize_path(destination, cwd)

        if src == "/":
            raise ValueError("Cannot move root")

        node = self.resolve(src)

        if src == dst:
            return node

        if isinstance(node, VirtualDirectory):
            if dst.startswith(src + "/"):
                raise ValueError(
                    "Cannot move directory into itself"
                )

        src_parent, src_name = self.resolve_parent(src)
        dst_parent, dst_name = self.resolve_parent(dst)

        if dst_name in dst_parent.children:
            raise FileExistsError(dst)

        self._check_subtree_depth(node, dst)
        src_parent.remove(src_name)

        node.name = dst_name
        dst_parent.add(node)

        return node

    def stat(self, path, cwd="/"):
        normalized = self.normalize_path(path, cwd)
        node = self.resolve(normalized)

        return {
            "name": node.name,
            "path": normalized,
            "type": (
                "directory"
                if node.is_directory
                else "file"
            ),
            "size": node.size,
            "created_at": node.created_at.isoformat(),
            "modified_at": node.modified_at.isoformat(),
        }

    def tree(self, path=".", cwd="/"):
        normalized = self.normalize_path(path, cwd)
        node = self.resolve(normalized)

        lines = [normalized]

        def walk(directory, prefix=""):
            names = directory.list_names()

            for index, name in enumerate(names):
                child = directory.get(name)
                last = index == len(names) - 1

                connector = "`-- " if last else "|-- "
                suffix = "/" if child.is_directory else ""

                lines.append(
                    prefix + connector + name + suffix
                )

                if child.is_directory:
                    extension = "    " if last else "|   "
                    walk(child, prefix + extension)

        if node.is_directory:
            walk(node)

        return "\n".join(lines)

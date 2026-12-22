from __future__ import annotations

from copy import deepcopy
from moxyshell import __version__
from moxyshell.core.limits import MAX_VFS_BYTES, MAX_VFS_DEPTH, MAX_VFS_NODES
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
                f"MOXYSHELL v{__version__}"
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

    @staticmethod
    def _text_bytes(value):
        # Reject overlong individual strings before encoding a large copy.
        if len(value) > MAX_VFS_BYTES:
            raise ValueError("Maximum virtual filesystem storage exceeded")
        return len(value.encode("utf-8"))

    @classmethod
    def _measure(cls, root):
        """Count root, directories, files and UTF-8 names plus file contents."""
        count = size = 0
        pending = [root]
        while pending:
            node = pending.pop()
            count += 1
            size += cls._text_bytes(node.name)
            if isinstance(node, VirtualDirectory):
                pending.extend(node.children.values())
            else:
                size += cls._text_bytes(node.content)
            if count > MAX_VFS_NODES:
                raise ValueError("Maximum virtual filesystem nodes exceeded")
            if size > MAX_VFS_BYTES:
                raise ValueError("Maximum virtual filesystem storage exceeded")
        return count, size

    def capacity_used(self):
        return self._measure(self.root)

    def _check_growth(self, nodes=0, size=0):
        # Mutations that cannot increase usage don't need a full-tree scan.
        if nodes <= 0 and size <= 0:
            return
        count, used = self.capacity_used()
        if count + nodes > MAX_VFS_NODES:
            raise ValueError("Maximum virtual filesystem nodes exceeded")
        if used + size > MAX_VFS_BYTES:
            raise ValueError("Maximum virtual filesystem storage exceeded")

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
            if name in parent.children:
                raise FileExistsError(normalized)
            self._check_growth(1, self._text_bytes(name))
            node = VirtualDirectory(name)
            parent.add(node)
            return node

        node = self.root
        parts = normalized.strip("/").split("/")

        for index, part in enumerate(parts):
            if part not in node.children:
                # All remaining components are new. Check the entire chain
                # before creating any of them.
                missing = parts[index:]
                self._check_growth(len(missing),
                                   sum(self._text_bytes(name) for name in missing))
                for name in missing:
                    child = VirtualDirectory(name)
                    node.add(child)
                    node = child
                return node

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

        self._check_growth(1, self._text_bytes(name))
        node = VirtualFile(name)
        parent.add(node)
        return node

    def read_file(self, path, cwd="/"):
        node = self.resolve(path, cwd)

        if not isinstance(node, VirtualFile):
            raise IsADirectoryError(path)

        return node.read()

    def _write_file(self, path, content, cwd, *, append):
        if not isinstance(content, str):
            raise TypeError("Content must be a string")

        parent, name = self.resolve_parent(path, cwd)
        size = self._text_bytes(content)
        if name in parent.children:
            node = parent.get(name)
            if not isinstance(node, VirtualFile):
                raise IsADirectoryError(path)
            growth = size if append else size - self._text_bytes(node.content)
            self._check_growth(size=growth)
            if append:
                node.append(content)
            else:
                node.write(content)
            return node

        self._check_growth(1, self._text_bytes(name) + size)
        node = VirtualFile(name, content)
        parent.add(node)
        return node

    def write_file(self, path, content, cwd="/"):
        return self._write_file(path, content, cwd, append=False)

    def append_file(self, path, content, cwd="/"):
        return self._write_file(path, content, cwd, append=True)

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
        count, size = self._measure(node)
        size += self._text_bytes(name) - self._text_bytes(node.name)
        self._check_growth(count, size)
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
        self._check_growth(size=self._text_bytes(dst_name) - self._text_bytes(src_name))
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

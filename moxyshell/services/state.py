import json
import os
import re
import stat
import tempfile

from datetime import datetime, timezone
from pathlib import Path

from moxyshell.core.parser import parse_command
from moxyshell.core.limits import (
    MAX_ALIASES as SESSION_MAX_ALIASES,
    MAX_VFS_DEPTH, MAX_VFS_NODES,
    validate_alias_budget
)
from moxyshell.vfs.filesystem import VirtualFileSystem
from moxyshell.vfs.models import VirtualFile, VirtualDirectory
from moxyshell.ui.themes import ThemeManager


class StateStore:

    VERSION = 1

    MAX_SIZE = 16 * 1024 * 1024
    MAX_DEPTH = MAX_VFS_DEPTH
    MAX_NODES = MAX_VFS_NODES
    MAX_ALIASES = SESSION_MAX_ALIASES

    # A directory uses a JSON object and children array at each tree level.
    # Bound parser work before constructing Python objects from untrusted JSON.
    MAX_JSON_DEPTH = 2 * MAX_DEPTH + 4
    MAX_JSON_STRUCTURE = 16 * MAX_NODES + 2 * MAX_ALIASES + 64
    _JSON_MARKERS = re.compile(rb'["\\{}\[\],:]')

    DEFAULT_PATH = (
        Path.home()
        / ".moxyshell"
        / "state.json"
    )

    def __init__(self, path=None):

        self.path = (
            Path(path)
            if path is not None
            else self.DEFAULT_PATH
        )

    @staticmethod
    def _timestamp(value):

        if not isinstance(value, str):
            raise ValueError("Invalid timestamp")

        result = datetime.fromisoformat(value)

        if result.tzinfo is None:
            raise ValueError("Timestamp must include timezone")

        return result

    @staticmethod
    def _validate_name(name, root=False):

        if not isinstance(name, str):
            raise ValueError("Invalid node name")

        if root:

            if name != "/":
                raise ValueError("Invalid root name")

            return

        if (
            not name
            or name in (".", "..")
            or "/" in name
            or "\\" in name
            or "\x00" in name
        ):
            raise ValueError("Invalid virtual filename")

    @staticmethod
    def _unique_object(pairs):

        result = {}

        for key, value in pairs:

            if key in result:
                raise ValueError(
                    f"Duplicate JSON key: {key}"
                )

            result[key] = value

        return result

    @classmethod
    def _check_json_structure(cls, payload):
        """Bound depth and structural punctuation outside quoted strings.

        json.loads remains responsible for syntax and escape validation.
        A backslash inside a string escapes exactly the following byte for
        purposes of identifying ASCII JSON structural markers.
        """
        depth = count = 0
        quoted = False
        escaped_until = -1
        for match in cls._JSON_MARKERS.finditer(payload):
            if match.start() <= escaped_until:
                continue
            marker = match.group()
            if quoted:
                if marker == b"\\":
                    escaped_until = match.start() + 1
                elif marker == b'"':
                    quoted = False
                continue
            if marker == b'"':
                quoted = True
                continue
            if marker == b"\\":
                continue
            count += 1
            if count > cls.MAX_JSON_STRUCTURE:
                raise ValueError("Workspace snapshot JSON structure exceeds limit")
            if marker in (b"{", b"["):
                depth += 1
                if depth > cls.MAX_JSON_DEPTH:
                    raise ValueError("Workspace snapshot JSON depth exceeds limit")
            elif marker in (b"}", b"]"):
                depth -= 1
                if depth < 0:
                    raise ValueError("Invalid workspace snapshot JSON structure")

    @staticmethod
    def _reject_constant(value):
        raise ValueError("Nonstandard JSON numeric constant")

    @staticmethod
    def _require_fields(data, expected):
        if not isinstance(data, dict) or data.keys() != expected:
            raise ValueError("Unexpected workspace snapshot fields")

    def _encode_node(
        self, node, counter, depth=0
    ):

        if depth > self.MAX_DEPTH:
            raise ValueError("Maximum filesystem depth exceeded")

        counter[0] += 1

        if counter[0] > self.MAX_NODES:
            raise ValueError("Maximum filesystem nodes exceeded")

        self._validate_name(
            node.name,
            root=(depth == 0)
        )

        data = {
            "name": node.name,
            "created_at": node.created_at.isoformat(),
            "modified_at": node.modified_at.isoformat()
        }

        if isinstance(node, VirtualDirectory):

            data["type"] = "directory"

            data["children"] = [
                self._encode_node(
                    node.children[name],
                    counter,
                    depth + 1
                )
                for name in sorted(node.children)
            ]

        elif isinstance(node, VirtualFile):

            data["type"] = "file"
            data["content"] = node.content

        else:

            raise ValueError("Unknown filesystem node")

        return data

    def _decode_node(
        self, data, counter, depth=0
    ):

        if depth > self.MAX_DEPTH:
            raise ValueError("Maximum filesystem depth exceeded")

        counter[0] += 1

        if counter[0] > self.MAX_NODES:
            raise ValueError("Maximum filesystem nodes exceeded")

        if not isinstance(data, dict):
            raise ValueError("Invalid filesystem node")

        name = data.get("name")

        self._validate_name(
            name,
            root=(depth == 0)
        )

        created = self._timestamp(
            data.get("created_at")
        )

        modified = self._timestamp(
            data.get("modified_at")
        )

        kind = data.get("type")

        if kind == "file":

            self._require_fields(data, {
                "name", "created_at", "modified_at", "type", "content"
            })

            if depth == 0:
                raise ValueError("Root must be a directory")

            content = data.get("content")

            if not isinstance(content, str):
                raise ValueError("Invalid file content")

            return VirtualFile(
                name=name,
                content=content,
                created_at=created,
                modified_at=modified
            )

        if kind != "directory":
            raise ValueError("Unknown node type")

        self._require_fields(data, {
            "name", "created_at", "modified_at", "type", "children"
        })

        children = data.get("children")

        if not isinstance(children, list):
            raise ValueError("Invalid directory children")

        directory = VirtualDirectory(
            name=name,
            created_at=created,
            modified_at=modified
        )

        for child_data in children:

            child = self._decode_node(
                child_data,
                counter,
                depth + 1
            )

            if child.name in directory.children:
                raise ValueError(
                    f"Duplicate virtual entry: {child.name}"
                )

            directory.children[child.name] = child

        return directory

    def capture(self, shell):

        shell.fs.capacity_used()
        return {
            "format": "MOXYSHELL_STATE",
            "version": self.VERSION,

            "saved_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "filesystem": self._encode_node(
                shell.fs.root,
                [0]
            ),

            "session": {
                "current_directory":
                    shell.session.current_directory,

                "theme":
                    shell.session.theme,

                "aliases":
                    dict(shell.session.aliases)
            }
        }

    def validate(self, data, shell):

        self._require_fields(data, {
            "format", "version", "saved_at", "filesystem", "session"
        })

        if data.get("format") != "MOXYSHELL_STATE":
            raise ValueError("Unknown snapshot format")

        if (
            type(data.get("version")) is not int
            or data["version"] != self.VERSION
        ):
            raise ValueError("Unsupported snapshot version")

        self._timestamp(data.get("saved_at"))

        counter = [0]

        root = self._decode_node(
            data.get("filesystem"),
            counter
        )

        session = data.get("session")

        self._require_fields(session, {
            "current_directory", "theme", "aliases"
        })

        theme = session.get("theme")

        if not ThemeManager.exists(theme):
            raise ValueError("Invalid saved theme")

        theme = ThemeManager.get_theme(theme).name

        aliases = session.get("aliases")

        if not isinstance(aliases, dict):
            raise ValueError("Invalid saved aliases")

        if len(aliases) > self.MAX_ALIASES:
            raise ValueError("Too many saved aliases")

        for name, expansion in aliases.items():

            if not re.fullmatch(
                r"[a-z][a-z0-9_-]{0,39}",
                name
            ):
                raise ValueError("Invalid saved alias name")

            if shell.registry.exists(name):
                raise ValueError(
                    f"Alias conflicts with command: {name}"
                )

            if not isinstance(expansion, str):
                raise ValueError("Invalid alias expansion")

            # Reject lone surrogates that cannot be written as UTF-8.
            expansion.encode("utf-8")
            target, _ = parse_command(expansion)

            if target is None:
                raise ValueError("Empty alias expansion")

        validate_alias_budget(aliases)

        candidate = VirtualFileSystem()
        candidate.root = root
        candidate.capacity_used()

        cwd = session.get("current_directory")

        if (
            not isinstance(cwd, str)
            or not cwd.startswith("/")
            or candidate.normalize_path(cwd) != cwd
            or not candidate.is_directory(cwd)
        ):
            raise ValueError("Invalid saved working directory")

        return {
            "root": root,
            "theme": theme,
            "aliases": dict(aliases),
            "current_directory": cwd,
            "nodes": counter[0]
        }

    @staticmethod
    def _file_identity(info):
        if (not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or getattr(info, "st_file_attributes", 0)
                & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("Snapshot must be an ordinary single-link file")
        return info.st_dev, info.st_ino

    @classmethod
    def _file_state(cls, info):
        return (cls._file_identity(info), info.st_size,
                info.st_mtime_ns, info.st_ctime_ns)

    def _destination_state(self):
        try:
            return self._file_state(self.path.lstat())
        except FileNotFoundError:
            return None

    def save(self, shell):

        previous = self._destination_state()

        data = self.capture(shell)

        self.validate(data, shell)

        payload = json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        ).encode("utf-8")

        if len(payload) > self.MAX_SIZE:
            raise ValueError("Workspace snapshot is too large")

        self.path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        temporary = None

        try:

            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=self.path.parent,
                prefix=".moxy-state-",
                suffix=".tmp",
                delete=False
            ) as file:

                temporary = Path(file.name)

                file.write(payload)
                file.flush()

                os.fsync(file.fileno())

            if self._destination_state() != previous:
                raise ValueError("Snapshot destination changed during save")
            os.replace(temporary, self.path)

        finally:

            if temporary is not None:
                temporary.unlink(missing_ok=True)

        return {
            "status": "saved",
            "bytes": len(payload),
            "saved_at": data["saved_at"]
        }

    def read(self):

        path_info = self.path.lstat()
        identity = self._file_identity(path_info)
        if path_info.st_size > self.MAX_SIZE:
            raise ValueError("Workspace snapshot is too large")

        flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0)
                 | getattr(os, "O_NOFOLLOW", 0)
                 | getattr(os, "O_NONBLOCK", 0))
        fd = os.open(self.path, flags)
        try:
            file = os.fdopen(fd, "rb")
        except BaseException:
            os.close(fd)
            raise

        with file:
            before = self._file_state(os.fstat(file.fileno()))
            # Windows path and handle timestamps can differ after a write.
            # Compare identity across interfaces, and state on the same handle.
            if before[0] != identity:
                raise ValueError("Snapshot changed before reading")
            if before[1] > self.MAX_SIZE:
                raise ValueError("Workspace snapshot is too large")
            payload = file.read(self.MAX_SIZE + 1)
            if self._file_state(os.fstat(file.fileno())) != before:
                raise ValueError("Snapshot changed while reading")

        if (self._file_state(self.path.lstat()) != self._file_state(path_info)
                or len(payload) != before[1]):
            raise ValueError("Snapshot changed while reading")
        if len(payload) > self.MAX_SIZE:
            raise ValueError("Workspace snapshot is too large")

        self._check_json_structure(payload)

        try:

            return json.loads(
                payload.decode("utf-8"),
                object_pairs_hook=self._unique_object,
                parse_constant=self._reject_constant
            )

        except (
            ValueError,
            RecursionError
        ) as error:

            raise ValueError(
                "Invalid workspace snapshot"
            ) from error

    def load(self, shell):

        data = self.read()

        restored = self.validate(
            data,
            shell
        )

        # Preserve the existing filesystem object.
        # Command controllers may hold references to it.

        shell.fs.root = restored["root"]

        shell.session.current_directory = (
            restored["current_directory"]
        )

        shell.session.theme = restored["theme"]

        shell.session.aliases.clear()

        shell.session.aliases.update(
            restored["aliases"]
        )

        return {
            "status": "loaded",
            "nodes": restored["nodes"],
            "saved_at": data["saved_at"]
        }

    def exists(self):

        return self._destination_state() is not None

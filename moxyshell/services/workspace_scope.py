"""Explicit user-selected directory scopes for fixed read-only filesystem actions.

This is a path policy, not an OS sandbox or a guarantee against concurrent
filesystem changes by another process with the same user permissions.
"""
import stat
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

from moxyshell.services.ai_gateway import AIError


def _parts(value):
    if value == ".":
        return ()
    if not isinstance(value, str) or not value or len(value) > 1024 or not value.isprintable():
        raise AIError("Invalid workspace-relative directory")
    windows = PureWindowsPath(value)
    if windows.anchor or ":" in value:
        raise AIError("Workspace directory must be relative")
    parts = value.replace("\\", "/").split("/")
    if any(not part or part in (".", "..") or part.endswith((".", " "))
           or PureWindowsPath(part).is_reserved()
           or any(c in '<>"|?*' for c in part) for part in parts):
        raise AIError("Unsupported workspace-relative directory component")
    return tuple(parts)


def _identity(path):
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise AIError("Workspace paths must be ordinary directories, not links or reparse points")
    return (info.st_dev, info.st_ino)


def _inspect(root, parts):
    # Root is the canonical directory selected by the user.
    if root.resolve(strict=True) != root:
        raise AIError("Workspace root changed")
    identities = [_identity(root)]
    directory = root
    for part in parts:
        directory = directory / part
        identities.append(_identity(directory))
    if directory.resolve(strict=True) != directory or not directory.is_relative_to(root):
        raise AIError("Workspace directory escaped its root")
    return directory, tuple(identities)


@dataclass(frozen=True)
class WorkspaceScope:
    root: Path
    directory: Path
    parts: tuple[str, ...]
    identities: tuple[tuple[int, int], ...]

    @classmethod
    def prepare(cls, workspace, relative="."):
        parts = _parts(relative)
        try:
            selected = Path(workspace)
            _identity(selected)
            root = selected.resolve(strict=True)
            directory, identities = _inspect(root, parts)
            return cls(root, directory, parts, identities)
        except (OSError, RuntimeError, ValueError, TypeError):
            raise AIError("Workspace directory is missing or inaccessible") from None

    def revalidate(self):
        try:
            directory, identities = _inspect(self.root, self.parts)
        except (OSError, RuntimeError, ValueError):
            raise AIError("Workspace changed or became inaccessible; action cancelled") from None
        if directory != self.directory or identities != self.identities:
            raise AIError("Workspace changed since preview; action cancelled")
        return directory

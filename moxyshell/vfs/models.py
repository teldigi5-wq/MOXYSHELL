from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone


def current_time():
    return datetime.now(timezone.utc)


@dataclass
class VirtualFile:
    name: str
    content: str = ""

    created_at: datetime = field(
        default_factory=current_time
    )

    modified_at: datetime = field(
        default_factory=current_time
    )

    @property
    def size(self):
        return len(self.content.encode("utf-8"))

    @property
    def is_directory(self):
        return False

    def read(self):
        return self.content

    def write(self, content: str):
        self.content = content
        self.modified_at = current_time()

    def append(self, content: str):
        self.content += content
        self.modified_at = current_time()


@dataclass
class VirtualDirectory:
    name: str

    children: dict[
        str, VirtualFile | "VirtualDirectory"
    ] = field(default_factory=dict)

    created_at: datetime = field(
        default_factory=current_time
    )

    modified_at: datetime = field(
        default_factory=current_time
    )

    @property
    def is_directory(self):
        return True

    @property
    def size(self):
        return sum(
            child.size
            for child in self.children.values()
        )

    def add(self, node):
        if node.name in self.children:
            raise FileExistsError(node.name)

        self.children[node.name] = node
        self.modified_at = current_time()

    def get(self, name):
        if name not in self.children:
            raise FileNotFoundError(name)

        return self.children[name]

    def remove(self, name):
        if name not in self.children:
            raise FileNotFoundError(name)

        node = self.children.pop(name)
        self.modified_at = current_time()

        return node

    def list_names(self):
        return sorted(self.children)

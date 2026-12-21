
import re
import tomllib

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WorkspacePreset:

    name: str
    title: str
    description: str
    files: tuple[tuple[str, str], ...]

    @property
    def file_count(self):
        return len(self.files)

    @property
    def workspace_path(self):
        return f"/projects/mozkit-{self.name}"


class MozKitEngine:

    VERSION = "1.0.0"

    SOURCE = (
        "https://github.com/"
        "Mozilla-Campus-Club-of-SLIIT/mozkit"
    )

    def __init__(self, filesystem):

        self.fs = filesystem

        config_path = Path(__file__).with_name(
            "presets.toml"
        )

        with config_path.open("rb") as file:
            config = tomllib.load(file)

        if config.get("version") != self.VERSION:
            raise ValueError(
                "Unsupported preset configuration version"
            )

        self._presets = {}

        for name, data in config["presets"].items():

            self._validate_preset_name(name)

            files = []

            for filename, content in data["files"].items():

                self._validate_filename(filename)

                if not isinstance(content, str):
                    raise TypeError(
                        "Template content must be text"
                    )

                files.append((filename, content))

            if not files:
                raise ValueError("Preset cannot be empty")

            preset = WorkspacePreset(
                name=name,
                title=data["title"],
                description=data["description"],
                files=tuple(files)
            )

            self._presets[name] = preset

    @staticmethod
    def _validate_preset_name(name):

        if not isinstance(name, str):
            raise TypeError(
                "Preset name must be a string"
            )

        if not re.fullmatch(
            r"[a-z][a-z0-9-]{0,39}",
            name
        ):
            raise ValueError("Invalid preset name")

        return name

    @staticmethod
    def _validate_filename(filename):

        if not isinstance(filename, str):
            raise TypeError(
                "Filename must be a string"
            )

        if filename in (".", ".."):
            raise ValueError("Invalid template filename")

        if not re.fullmatch(
            r"[A-Za-z0-9_.-]{1,80}",
            filename
        ):
            raise ValueError(
                f"Invalid template filename: {filename}"
            )

        return filename

    @property
    def preset_count(self):
        return len(self._presets)

    def list_presets(self):

        return tuple(
            self._presets[name]
            for name in sorted(self._presets)
        )

    def get_preset(self, name):

        if not isinstance(name, str):
            raise TypeError(
                "Preset name must be a string"
            )

        name = name.strip().lower()

        self._validate_preset_name(name)

        if name not in self._presets:
            raise ValueError(
                f"Unknown workspace preset: {name}"
            )

        return self._presets[name]

    def plan(self, name):

        preset = self.get_preset(name)

        destination = preset.workspace_path

        return {
            "preset": preset.name,
            "title": preset.title,
            "destination": destination,
            "file_count": preset.file_count,
            "files": tuple(
                f"{destination}/{filename}"
                for filename, _ in preset.files
            ),
            "already_exists": self.fs.exists(destination),
            "simulation": True
        }

    def apply(self, name):

        preset = self.get_preset(name)

        destination = preset.workspace_path

        if self.fs.exists(destination):
            raise FileExistsError(
                f"Workspace already exists: {destination}"
            )

        if not self.fs.is_directory("/projects"):
            raise NotADirectoryError(
                "Virtual /projects directory is unavailable"
            )

        self.fs.mkdir(destination)

        try:

            for filename, content in preset.files:

                path = f"{destination}/{filename}"

                self.fs.write_file(path, content)

        except BaseException:

            self.fs.remove(
                destination,
                recursive=True
            )

            raise

        return {
            "preset": preset.name,
            "destination": destination,
            "files_created": preset.file_count,
            "status": "completed",
            "simulation": True
        }

    def info(self):

        return {
            "name": "MozKit Workspace Provisioner",
            "version": self.VERSION,
            "mode": "Virtual workspace simulation",
            "presets": self.preset_count,
            "configuration": "TOML",
            "source": self.SOURCE,
            "inspired_by": (
                "Mozilla Campus Club of SLIIT"
            ),
            "physical_packages_installed": False,
            "network_required": False
        }

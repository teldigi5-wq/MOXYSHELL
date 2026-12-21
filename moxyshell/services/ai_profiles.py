"""Explicit, local AI endpoint profiles; no stored API key values or prompts."""
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from moxyshell.services import ai_gateway, ai_providers

MAX_PROFILE_BYTES = 8192
MAX_PROFILES = 128
_NAME = re.compile(r"[a-z][a-z0-9_-]{0,39}", re.ASCII)
_ENV = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}", re.ASCII)


class ProfileError(ai_gateway.AIError):
    pass


@dataclass(frozen=True)
class AIProfile:
    model: str
    base_url: str | None = None
    api_key_env: str | None = None
    provider: str = ai_providers.COMPATIBLE

    def __post_init__(self):
        if not ai_gateway._valid_model(self.model):
            raise ProfileError("Provide a valid model name")
        object.__setattr__(self, "base_url", ai_providers.resolve_endpoint(
            self.provider, self.base_url, self.api_key_env))
        if not isinstance(self.base_url, str) or len(self.base_url) > 2048 or not self.base_url.isprintable():
            raise ProfileError("Invalid profile base URL")
        ai_gateway.endpoint_url(self.base_url)
        if self.provider == ai_providers.GEMINI:
            ai_gateway.validate_gemini_model(self.model)
        if self.api_key_env is not None and (
            not isinstance(self.api_key_env, str) or not _ENV.fullmatch(self.api_key_env)
        ):
            raise ProfileError("Provide an environment variable NAME, not a key value")


class ProfileStore:
    def __init__(self, directory=None):
        self.directory = Path(directory) if directory is not None else Path.home() / ".moxyshell" / "ai-profiles"

    def _path(self, name):
        if not isinstance(name, str) or not _NAME.fullmatch(name):
            raise ProfileError("Profile names must be lowercase letters, digits, underscores or hyphens, starting with a letter")
        return self.directory / f"profile-{name}.json"

    def names(self):
        names = []
        try:
            if not self.directory.exists():
                return ()
            for entry in self.directory.iterdir():
                if not entry.name.startswith("profile-") or not entry.name.endswith(".json"):
                    continue
                name = entry.name[8:-5]
                if _NAME.fullmatch(name) and not entry.is_symlink() and entry.is_file():
                    names.append(name)
                    if len(names) > MAX_PROFILES:
                        raise ProfileError("Too many AI profiles")
        except OSError:
            raise ProfileError("Could not list AI profiles") from None
        return tuple(sorted(names))

    def add(self, name, profile):
        path = self._path(name)
        if not isinstance(profile, AIProfile):
            raise ProfileError("Invalid AI profile")
        if len(self.names()) >= MAX_PROFILES:
            raise ProfileError("Too many AI profiles")
        data = asdict(profile)
        version = 2
        if profile.provider == ai_providers.COMPATIBLE:
            version = 1
            data.pop("provider")
        payload = json.dumps({"version": version, **data}, ensure_ascii=True).encode("utf-8")
        if len(payload) > MAX_PROFILE_BYTES:
            raise ProfileError("AI profile exceeds size limit")
        created = False
        try:
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            # Exclusive creation: never replace an existing profile.
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            created = True
            with os.fdopen(fd, "wb") as file:
                file.write(payload)
        except FileExistsError:
            raise ProfileError("AI profile already exists; remove it before adding a replacement") from None
        except OSError:
            if created:
                try:
                    path.unlink()
                except OSError:
                    pass
            raise ProfileError("Could not save AI profile") from None

    def get(self, name):
        path = self._path(name)
        try:
            if path.is_symlink() or not path.is_file():
                raise ProfileError("AI profile not found or not a regular file")
            with path.open("rb") as file:
                payload = file.read(MAX_PROFILE_BYTES + 1)
        except OSError:
            raise ProfileError("Could not read AI profile") from None
        if len(payload) > MAX_PROFILE_BYTES:
            raise ProfileError("AI profile exceeds size limit")
        try:
            data = json.loads(payload)
        except (ValueError, RecursionError):
            raise ProfileError("Invalid AI profile data") from None
        fields = {"version", "model", "base_url", "api_key_env"}
        if not isinstance(data, dict) or type(data.get("version")) is not int:
            raise ProfileError("Unsupported AI profile format")
        if data["version"] == 1 and set(data) == fields:
            provider = ai_providers.COMPATIBLE
        elif data["version"] == 2 and set(data) == fields | {"provider"}:
            provider = data["provider"]
        else:
            raise ProfileError("Unsupported AI profile format")
        if not isinstance(data["base_url"], str):
            raise ProfileError("Invalid saved endpoint")
        return AIProfile(data["model"], data["base_url"], data["api_key_env"], provider)


    def remove(self, name):
        path = self._path(name)
        try:
            if path.is_symlink() or not path.is_file():
                raise ProfileError("AI profile not found or not a regular file")
            path.unlink()
        except OSError:
            raise ProfileError("Could not remove AI profile") from None

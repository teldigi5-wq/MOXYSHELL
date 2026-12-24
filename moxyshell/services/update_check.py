"""Explicit, read-only update discovery from the official GitHub repository."""
import http.client
import json
import re
import time
from dataclasses import dataclass

from moxyshell import __version__

HOST = "api.github.com"
TARGET = "/repos/teldigi5-wq/MOXYSHELL/releases?per_page=30"
RELEASES = "https://github.com/teldigi5-wq/MOXYSHELL/releases"
MAX_BYTES = 512 * 1024
MAX_RELEASES = 30
TIMEOUT = 10
_VERSION = re.compile(
    r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})"
    r"(?:(a|b|rc)(0|[1-9][0-9]{0,8}))?", re.ASCII
)
_DIGEST = re.compile(r"sha256:([0-9a-f]{64})", re.ASCII)


class UpdateError(Exception):
    """Safe update-check failure; never includes an untrusted response body."""


@dataclass(frozen=True)
class Release:
    version: str
    prerelease: bool
    wheel: str | None
    sha256: str | None


def version_key(version):
    if not isinstance(version, str):
        raise UpdateError("Unsupported release version")
    match = _VERSION.fullmatch(version)
    if match is None:
        raise UpdateError("Unsupported release version")
    major, minor, patch, stage, serial = match.groups()
    return (int(major), int(minor), int(patch),
            {"a": 0, "b": 1, "rc": 2, None: 3}[stage], int(serial or 0))


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise UpdateError("Duplicate key in release metadata")
        result[key] = value
    return result


def _read_response(response, deadline):
    if response.status != 200:
        if response.status in (403, 429):
            raise UpdateError("GitHub update check unavailable or rate limited; try again later")
        raise UpdateError(f"GitHub returned HTTP {response.status}; redirects are not followed")
    encoding = response.headers.get_all("Content-Encoding", [])
    lengths = response.headers.get_all("Content-Length", [])
    transfers = response.headers.get_all("Transfer-Encoding", [])
    if encoding and (len(encoding) != 1 or encoding[0].strip().lower() != "identity"):
        raise UpdateError("Encoded release metadata is not supported")
    if (len(lengths) > 1 or (transfers and
            (len(transfers) != 1 or transfers[0].strip().lower() != "chunked"
             or not response.chunked or lengths))):
        raise UpdateError("Ambiguous release response framing")
    declared = None
    if lengths:
        value = lengths[0].strip()
        if not re.fullmatch(r"[0-9]{1,10}", value, re.ASCII):
            raise UpdateError("Invalid release metadata size")
        declared = int(value)
        if declared > MAX_BYTES:
            raise UpdateError("Release metadata exceeds size limit")
    data = bytearray()
    while True:
        if time.monotonic() >= deadline:
            raise UpdateError("Update check exceeded time budget")
        chunk = response.read1(min(65536, MAX_BYTES + 1 - len(data)))
        if time.monotonic() >= deadline:
            raise UpdateError("Update check exceeded time budget")
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > MAX_BYTES:
            raise UpdateError("Release metadata exceeds size limit")
    if declared is not None and len(data) != declared:
        raise UpdateError("Incomplete release metadata")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, ValueError, RecursionError):
        raise UpdateError("Invalid release metadata") from None


def fetch_releases():
    """One fixed-origin, anonymous HTTPS request; no proxy, redirects or credentials."""
    connection = http.client.HTTPSConnection(HOST, 443, timeout=TIMEOUT)
    deadline = time.monotonic() + TIMEOUT
    try:
        connection.request("GET", TARGET, headers={
            "User-Agent": f"MOXYSHELL/{__version__}",
            "Accept": "application/vnd.github+json",
            "Accept-Encoding": "identity",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        with connection.getresponse() as response:
            return _read_response(response, deadline)
    except (OSError, http.client.HTTPException):
        raise UpdateError("Could not contact GitHub for release metadata") from None
    finally:
        connection.close()


def select_release(data, *, include_prerelease=False):
    if not isinstance(data, list) or len(data) > MAX_RELEASES:
        raise UpdateError("Unexpected release list")
    eligible = {}
    for record in data:
        if (not isinstance(record, dict) or type(record.get("draft")) is not bool
                or type(record.get("prerelease")) is not bool):
            raise UpdateError("Invalid release entry")
        if record["draft"]:
            continue
        tag = record.get("tag_name")
        if not isinstance(tag, str) or not tag.startswith("v"):
            continue
        version = tag[1:]
        try:
            key = version_key(version)
        except UpdateError:
            continue
        preview = record["prerelease"] or key[3] != 3
        if preview and not include_prerelease:
            continue
        if key in eligible:
            raise UpdateError("Duplicate eligible release version")
        eligible[key] = (version, preview, record)
    if not eligible:
        return None
    version, preview, record = eligible[max(eligible)]
    assets = record.get("assets")
    if not isinstance(assets, list):
        raise UpdateError("Invalid release asset list")
    wheel = f"moxyshell-{version}-py3-none-any.whl"
    matches = [asset for asset in assets if isinstance(asset, dict) and asset.get("name") == wheel]
    if len(matches) > 1:
        raise UpdateError("Ambiguous release wheel")
    if not matches or matches[0].get("state") != "uploaded":
        return Release(version, preview, None, None)
    digest = matches[0].get("digest")
    if digest is not None:
        match = _DIGEST.fullmatch(digest) if isinstance(digest, str) else None
        if match is None:
            raise UpdateError("Invalid published wheel digest")
        digest = match[1]
    return Release(version, preview, wheel, digest)


def render(release, *, include_prerelease=False, current=__version__):
    channel = "stable and preview" if include_prerelease else "non-prerelease"
    lines = ["MOXYSHELL UPDATE CHECK — read-only", f"Running version: {current}",
             f"Channel: {channel} | Latest 30 GitHub releases only"]
    if release is None:
        lines.append("No eligible published release in the checked page.")
    else:
        lines.append(f"Highest eligible published version: {release.version}")
        current_key, available_key = version_key(current), version_key(release.version)
        if available_key > current_key:
            lines.append("Newer published release available.")
        elif available_key == current_key:
            lines.append("Running version matches the highest eligible release.")
        else:
            lines.append("Running version is newer than the highest eligible release.")
        lines.append(f"Release: {RELEASES}/tag/v{release.version}")
        if release.wheel:
            lines.append(f"Published wheel: {release.wheel}")
            lines.append(f"GitHub-reported SHA-256: {release.sha256 or 'not available'}")
        else:
            lines.append("No matching uploaded wheel reported.")
    lines.append("No download, installation or code execution performed.")
    lines.append("Repository metadata and checksums are not independently authenticated build provenance.")
    return "\n".join(lines)


def check(*, include_prerelease=False):
    return render(select_release(fetch_releases(), include_prerelease=include_prerelease),
                  include_prerelease=include_prerelease)

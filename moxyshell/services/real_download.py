"""Explicit HTTPS file retrieval; independent of virtual downloads and AI."""
import hashlib
import http.client
import math
import os
import re
import stat
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from urllib.parse import urlsplit

from moxyshell import __version__
from moxyshell.services.workspace_scope import WorkspaceScope
from moxyshell.services.ai_gateway import AIError

MIB = 1024 * 1024
DEFAULT_MAX_MIB = 100
MAX_MIB = 512
CHUNK = 64 * 1024


class DownloadError(ValueError):
    """Safe, user-facing transfer failure."""


@dataclass(frozen=True)
class DownloadResult:
    path: Path
    size: int
    sha256: str
    elapsed: float


def validate_url(url):
    if (not isinstance(url, str) or not 1 <= len(url) <= 4096
            or any(not 33 <= ord(c) <= 126 for c in url)
            or "\\" in url or "#" in url):
        raise DownloadError("Use an ASCII HTTPS URL without a fragment")
    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port
    except ValueError:
        raise DownloadError("Invalid HTTPS URL") from None
    if (parts.scheme != "https" or not host or parts.username is not None
            or parts.password is not None or port == 0):
        raise DownloadError("Use HTTPS without embedded credentials")
    # http.client accepts origin-form paths; never allow an absolute request target.
    target = parts.path or "/"
    if not target.startswith("/") or target.startswith("//"):
        raise DownloadError("Invalid HTTPS request path")
    if parts.query:
        target += "?" + parts.query
    return host, port or 443, target


def _destination(output):
    path = Path(output)
    name = path.name
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", name, re.ASCII)
            or name.endswith(".") or PureWindowsPath(name).is_reserved()):
        raise DownloadError("Use a portable output filename (letters, digits, dots, underscores, hyphens)")
    scope = WorkspaceScope.prepare(path.parent)
    dest = scope.directory / name
    _require_absent(dest)
    return scope, dest


def _require_absent(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return
    raise DownloadError("Destination already exists; no overwrite permitted")


def _size(response, limit, expected):
    lengths = response.headers.get_all("Content-Length", [])
    encodings = response.headers.get_all("Content-Encoding", [])
    transfers = response.headers.get_all("Transfer-Encoding", [])
    if encodings and (len(encodings) != 1 or encodings[0].strip().lower() != "identity"):
        raise DownloadError("Encoded HTTP bodies are not supported")
    if transfers and (len(transfers) != 1 or transfers[0].strip().lower() != "chunked" or not response.chunked or lengths):
        raise DownloadError("Unsupported or ambiguous HTTP transfer framing")
    if lengths:
        if len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,20}", lengths[0].strip(), re.ASCII):
            raise DownloadError("Invalid or ambiguous Content-Length")
        size = int(lengths[0].strip())
        if size > limit:
            raise DownloadError("Download exceeds configured size limit")
        return size
    if not transfers and expected is None:
        raise DownloadError("Unframed response requires an expected SHA-256")
    return None


def _identity(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise DownloadError("Download staging file changed")
    return info.st_dev, info.st_ino


def retrieve(url, output, *, sha256=None, max_mib=DEFAULT_MAX_MIB, timeout=30,
             deadline=300, progress=None):
    """Download into staging, then publish by exclusive hard link after validation.

    Use trusted local directories. The deadline is checked between reads; DNS,
    HTTP header parsing and individual blocking operations can exceed it.
    """
    conn = None
    staging = None
    identity = None
    scope = None
    try:
        host, port, target = validate_url(url)
        if sha256 is not None and (not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", sha256)):
            raise DownloadError("Expected SHA-256 must be exactly 64 hexadecimal characters")
        if type(max_mib) is not int or not 1 <= max_mib <= MAX_MIB:
            raise DownloadError("Size limit must be 1–512 MiB")
        for value, maximum in ((timeout, 120), (deadline, 1800)):
            if type(value) not in (int, float) or not math.isfinite(value) or not 1 <= value <= maximum:
                raise DownloadError("Invalid timeout or transfer deadline")
        scope, dest = _destination(output)
        limit = max_mib * MIB
        start = time.monotonic()
        def check_time():
            now = time.monotonic()
            if now - start >= deadline:
                raise DownloadError("Download transfer deadline exceeded")
            return now - start

        # Default HTTPSConnection context verifies certificates and hostnames.
        # Direct user-selected endpoint; no proxies, credentials, cookies or redirects.
        conn = http.client.HTTPSConnection(host, port, timeout=min(timeout, deadline))
        conn.request("GET", target, headers={"User-Agent": f"MOXYSHELL/{__version__}",
                                            "Accept-Encoding": "identity"})
        with conn.getresponse() as response:
            check_time()
            if response.status != 200:
                raise DownloadError(f"HTTPS server returned status {response.status}; only 200 is accepted (no redirects)")
            declared = _size(response, limit, sha256)
            scope.revalidate()
            _require_absent(dest)
            fd, name = tempfile.mkstemp(prefix=".moxy-download-", suffix=".part", dir=scope.directory)
            staging = Path(name)
            with os.fdopen(fd, "wb") as file:
                info = os.fstat(file.fileno())
                identity = (info.st_dev, info.st_ino)
                digest = hashlib.sha256()
                size = 0
                while True:
                    check_time()
                    block = response.read1(min(CHUNK, limit - size + 1))
                    elapsed = check_time()
                    if not block:
                        break
                    size += len(block)
                    if size > limit or (declared is not None and size > declared):
                        raise DownloadError("Download exceeds declared or configured size")
                    file.write(block)
                    digest.update(block)
                    if progress is not None:
                        progress(size, declared, elapsed)
                if declared is not None and size != declared:
                    raise DownloadError("Incomplete response: Content-Length mismatch")
                actual = digest.hexdigest()
                if sha256 is not None and actual != sha256.lower():
                    raise DownloadError("SHA-256 mismatch; destination not created")
                file.flush()
                os.fsync(file.fileno())
        check_time()
        scope.revalidate()
        if _identity(staging) != identity:
            raise DownloadError("Download staging file changed")
        # Atomic no-overwrite publication on local filesystems supporting hard links.
        # No rename/replace fallback that might overwrite an existing path.
        try:
            os.link(staging, dest)
        except FileExistsError:
            raise DownloadError("Destination already exists; no overwrite permitted") from None
        except OSError:
            raise DownloadError("Could not publish verified file; destination must support hard links") from None
        return DownloadResult(dest, size, actual, time.monotonic() - start)
    except DownloadError:
        raise
    except AIError:
        raise DownloadError("Destination directory is missing, linked or changed") from None
    except (OSError, http.client.HTTPException, ValueError, OverflowError):
        raise DownloadError("HTTPS transfer or local file operation failed") from None
    finally:
        if conn is not None:
            try:
                conn.close()
            except OSError:
                pass
        if staging is not None:
            try:
                scope.revalidate()
                if identity is None or _identity(staging) != identity:
                    raise DownloadError("Staging file changed")
                staging.unlink()
            except (OSError, AIError, DownloadError):
                # Refuse to unlink an unverified path even on error.
                print("Download warning: staging file cleanup could not be confirmed; inspect the selected directory.", file=sys.stderr)


class Progress:
    """Numeric-only, throttled progress on an interactive stderr."""
    def __init__(self):
        self.last = -1.0

    def __call__(self, size, total, elapsed):
        if not sys.stderr.isatty() or elapsed - self.last < 0.25:
            return
        self.last = elapsed
        amount = f"{size:,} bytes" if total is None else f"{size:,}/{total:,} bytes"
        print(f"Downloading: {amount} | {size / max(elapsed, 0.001) / MIB:.2f} MiB/s",
              file=sys.stderr, flush=True)

"""Offline distribution consistency checks; no extraction or execution."""
import ast
import base64
import configparser
import csv
import hashlib
import io
import re
import stat
import tarfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path

MAX_ARCHIVE = 32 * 1024 * 1024
MAX_FILE = 8 * 1024 * 1024
MAX_ENTRIES = 4096
_SAFE = re.compile(r"[A-Za-z0-9_.-]+", re.ASCII)


class IntegrityError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise IntegrityError(message)


def _safe_name(name):
    require(isinstance(name, str) and len(name) <= 512 and
            all(_SAFE.fullmatch(p) and p not in (".", "..") for p in name.split("/")),
            "Unsafe distribution archive path")
    return name


def _put(files, seen, name, size, reader, total):
    _safe_name(name)
    require(name.casefold() not in seen, "Duplicate or case-colliding archive member")
    seen.add(name.casefold())
    require(0 <= size <= MAX_FILE and total + size <= MAX_ARCHIVE, "Archive exceeds expanded size limit")
    data = reader(size + 1)
    require(len(data) == size, "Archive member size mismatch")
    files[name] = data
    return total + size


def read_wheel(path):
    files, seen, total = {}, set(), 0
    require(path.stat().st_size <= MAX_ARCHIVE, "Wheel exceeds archive size limit")
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        require(len(entries) <= MAX_ENTRIES, "Too many wheel entries")
        for info in entries:
            mode = stat.S_IFMT(info.external_attr >> 16)
            require(not info.is_dir() and mode in (0, stat.S_IFREG), "Non-regular wheel member")
            with archive.open(info) as file:
                total = _put(files, seen, info.filename, info.file_size, file.read, total)
    return files


def read_sdist(path, prefix):
    files, seen, total = {}, set(), 0
    require(path.stat().st_size <= MAX_ARCHIVE, "Source archive exceeds size limit")
    with tarfile.open(path, "r:gz") as archive:
        for index, member in enumerate(archive):
            require(index < MAX_ENTRIES, "Too many source archive entries")
            name = _safe_name(member.name)
            require(name == prefix or name.startswith(prefix + "/"), "Unexpected source archive root")
            if member.isdir():
                require(name.casefold() not in seen, "Duplicate archive directory")
                seen.add(name.casefold())
                continue
            require(member.isreg() and not member.issparse() and name != prefix, "Non-regular source archive member")
            with archive.extractfile(member) as file:
                total = _put(files, seen, name, member.size, file.read, total)
    return {name[len(prefix)+1:]: data for name, data in files.items()}


def verify_record(files, record_name):
    require(record_name in files, "Missing wheel RECORD")
    rows = {}
    for row in csv.reader(io.StringIO(files[record_name].decode("utf-8"), newline=""), strict=True):
        require(len(row) == 3 and row[0] not in rows, "Invalid or duplicate RECORD row")
        rows[row[0]] = row[1:]
    require(set(rows) == set(files), "Wheel RECORD membership mismatch")
    for name, data in files.items():
        if name == record_name:
            require(rows[name] == ["", ""], "RECORD must not hash itself")
        else:
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode("ascii").rstrip("=")
            require(rows[name] == ["sha256=" + digest, str(len(data))], "Wheel RECORD hash or size mismatch")


def _metadata(data, version):
    meta = BytesParser().parsebytes(data)
    for key, expected in (("Name", "moxyshell"), ("Version", version), ("License-Expression", "MIT")):
        require(meta.get_all(key) == [expected], "Unexpected distribution metadata: " + key)
    require(not meta.get_all("Requires-Dist"), "Unexpected runtime dependency")


def _source_files(root):
    required = ["README.md", "CONTRIBUTING.md", "CHANGELOG.md", "LICENSE", "main.py",
                "MANIFEST.in", "pyproject.toml", "scripts/verify_installation.py",
                "assets/moxyshell-fox.svg"]
    required.extend(p.relative_to(root).as_posix() for p in (root / "moxyshell").rglob("*.py"))
    required.append("moxyshell/services/mozkit/presets.toml")
    for folder, glob in (("docs", "*.md"), ("tests", "*.py")):
        required.extend(p.relative_to(root).as_posix() for p in (root / folder).rglob(glob))
    require(len(required) <= MAX_ENTRIES, "Too many expected source files")
    result = {}
    total = 0
    for name in required:
        _safe_name(name)
        path = root / name
        require(path.is_file() and not path.is_symlink(), "Required source file missing or linked: " + name)
        with path.open("rb") as file:
            data = file.read(MAX_FILE + 1)
        total += len(data)
        require(len(data) <= MAX_FILE and total <= MAX_ARCHIVE, "Source data exceeds size limit")
        result[name] = data
    require("moxyshell/cli.py" in result and "moxyshell/__init__.py" in result, "Invalid MOXYSHELL source tree")
    return result


def verify(directory, source):
    """Verify known MOXYSHELL distribution format against the selected source tree."""
    try:
        return _verify(Path(directory), Path(source))
    except (OSError, ValueError, KeyError, UnicodeError, tarfile.TarError, zipfile.BadZipFile, csv.Error, configparser.Error, RuntimeError):
        raise IntegrityError("Could not read or validate distribution files") from None


def source_version(expected):
    """Read the version from selected source bytes, without importing them."""
    config = tomllib.loads(expected["pyproject.toml"].decode("utf-8-sig"))
    project = config["project"]
    require(project["name"] == "moxyshell", "Unexpected project name")
    require("version" not in project and project.get("dynamic") == ["version"]
            and config["tool"]["setuptools"]["dynamic"]["version"] == {
                "attr": "moxyshell.__version__"},
            "Unexpected project version configuration")
    try:
        tree = ast.parse(expected["moxyshell/__init__.py"].decode("utf-8-sig"))
    except SyntaxError:
        raise IntegrityError("Invalid package version declaration") from None
    assignments = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Name) and node.id == "__version__"
        and isinstance(node.ctx, (ast.Store, ast.Del))
    ]
    declarations = [
        node.value.value for node in tree.body
        if isinstance(node, ast.Assign) and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "__version__"
        and isinstance(node.value, ast.Constant) and type(node.value.value) is str
    ]
    require(len(assignments) == 1 and len(declarations) == 1
            and re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:(?:a|b|rc)(0|[1-9][0-9]*))?",
                             declarations[0]),
            "Expected a single literal canonical MAJOR.MINOR.PATCH version with optional a/b/rc suffix")
    return declarations[0]


def _verify(directory, root):
    expected = _source_files(root)
    version = source_version(expected)
    prefix = f"moxyshell-{version}"
    wheel = directory / (prefix + "-py3-none-any.whl")
    sdist = directory / (prefix + ".tar.gz")
    require(set(directory.glob("*.whl")) == {wheel} and set(directory.glob("*.tar.gz")) == {sdist},
            "Expected exactly one matching wheel and source archive")
    for path in (wheel, sdist):
        require(path.is_file() and not path.is_symlink(), "Distribution missing or linked")
    package = {name: data for name, data in expected.items() if name.startswith("moxyshell/")}
    dist_info = prefix + ".dist-info/"
    wheel_files = read_wheel(wheel)
    verify_record(wheel_files, dist_info + "RECORD")
    metadata_names = {"METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD", "licenses/LICENSE"}
    require(set(wheel_files) == set(package) | {dist_info + name for name in metadata_names},
            "Unexpected wheel contents or missing expected files")
    for name, data in package.items():
        require(wheel_files[name] == data, "Wheel source mismatch: " + name)
    require(wheel_files[dist_info + "licenses/LICENSE"] == expected["LICENSE"], "Wheel license mismatch")
    _metadata(wheel_files[dist_info + "METADATA"], version)
    wheel_meta = BytesParser().parsebytes(wheel_files[dist_info + "WHEEL"])
    require(wheel_meta.get_all("Tag") == ["py3-none-any"] and wheel_meta.get("Root-Is-Purelib") == "true",
            "Unexpected wheel platform or type")
    ep = configparser.ConfigParser(interpolation=None)
    ep.read_string(wheel_files[dist_info + "entry_points.txt"].decode("utf-8"))
    require(ep.sections() == ["console_scripts"] and dict(ep["console_scripts"]) == {"moxyshell": "moxyshell.cli:main"},
            "Unexpected console entry point")
    source_files = read_sdist(sdist, prefix)
    generated = {"PKG-INFO", "setup.cfg"} | {"moxyshell.egg-info/" + name for name in
        ("PKG-INFO", "SOURCES.txt", "dependency_links.txt", "entry_points.txt", "top_level.txt")}
    require(set(source_files) == set(expected) | generated, "Unexpected source archive contents or missing expected files")
    for name, data in expected.items():
        require(source_files[name] == data, "Source distribution mismatch: " + name)
    _metadata(source_files["PKG-INFO"], version)
    _metadata(source_files["moxyshell.egg-info/PKG-INFO"], version)
    require(source_files["moxyshell.egg-info/entry_points.txt"] == wheel_files[dist_info + "entry_points.txt"], "Entry point mismatch")
    return {
        "version": version,
        "wheel_files": len(wheel_files),
        "sdist_files": len(source_files),
        "sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (wheel, sdist)},
    }


def render(result):
    lines = ["MOXYSHELL DISTRIBUTION INTEGRITY",
             "Version: " + result["version"],
             f"Wheel RECORD and source consistency: PASS ({result['wheel_files']} files)",
             f"Source archive consistency: PASS ({result['sdist_files']} files)",
             "MIT license, metadata and console entry point: PASS", "", "SHA256:"]
    lines.extend(f"{digest}  {name}" for name, digest in result["sha256"].items())
    lines.append("Local consistency checks only; not a signature or proof of provenance.")
    return "\n".join(lines)

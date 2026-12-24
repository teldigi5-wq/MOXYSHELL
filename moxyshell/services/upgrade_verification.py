"""Developer-only, offline Alpha-to-candidate upgrade acceptance check."""
import argparse
import hashlib
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

from moxyshell.services import distribution_integrity as integrity

ALPHA_NAME = "moxyshell-0.1.0-py3-none-any.whl"
ALPHA_SHA256 = "55f37746696632d607b9e10eb9e9075845ccebb9a5cd86b62c6167c60e6f36c0"


class UpgradeError(Exception):
    """An upgrade acceptance check did not complete."""


def require(condition, message):
    if not condition:
        raise UpgradeError(message)


def verified_copy(source, destination, expected_digest):
    """Stage only bounded, checksum-matching local wheel bytes."""
    require(source.is_file() and not source.is_symlink(), "Wheel missing or linked")
    with source.open("rb") as stream:
        data = stream.read(integrity.MAX_ARCHIVE + 1)
    require(len(data) <= integrity.MAX_ARCHIVE, "Wheel exceeds size limit")
    require(hashlib.sha256(data).hexdigest() == expected_digest, "Wheel checksum mismatch")
    with destination.open("xb") as stream:
        stream.write(data)


def isolated_env(home, original):
    # Remove interpreter, package manager and application overrides. Retain
    # ordinary OS environment needed by the host Python and native launcher.
    env = {
        key: value for key, value in original.items()
        if not key.upper().startswith(("PYTHON", "PIP_", "MOXYSHELL_"))
        and key.upper() not in ("VIRTUAL_ENV", "__PYVENV_LAUNCHER__")
    }
    env.update(HOME=str(home), USERPROFILE=str(home),
               APPDATA=str(home / "appdata"), LOCALAPPDATA=str(home / "localappdata"),
               XDG_CONFIG_HOME=str(home / "config"), XDG_CACHE_HOME=str(home / "cache"),
               PYTHONUTF8="1", PYTHONIOENCODING="utf-8",
               PIP_CONFIG_FILE=os.devnull, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1")
    return env


def run(args, *, workspace, env, phase, stdin=None):
    result = subprocess.run(
        [str(arg) for arg in args], cwd=workspace, env=env,
        input=stdin, capture_output=True, encoding="utf-8", errors="replace",
        timeout=180,
    )
    require(result.returncode == 0, f"{phase} failed (exit {result.returncode})")
    return result.stdout


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_upgrade(alpha, directory, source):
    """Verify trusted local artifacts; execute only staged wheels in a fresh venv."""
    alpha, directory, source = map(Path, (alpha, directory, source))
    require(alpha.name == ALPHA_NAME, "Expected the original v0.1.0 alpha wheel")
    candidate = integrity.verify(directory, source)
    version = candidate["version"]
    release = re.match(r"^(\d+)\.(\d+)\.(\d+)", version)
    require(release is not None and tuple(map(int, release.groups())) > (0, 1, 0),
            "Candidate release version must be newer than the alpha")
    beta_name = f"moxyshell-{version}-py3-none-any.whl"
    beta_hash = candidate["sha256"][beta_name]

    with tempfile.TemporaryDirectory(prefix="moxyshell-upgrade-") as temp:
        root = Path(temp)
        home, workspace, venv = root / "home", root / "workspace", root / "venv"
        home.mkdir()
        workspace.mkdir()
        alpha_stage, beta_stage = root / ALPHA_NAME, root / beta_name
        verified_copy(alpha, alpha_stage, ALPHA_SHA256)
        verified_copy(directory / beta_name, beta_stage, beta_hash)
        env = isolated_env(home, os.environ)
        options = {"workspace": workspace, "env": env}
        run([sys.executable, "-I", "-m", "venv", venv], phase="Virtual environment creation", **options)
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        launcher = venv / ("Scripts/moxyshell.exe" if os.name == "nt" else "bin/moxyshell")
        cli = [python, "-I", "-m", "moxyshell"]
        install = [python, "-I", "-m", "pip", "install", "--no-index", "--no-deps",
                   "--disable-pip-version-check", "--no-input"]
        identity = (
            "import sys,moxyshell; from pathlib import Path; from importlib.metadata import version; "
            "assert Path(moxyshell.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()); "
            "assert version('moxyshell') == sys.argv[1]"
        )
        run([*install, alpha_stage], phase="Alpha installation", **options)
        run([python, "-I", "-c", identity, "0.1.0"], phase="Alpha identity check", **options)
        require(launcher.is_file(), "Alpha console entry point missing")
        require("MOXYSHELL v0.1.0" in run(cli, stdin="version\nexit\n", phase="Alpha module version", **options),
                "Alpha module version mismatch")
        token = uuid.uuid4().hex
        content, alias_value = f"upgrade-file-{token}", f"upgrade-alias-{token}"
        state = home / ".moxyshell" / "state.json"
        require(not state.exists(), "Disposable home unexpectedly contains a saved workspace")
        run(cli, stdin=f'write notes.txt "{content}"\nalias hello echo\nsave\nexit\n',
            phase="Alpha workspace save", **options)
        require(state.is_file(), "Alpha did not save workspace")
        before = digest(state)

        run([*install, "--upgrade", beta_stage], phase="Candidate upgrade", **options)
        run([python, "-I", "-c", identity, version], phase="Candidate identity check", **options)
        require(launcher.is_file(), "Candidate console entry point missing")
        run([python, "-I", "-m", "pip", "check"], phase="Dependency check", **options)
        require(run([*cli, "--version"], phase="Candidate module version", **options).strip() == f"MOXYSHELL {version}",
                "Candidate module version mismatch")
        require(digest(state) == before, "Upgrade altered persisted snapshot")
        output = run([*cli, "--virtual"],
                     stdin=f"load --yes\ncat notes.txt\nhello {alias_value}\nexit\n",
                     phase="Candidate workspace restore", **options)
        require("[COMPLETE] Workspace restored" in output, "Candidate did not restore workspace")
        require(content in output and alias_value in output, "Restored file or alias missing")
        require(digest(state) == before, "Loading altered persisted snapshot")
        return {"alpha_sha256": ALPHA_SHA256, "candidate_sha256": beta_hash,
                "candidate_version": version, "snapshot_sha256": before}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alpha", type=Path, required=True, help="Original local v0.1.0 wheel")
    parser.add_argument("--directory", type=Path, required=True, help="Verified candidate wheel and sdist directory")
    parser.add_argument("--source", type=Path, default=Path.cwd(), help="Matching trusted source checkout")
    args = parser.parse_args(argv)
    try:
        evidence = verify_upgrade(args.alpha, args.directory, args.source)
    except (UpgradeError, integrity.IntegrityError, OSError, subprocess.SubprocessError) as exc:
        print(f"Upgrade verification failed: {exc}", file=sys.stderr)
        return 1
    print("PASS: isolated Alpha-to-candidate upgrade; saved file and alias preserved.")
    for key, value in evidence.items():
        print(f"{key}: {value}")
    print("Local checks only: wheel checksums are not independently authenticated provenance.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

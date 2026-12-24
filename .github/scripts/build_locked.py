"""Build in a disposable, hash-locked developer environment (not runtime code)."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
LOCK = ROOT / ".github" / "build-requirements.txt"


def clean_environment():
    env = {
        key: value for key, value in os.environ.items()
        if not key.upper().startswith(("PIP_", "PYTHON"))
        and key.upper() not in ("VIRTUAL_ENV", "__PYVENV_LAUNCHER__")
    }
    # Ignore every pip configuration file, including global configuration.
    env["PIP_CONFIG_FILE"] = os.devnull
    env["PYTHONUTF8"] = "1"
    return env


def build():
    env = clean_environment()
    with tempfile.TemporaryDirectory(prefix="moxyshell-build-") as temp:
        venv = Path(temp) / "environment"
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

        def run(*args):
            subprocess.run([str(args[0]), *map(str, args[1:])],
                           cwd=ROOT, env=env, check=True)

        run(sys.executable, "-I", "-m", "venv", venv)
        # Force even venv-seeded packages to be replaced by hash-checked wheels.
        # Leave dependency resolution enabled: unlisted dependencies must fail.
        run(python, "-I", "-m", "pip", "install",
            "--disable-pip-version-check", "--no-input", "--no-cache-dir",
            "--index-url", "https://pypi.org/simple",
            "--require-hashes", "--only-binary=:all:", "--force-reinstall",
            "-r", LOCK)
        run(python, "-I", "-m", "pip", "check")
        # The backend must use the verified tools, not create an unpinned env.
        run(python, "-I", "-m", "build", "--no-isolation")


if __name__ == "__main__":
    build()

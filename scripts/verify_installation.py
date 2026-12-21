import os
import sys
import math
import shutil
import tempfile
import subprocess

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify_installation():

    wheels = sorted((ROOT / "dist").glob("*.whl"))

    if len(wheels) != 1:
        raise RuntimeError("Expected exactly one wheel artifact")

    with tempfile.TemporaryDirectory(
        prefix="moxyshell_ci_"
    ) as temporary:

        sandbox = Path(temporary)

        environment = sandbox / "environment"
        workspace = sandbox / "workspace"
        home = sandbox / "home"

        workspace.mkdir()
        home.mkdir()

        env = os.environ.copy()

        for variable in (
            "PYTHONPATH",
            "PYTHONHOME",
            "VIRTUAL_ENV",
            "__PYVENV_LAUNCHER__"
        ):
            env.pop(variable, None)

        env["HOME"] = str(home)
        env["USERPROFILE"] = str(home)
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"

        subprocess.run(
            [
                sys.executable,
                "-m", "venv",
                str(environment)
            ],
            check=True,
            env=env
        )

        if os.name == "nt":

            python = environment / "Scripts/python.exe"
            launcher = environment / "Scripts/moxyshell.exe"

        else:

            python = environment / "bin/python"
            launcher = environment / "bin/moxyshell"

        subprocess.run(
            [
                str(python),
                "-m", "pip", "install",
                "--no-index",
                "--no-deps",
                str(wheels[0])
            ],
            check=True,
            cwd=workspace,
            env=env
        )

        assert launcher.is_file()

        check = """
import sys

from pathlib import Path
from importlib.metadata import version

import moxyshell

from moxyshell.core.shell import MoxyShell
from moxyshell.services.state import StateStore

assert Path(moxyshell.__file__).resolve().is_relative_to(
    Path(sys.prefix).resolve()
)

assert version("moxyshell") == "0.1.0"

assert len(MoxyShell().registry.list_commands()) == 58

assert StateStore.DEFAULT_PATH == (
    Path.home() / ".moxyshell" / "state.json"
)

assert not StateStore().exists()

print("[PASS] Installed package identity")
print("[PASS] All 58 commands registered")
print("[PASS] Clean user state")
"""

        subprocess.run(
            [str(python), "-I", "-c", check],
            cwd=workspace,
            env=env,
            check=True
        )

        commands = "\n".join([
            "version",
            "mozkit apply developer",
            "cat /projects/mozkit-developer/main.py",
            "calc --scientific factorial(100)",
            "save",
            "exit",
            ""
        ])

        result = subprocess.run(
            [str(launcher)],
            input=commands,
            capture_output=True,
            encoding="utf-8",
            cwd=workspace,
            env=env,
            timeout=30
        )

        print(result.stdout)

        if result.stderr:
            print(result.stderr)

        assert result.returncode == 0

        expected = (
            "MOXYSHELL v0.1.0",
            "Hello, Mozilla!",
            str(math.factorial(100)),
            "[COMPLETE] Workspace saved",
            "Goodbye, explorer!"
        )

        for text in expected:
            assert text in result.stdout, text

        assert (
            home / ".moxyshell" / "state.json"
        ).is_file()

        print("[PASS] Installed CLI smoke tests")

        shutil.copytree(
            ROOT / "tests",
            workspace / "tests",
            ignore=shutil.ignore_patterns(
                "__pycache__", "*.pyc"
            )
        )

        subprocess.run(
            [
                str(python),
                "-X", "utf8",
                "-I",
                "-m", "unittest",
                "discover", "-s", "tests", "-q"
            ],
            cwd=workspace,
            env=env,
            check=True,
            timeout=180
        )

        print("[COMPLETE] Clean installation tests passed")


if __name__ == "__main__":
    verify_installation()

"""Source-only regression tests for the Python gates in the candidate workflow."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "attested-candidate.yml"


def gate(name):
    """Extract the exact inline Python block under a uniquely named workflow step."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    step = "      - name: " + name
    starts = [i for i, line in enumerate(lines) if line == step]
    if len(starts) != 1:
        raise AssertionError(f"Expected one workflow step: {name}")
    block = []
    for line in lines[starts[0] + 1:]:
        if line.startswith("      - name: "):
            break
        block.append(line)
    opener, closer = "          python3 -I - <<'PY'", "          PY"
    if block.count(opener) != 1 or block.count(closer) != 1:
        raise AssertionError(f"Expected one Python heredoc: {name}")
    start, end = block.index(opener), block.index(closer)
    if start >= end:
        raise AssertionError(f"Invalid Python heredoc: {name}")
    code = block[start + 1:end]
    if any(line and not line.startswith("          ") for line in code):
        raise AssertionError(f"Invalid indentation: {name}")
    return "\n".join(line[10:] for line in code) + "\n"



class CandidateGates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.commit = "a" * 40
        self.env = {
            "GITHUB_REPOSITORY": "teldigi5-wq/MOXYSHELL",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_SHA": self.commit,
            "EXPECTED_SHA": self.commit,
        }

    def check(self, name, *, success=True, **variables):
        result = subprocess.run(
            [sys.executable, "-I", "-c", gate(name)], cwd=self.root,
            env={**os.environ, **self.env, **variables}, capture_output=True,
            text=True, timeout=20,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout

    def prepare(self, folder="candidate"):
        root = self.root / folder
        root.mkdir()
        wheel = root / "moxyshell-0.2.0b1-py3-none-any.whl"
        sdist = root / "moxyshell-0.2.0b1.tar.gz"
        wheel.write_bytes(b"synthetic wheel")
        sdist.write_bytes(b"synthetic sdist")
        return wheel, sdist

    def hashes(self, wheel, sdist):
        return {"WHEEL_SHA": hashlib.sha256(wheel.read_bytes()).hexdigest(),
                "SDIST_SHA": hashlib.sha256(sdist.read_bytes()).hexdigest()}

    def test_reviewed_main_accepted(self):
        self.check("Require reviewed official main commit")

    def test_wrong_repository_ref_event_or_commit_refused(self):
        for key, value in (("GITHUB_REPOSITORY", "different/repo"),
                           ("GITHUB_REF", "refs/heads/feature"),
                           ("GITHUB_EVENT_NAME", "pull_request"),
                           ("EXPECTED_SHA", "b" * 40),
                           ("EXPECTED_SHA", "invalid")):
            with self.subTest(key=key, value=value):
                self.check("Require reviewed official main commit", success=False, **{key: value})

    def test_hash_output_matches_exact_files(self):
        wheel, sdist = self.prepare("dist")
        path = self.root / "outputs"
        # Relative path works consistently with Bash on Windows and Linux.
        self.check("Record exact candidate hashes", GITHUB_OUTPUT="outputs")
        expected = self.hashes(wheel, sdist)
        self.assertEqual(path.read_text().splitlines(), [
            "wheel_sha=" + expected["WHEEL_SHA"], "sdist_sha=" + expected["SDIST_SHA"]
        ])

    def test_extra_wheel_refused_before_upload(self):
        self.prepare("dist")
        (self.root / "dist" / "extra.whl").write_bytes(b"other")
        self.check("Record exact candidate hashes", success=False, GITHUB_OUTPUT="outputs")
        self.assertFalse((self.root / "outputs").exists())

    def test_exact_pair_accepted(self):
        wheel, sdist = self.prepare()
        self.check("Check artifact identity before attesting", **self.hashes(wheel, sdist))

    def test_tampered_wheel_refused(self):
        wheel, sdist = self.prepare()
        expected = self.hashes(wheel, sdist)
        wheel.write_bytes(b"tampered")
        self.check("Check artifact identity before attesting", success=False, **expected)

    def test_tampered_sdist_refused(self):
        wheel, sdist = self.prepare()
        expected = self.hashes(wheel, sdist)
        sdist.write_bytes(b"tampered")
        self.check("Check artifact identity before attesting", success=False, **expected)

    def test_extra_or_missing_file_refused(self):
        wheel, sdist = self.prepare()
        expected = self.hashes(wheel, sdist)
        extra = self.root / "candidate" / ".unexpected"
        extra.write_bytes(b"other")
        self.check("Check artifact identity before attesting", success=False, **expected)
        extra.unlink()
        sdist.unlink()
        self.check("Check artifact identity before attesting", success=False, **expected)

    def test_invalid_hash_refused(self):
        self.prepare()
        self.check("Check artifact identity before attesting", success=False,
                   WHEEL_SHA="malformed", SDIST_SHA="0" * 64)


if __name__ == "__main__":
    unittest.main()

# Development milestones and verification

[Back to MOXYSHELL](../README.md) | [Release gates](PRODUCTION_READINESS.md)

Historical results are scoped to the commits and environments cited below. They do not establish current platform support or production readiness.

## Validated development milestones

These are development checkpoints, not a new published release or a
production-readiness claim. See the [full release gates](PRODUCTION_READINESS.md).

| Milestone | Verified evidence |
| --- | --- |
| Web extraction and recovery | [PR #37](https://github.com/teldigi5-wq/MOXYSHELL/pull/37): Windows 1,186 tests discovered (6 skipped), four hosted CI jobs passed; navigation noise reduced and crawl failure reasons reported |
| Secure same-origin redirects | [PR #38](https://github.com/teldigi5-wq/MOXYSHELL/pull/38): Windows 1,196 tests discovered (6 skipped), four hosted CI jobs passed, five Python.org pages indexed with zero failures |
| Simplified search experience | [PR #39](https://github.com/teldigi5-wq/MOXYSHELL/pull/39): Windows 1,207 tests discovered (6 skipped), four hosted CI jobs passed, default Wikipedia, managed crawl and offline search verified |
| Lean CLI startup | [PR #40](https://github.com/teldigi5-wq/MOXYSHELL/pull/40): Windows 1,210 tests discovered (6 skipped), all four CI jobs passed |
| Offline FTS5 and native root mode | [PR #41](https://github.com/teldigi5-wq/MOXYSHELL/pull/41): Windows 1,225 tests discovered (6 skipped), all four CI jobs passed, live offline search and Administrator token verified |
| Selectable native shells | [PR #42](https://github.com/teldigi5-wq/MOXYSHELL/pull/42): Windows 1,234 tests discovered (6 skipped), all four CI jobs passed; live CMD and Windows PowerShell verified |
| OS-native detection and fallback | [PR #43](https://github.com/teldigi5-wq/MOXYSHELL/pull/43): Windows 1,236 tests discovered, 1,230 passed, 6 skipped; all four CI jobs passed |
| Consolidated beta candidate on `main` | PRs #43, #35, #34, #33, #32 and #31 merged after refreshed CI; final commit `9e1dcda` matched the owner-tested source tree and [main CI run 51049404391](https://github.com/teldigi5-wq/MOXYSHELL/actions/runs/51049404391) passed all four jobs including distribution build, integrity and clean wheel-install checks |

## Testing

Run the complete regression suite:

```bash
python -m unittest discover -s tests -v
```

Post-alpha integration baseline (commit [e44a6f8](https://github.com/teldigi5-wq/MOXYSHELL/commit/e44a6f8170f0519caa6bc9b417a495e259b61af8), before beta preparation):

| Metric | Windows local |
| --- | ---: |
| Tests discovered | 1100 |
| Passed | 1094 |
| Skipped | 6 |
| Failures or errors | 0 |

All four automatic CI jobs also passed in [integration main CI](https://github.com/teldigi5-wq/MOXYSHELL/actions/runs/50967536995).
These are historical baseline results; new beta changes require their own
source, package and platform verification.

## Continuous Integration

GitHub Actions uses the following CI policy:

| Platform | Python 3.11 | Python 3.12 |
| --- | --- | --- |
| Windows | Automatic | Automatic |
| Ubuntu | Automatic | Automatic |
| macOS | Manual opt-in | Manual opt-in |

Automatic CI runs on pull requests and pushes to main, rather than on
every feature-branch push as well as its pull request. To run all six jobs,
use the workflow's manual Run workflow option with include_macos enabled
on the candidate branch. Current macOS validation is deferred, not
counted as passing.

Historically, all six jobs passed in [CI run #2](https://github.com/teldigi5-wq/MOXYSHELL/actions/runs/50757217470).

Each job validates Python syntax, runs the source test suite,
builds and verifies Python distributions against source, installs the wheel
in an isolated environment and repeats the complete regression suite.

## Development Roadmap

| Milestone | Scope | Status |
| --- | --- | --- |
| M1: v0.1.0 Alpha | 58 virtual commands, MoxyAI, MozKit, calculator, themes, persistence and packaging | Published |
| M2: Post-alpha integration | Host diagnostics, native shell, AI profiles and chat, local/cloud providers, approval-controlled actions, audits and text files | Integrated into main |
| M3: Reliability hardening | Bounded input and storage, safe display, calculator and state-file protections, version and distribution consistency | Integrated; further review pending |
| M4: v0.2.0 Beta 1 | Prerelease versioning, package verification, upgrade testing, security review and compatibility checks | In preparation; not published |
| M5: Release candidate | Resolve beta feedback, run performance and recovery checks, final security and platform review | Planned |
| M6: v1.0.0 Stable | Defined supported platforms, compatibility/support policy, reviewed release and verified artifacts | Planned; no date or production guarantee |

### M4 development increments

| Increment | Scope | Status |
| --- | --- | --- |
| M4.1 | Direct HTTPS download, size limits, checksum, exclusive publication | Windows live HTTPS and four-job CI passed on PR #32 |
| M4.2 | Read-only CPU, RAM, disk, process snapshot and optional NVIDIA GPU | Windows/RTX 4050 live probes and four-job CI passed on PR #33 |
| M4.3 | Explicit SearXNG search, HTTPS source reading and approval-controlled AI summaries | Public HTTPS and local AI summary verified; SearXNG port unreachable in owner test; live search pending |
| M4.3a | Native bounded crawl and offline keyword index | Windows live crawl and offline search verified on 59f37af; hosted CI verification pending |
| M4.3b | Keyless Wikipedia search and improved offline relevance; additional providers, extraction and health checks | First adapter implemented; live verification pending |
| M4.3c | Multi-source AI research with reviewed source sharing | Planned |
| M4.4 | Approved AI system information tools | Planned |
| M4.5 | Scoped coding assistance and reviewable file changes | Planned |
| M4.6 | Approval-controlled automation | Planned |
| M4.7 | Security review, reliability and release acceptance | Planned |

### Beta 1 acceptance checklist

- [x] Integrated Windows/Ubuntu baseline passed (Python 3.11 and 3.12).
- [x] Prepare a canonical beta version and prerelease integrity tests.
- [x] Consolidated candidate CI, build integrity and clean wheel installation passed
  on Windows and Ubuntu (main run 51049404391).
- [x] Local Windows main source archive and source-derived wheel built offline;
  integrity passed (wheel 92 files, source archive 183 files); separate clean
  venv installed the wheel and passed version, package identity and CLI smoke.
- [x] Direct offline source-distribution installation in an empty Windows venv with pre-provisioned build tooling passed for the combined security/onboarding tree. See [method and limitations](PRODUCTION_READINESS.md).
- [x] Windows upgrade from the actual published v0.1.0 wheel at beta preparation commit 7c6daac preserved the original file, alias and snapshot hash.
- [x] Repeat upgrade smoke check against main candidate 9e1dcda with the local v0.1.0 wheel matching its saved SHA-256: original virtual file and alias restored, saved snapshot hash unchanged. This is local artifact consistency evidence, not fresh remote provenance verification.
- [ ] Complete independent security review and resolve release-blocking findings.
- [ ] Measure native shell behavior, interactive CPU/RAM and sustained workloads.
- [ ] Run macOS verification; until then, do not claim current macOS validation.
- [ ] Review known limitations, compatibility and release notes.
- [ ] Obtain explicit owner approval before tagging or publishing.

See the [detailed production-readiness roadmap](PRODUCTION_READINESS.md)
for evidence requirements and the [security policy](SECURITY.md) for
trust boundaries. Completion of a feature is not equivalent to a stability
or security certification.

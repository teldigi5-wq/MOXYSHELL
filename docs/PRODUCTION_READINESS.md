# Production readiness roadmap

The public v0.1.0 release is an alpha virtual terminal, not an operating
system shell or a security sandbox for arbitrary code. This roadmap defines
the work needed before describing a later release as stable for its intended
scope: educational and offline virtual-shell productivity plus explicit
native shell handoff and approval-controlled AI assistance.

## Milestones and acceptance

| Stage | Status | Exit evidence |
| --- | --- | --- |
| M1 â€” Alpha | Published | v0.1.0 historical six-job CI and installed wheel |
| M2 â€” Post-alpha features | Integrated | PR #30, main commit e44a6f8, four-job CI run 50967536995; local Windows 1094 passed / 6 skipped |
| M3 â€” Hardening | Integrated baseline | Regression coverage for resource, display, numerical and state boundaries; residual risks remain |
| M4 â€” Beta 1 | In preparation | Candidate CI, artifact and upgrade checks, independent security review, measured reliability and documented support limits |
| M5 â€” Release candidate | Planned | Beta feedback triaged, high-severity blockers resolved, compatibility and recovery evidence, reproducible release process |
| M6 â€” Stable | Planned | Reviewed support/compatibility policy, platform-specific acceptance, signed or otherwise authenticated release evidence and owner approval |

Do not infer completion percentages or production readiness from the number
of tests. Mark a gate complete only when the corresponding evidence is
recorded for the candidate commit.

### Core terminal priorities for Beta 1

Optional web/research extensions are on hold; the merged basic search tools
remain available. Complete the core milestones in this order:

| Priority | Milestone | Acceptance evidence |
| --- | --- | --- |
| Critical | Native shell reliability | Real Windows, Ubuntu and macOS launch/exit, working directory, inherited environment, Ctrl+C recovery, resize and interactive profile behavior; explicit root authorization/cancellation |
| Critical | Startup and responsiveness | Reproducible fresh-process and interactive startup measurements, no unrelated virtual-session initialization in native mode, documented resource use |
| High | Completion and suggestions | Usable native-shell completion through the actual shell; virtual completion and AI-preview regression tests, no implicit execution |
| High | Local AI coding assistance | Successful local model configuration and text/file previews, bounded failure recovery, explicit approval for edits, secrets excluded from shared inputs |
| High | Install and upgrade | Verified distributions and clean installations, upgrade preservation, authenticated release and opt-in update workflow |

The current native candidate adds an optional compact startup banner,
preserves the existing full banner and real-system warning, and removes
virtual-session construction from native startup. Real unprivileged shell
handoff smoke tests exercise inherited stdin/stdout, directory, environment
and exit code on the actual OS. These tests use pipes and directly call the
native launcher, not the interactive CLI; they cannot establish terminal
job control, resize, Ctrl+C or profile integration. Windows CMD and Windows
PowerShell passed locally; Ubuntu and macOS coverage require CI or live
owner testing. Full native acceptance remains open.

PR #51 initial CI (run 51268657673) passed both Ubuntu jobs; both Windows
jobs failed only the CMD cwd text comparison because the shell reported an
equivalent short directory alias. Owner Windows 11 passed 1,247 of 1,254
discovered tests (seven platform/optional skips) and launched compact and
full PowerShell and compact CMD. The revised smoke test requires the actual
shell to read an independently generated token from a relative file in the
expected working directory; it no longer assumes a specific path spelling.
Revised PR #51 passed all four CI jobs (run 51269582522), and owner Windows
again passed 1,247 of 1,254 discovered tests (seven skips). Merged at
`59298ad`; full interactive and macOS acceptance remain open.

PR #52 integrated shell-aware AI command previews for resolved native shell
families and a shell-family hint from normal native launches. Explicit target
selection overrides the hint; the hint may become stale in a nested shell
and does not authorize execution. Owner Windows 11 passed 1,250 of 1,257
discovered tests (seven skips); a live local model correctly suggested
`cls` from native CMD without executing it. All four PR checks passed
(run 51271559655), merged at `804cb33`, and main CI passed
(run 51272220304). Native completion remains the selected shell's
responsibility.

The context-aware virtual completion candidate uses command argument positions,
leading text-command options, alias expansions, pipeline stages and redirection
targets. It consults virtual files only, does not invoke handlers, and leaves
free-text arguments and explicit confirmation flags alone. Automated editor
tests exercise Tab input; native shell completion and live Windows/POSIX
interactive validation remain separate acceptance checks. Nine new tests
passed, along with the existing editor and pipeline integration tests.
The restricted Windows development runner discovered 1,266 tests:
1,251 passed, seven skipped, two failed and six errored in existing
download/snapshot hard-link tests. An independent temporary-file hard-link
probe returned access denied (WinError 5). No test was disabled or weakened.
Owner Windows then passed 1,259 of 1,266 discovered tests (seven skips);
live completion of a file, options, theme, command help and pipe stages
was confirmed, along with actual virtual pipeline execution. All four
PR #53 CI jobs passed (run 51275024523); merged at `5f197aa` and main CI
passed (run 51276612825). Owner's synchronized main also passed
1,259 of 1,266 tests. Full native interactive and macOS acceptance remain open.

Local AI coding assistance candidate: `ai-review` selects one bounded
code file under a workspace, uses a compatible literal loopback endpoint
only, refuses common credential paths and likely credential patterns,
and previews the complete selected source and question before SEND.
No edits, tool calls, automatic fallback or execution. Source identity
and bytes are checked before sending; advice is labelled unverified and
the user is warned if the source changes during inference. The existing
.txt-only revision workflow retains its narrower file-type boundary.
Credential screening and path checks are best-effort and the local model
server must be trusted. Fourteen new tests cover the read-only review
workflow; all fourteen passed, as did all eighteen existing revision tests.
The restricted Windows runner discovered 1,280 tests: 1,265 passed, seven
skipped, two failed and six errored in the same existing hard-link-dependent
download/snapshot tests. No checks were disabled or weakened. Owner full
suite, live local model review and fresh CI were subsequently completed:
owner Windows passed 1,273 of 1,280 discovered tests (seven skips); the
local Qwen 2.5 Coder 7B returned a review after SEND. All four PR #54 CI
jobs passed (run 51491653976); merged at `a677e7c` and main CI passed
(run 51492457609). Owner's synchronized main passed 1,273 of 1,280 tests.
The model made unsupported claims about missing tests and produced
incorrect test suggestions; technical success is not evidence of factual
review accuracy.

Evidence-aware review candidate adds up to two explicit `--context`
files, with a 16 KiB aggregate source budget and the existing per-file
and serialized prompt bounds. Each selected snapshot is screened, shown
with numbered lines and rechecked before sending. Structured findings
must refer to existing file IDs and line numbers; malformed, incomplete
or out-of-range citations are refused. References are checked for existence,
not semantic support, and the original one-file free-text command remains
compatible. No automatic file discovery, execution, edits or retries.
Seventeen new regression tests cover context selection, limits, approval,
changes and validation; all seventeen passed, alongside all fourteen
original code-review tests. The restricted Windows runner discovered 1,297
tests: 1,282 passed, seven skipped, two failed and six errored in unchanged
download/snapshot hard-link tests. No checks were weakened or disabled.
Owner Windows passed 1,290 of 1,297 discovered tests (seven skips)
and all four PR #55 CI jobs passed. The live Qwen 2.5 Coder 7B
three-file review was rejected by reference-schema validation; the actual
format violation was not captured. Do not merge based on CI alone.
The revised candidate requests structured JSON output via the compatible
endpoint, uses zero temperature and compact numbered source text (11,878
prompt characters for the reported three-file review), and adds safe
diagnostics while retaining independent client-side reference validation.
Existing single-file behavior is unchanged. Unsupported structured
responses fail closed; no retry or cloud fallback. All 45 focused review
and gateway tests passed. The restricted Windows runner discovered 1,300
tests: 1,285 passed, seven skipped, two failed and six errored in the same
unchanged hard-link-dependent tests. Fresh CI and successful owner live
context review remain required. Owner Windows subsequently passed 1,293 of
1,300 tests (seven skips), all four PR #55 jobs passed, and the structured
local review completed. The model still repeated incorrect findings;
reference existence is not factual support. PR #55 merged at `08ba9b6`;
the owner reran the full suite on synchronized main with the same result.

Local Windows launcher timing (Python 3.12, nine alternating fresh-process
samples per mode after warm-up, output redirected, host information enabled,
real OS shell resolution but final handoff stubbed): full banner median
436.3 ms (417.3-451.6 ms), compact median 175.6 ms (168.4-181.5 ms).
These measurements cover the Python launcher and banner only, not time to
the real interactive prompt or other machines.

### M4 incremental work

- M4.1: explicit real HTTPS download; verify transport framing, size bounds,
  expected hash mismatch, cancellation and destination collision handling,
  plus actual HTTPS transfer and Windows/Ubuntu CI. Owner verified a
  checksum-matched 1082-byte GitHub transfer on Windows at 37bda24;
  all four CI jobs passed in run 50971280966. No AI execution.
- M4.2: read-only host metrics (Windows/Linux CPU, RAM and optional
  processes, selected filesystem, explicit NVIDIA utility). Require
  actual host probes on both platforms and live NVIDIA verification on
  supported hardware; report unsupported data as unavailable. Owner
  verified Windows, process listing and RTX 4050 GPU/VRAM at be7a25b;
  all four CI jobs passed in run 50972229700.
- M4.3: explicit SearXNG-compatible search, bounded HTTPS text source reading
  and approval-controlled summaries. Verify live search on configured
  instance, page retrieval, AI excerpt sharing/cancellation and non-execution
  of untrusted source content. Owner verified a public HTTPS source and
  local Qwen summary with explicit approval at 6c9ef4a; all four CI jobs
  passed in run 50973369175. Live search remains pending due to an
  unreachable local port 8888 (owner TCP and independent HTTP checks failed). Source attribution is not
  fact checking.
- M4.3a: native single-origin crawl and bounded local JSON text index.
  Require deterministic network-policy, file safety and offline query tests,
  a live permitted HTTPS crawl, Windows/Ubuntu CI and artifact validation.
  Owner verified the initial Windows regression suite (1172 discovered,
  6 skipped); live crawl found an overbroad robots group restriction and no
  index was created. Group selection and missing-index diagnostics were
  corrected. Owner verified 59f37af on Windows: 1176 discovered, 6 skipped;
  4 real Python.org pages indexed from 5 attempts (1 failed, 0 blocked),
  and offline search returned cached source links. A later hardened crawl
  identified the previously failed Python.org PSF page as HTTP 301.
  No API fee, but network and storage costs remain; this is not global search.
- M4.3b: first keyless Wikipedia provider and improved offline keyword
  relevance; require live API verification and CI. Additional named search
  providers, explicit credentials/quotas, caching, health checks and richer
  extraction remain planned.
  - PR #37: extraction and crawl recovery hardening; owner Windows 1,186
    discovered / 6 skipped, all four CI jobs passed (run 51028494832).
  - PR #38: bounded same-origin redirect handling; owner Windows 1,196
    discovered / 6 skipped, five live pages indexed with no failures, all
    four CI jobs passed (run 51032118709).
  - PR #39: default keyless Wikipedia, optional managed local indexes;
    owner Windows 1,207 discovered / 6 skipped, live default search, crawl
    and offline index lookup passed; all four CI jobs passed (run 51035535368).
  - Next performance increment: defer virtual-shell and unrelated service
    imports for non-interactive commands. Paired local benchmark with a
    five-page index: nine samples per revision after warm-up; median
    fresh-process search 357.7 ms at 88e84d1 versus 297.7 ms candidate.
    These are local measurements, not online latency or a release gate.
    Owner Windows validation at 528ee96: 1,210 discovered / 6 skipped;
    version, Wikipedia and offline lookup passed. PR #40 CI run 51037730673
    completed successfully.
  - Multi-index offline search: first bounded in-memory FTS5 increment with
    exact Python fallback and JSON source validation. Persistent acceleration
    and performance measurements remain future work. Owner Windows 11 at e3cc7c2
    confirmed a live SQLite FTS5 search of one index (five pages); the full
    suite exposed a timing-dependent test when mocked crawls shared the same
    clock timestamp. Controlled timestamps and explicit tie coverage remove
    the test assumption. Owner confirmed f7108be: 1,225 discovered / 6 skipped,
    all remaining tests passed. PR #41 all four CI jobs passed (run 51042831645).
- M4.3c: reviewed multi-source evidence collection merged in PR #48.
  Owner Windows 1,244 discovered, 1,238 passed, six skipped; live
  retrieval of two selected sources succeeded. All four PR and merged
  main CI jobs passed (runs 51259764200 and 51260458339).
  Optional source-grounded synthesis merged in PR #49 (244f964); all four
  PR CI jobs and merged main CI passed (runs 51261990747 and 51263508673).
  Owner Windows on main: 1,248 discovered, 1,242 passed, six skipped;
  live local synthesis returned four referenced claims and limitations.
  Follow-up research PR #50 remains unmerged and is on hold while native
  terminal release gates take priority. AI output is unverified; citation
  identifiers are checked but factual support is not independently verified.
- Native root/administrator mode: explicit interactive `--root` through
  Windows UAC or POSIX sudo, with no elevated Python relaunch or AI execution.
  Root shell uses fixed system executables and OS authorization. Verify actual
  elevation and denied/cancelled sessions on each OS; automated tests mock
  privilege-changing calls and read-only Windows probes check API availability.
  Owner Windows 11 validation at e3cc7c2 confirmed a real Administrator
  PowerShell token. Cancellation and Linux/macOS live checks remain pending.
- Native-shell usability increment: selectable installed shells from known OS
  locations, explicit normal profile loading and optional environment-based
  native default preference. Explicit selections fail closed when unavailable;
  root remains separate with fixed executables. Thirty-two focused native/root
  tests passed in local Windows staging, including real read-only known-folder
  discovery; Windows PowerShell and CMD paths resolved, standard MSI pwsh was
  not installed. Owner Windows 11 at 83d4ec6: 1,234 tests discovered, 6 skipped,
  no failures; live CMD and Windows PowerShell launch/exit verified, unavailable
  PowerShell 7 reported correctly. PR #42 all four CI jobs passed
  (run 51045209783). Auto shell
  discovery follow-up checks known system paths before fallback, prefers
  Windows PowerShell over CMD and preserves explicit choices without fallback.
  Live profile behavior and Linux/macOS sessions remain pending. Preserve working directory, environment, signals and exit codes;
  measure performance and test terminal compatibility across operating systems.
  AI actions still require their separate approval controls.
  Owner Windows on 1e7d270: 1,236 discovered, 1,230 passed, 6 skipped. PR #43
  all four CI jobs passed (run 51046869399).
- Integration checkpoint: PRs #43, #35, #34, #33, #32 and #31 merged only
  after their updated head CI passed. `main` at 9e1dcda has no file
  differences from the owner-tested 1e7d270. All four main push CI jobs
  passed (run 51049404391), including the build, distribution integrity
  and fresh wheel installation. An additional local Windows build of the exact
  main candidate with installed build tools and no build isolation passed
  wheel RECORD/source consistency (92 files), source archive consistency
  (183 files), metadata and license validation. A fresh venv installed the
  sdist-derived wheel offline and passed CLI smoke and clean state checks.
  A separate disposable upgrade used the local Alpha wheel matching saved
  SHA-256 (not fresh remote provenance verification), then installed Beta 1
  offline: virtual file, alias and saved snapshot SHA-256 survived. A direct
  isolated sdist install, independent security review, macOS/live profile
  checks, performance and release acceptance remain pending. No beta tag or
  publication.
- Security follow-up: PR #45 passed all four Windows/Ubuntu CI jobs
  (run 51052926918). The owner confirmed live Python.org crawl and offline
  lookup succeeded; the PR merged at 0bc7441. This is targeted hardening
  and does not substitute for independent review.
- Consolidated owner Windows verification on main `4859977`: 1,238 tests
  discovered, 1,232 passed, six skipped, zero failures/errors (27.406 s).
  The updated PR #46 combined source passed all four CI jobs (run
  51054736523) before merge. This is owner-reported test evidence.
- PR #47 ranking optimization: owner Windows 1,239 discovered, 1,233
  passed, six skipped, zero failures (27.462 s); live two-index search
  returned five unique pages using FTS5. All four PR CI jobs passed
  (run 51056566294); merged at `6f71568`. Exact ranking-only performance
  evidence is in WEB_ENGINE.md.
- Direct source installation: the combined security/onboarding candidate
  (tree `2245470004e79b06955c198236527607b5f5da6e`, refreshed PR #46)
  passed an offline Windows/Python 3.12 build and distribution integrity
  check (92 wheel files, 185 source archive files). A disposable venv with
  no MOXYSHELL installed was provisioned offline with existing pip 25.0.1,
  setuptools 84.2.1, wheel 0.48.0 and packaging 26.4, then
  `pip install --no-index --no-deps --no-build-isolation <sdist>`
  built and installed directly from the verified archive. Package identity,
  version 0.2.0b1, zero runtime dependencies, pip check, console entry point,
  help and virtual workspace smoke passed. This establishes an isolated
  target install with pre-provisioned build tooling, not an online clean
  build-dependency resolution or fresh artifact provenance check.
- Offline diagnostic performance on that installed candidate: 20 fresh
  processes with host probes hidden on the local Windows test environment;
  wall time min/median/max 163.1/174.7/192.0 ms, median child CPU 125.0 ms,
  max measured child peak RAM 23.40 MiB (20/20 memory samples), zero AI
  requests. This is a local diagnostic measurement, not a comparison with
  other terminals, interactive idle, sustained workload or online latency.
  Native interactive and longer-running performance checks remain pending.
- Synthetic offline index workload on the same installed candidate:
  20 snapshots, 400 unique pages, 200 generated words per page and a
  two-term query present on 20 pages. Seven alternating in-process
  repetitions after warm-up yielded median FTS5 96.6 ms (95.4?99.0)
  versus exact Python fallback 69.1 ms (67.4?70.9). Ranked output matched
  exactly. The in-memory FTS table is rebuilt for each search; this workload
  shows that the current candidate filter is not necessarily faster.
  Benchmark dense and sparse queries, larger corpora and fresh processes
  before choosing adaptive or persistent acceleration. No online search
  performance claim follows from these synthetic measurements.

- M4.4â€“M4.7: scoped AI tools, approval-controlled
  automation, and release-quality security/reliability evidence. Each
  requires its own review and acceptance.

The Windows upgrade from the published v0.1.0 wheel to 7c6daac was confirmed
by the owner: the original file, alias and snapshot SHA-256 survived.
Repeat the upgrade verification against the final candidate.

### Beta release evidence

| Gate | Required acceptance |
| --- | --- |
| Packaging | Single version 0.2.0b1, correct metadata, zero runtime dependencies, verified wheel and sdist |
| CI | All four automatic jobs green for the same candidate commit; clean wheel install and installed regression suite |
| Upgrade | Install actual published alpha wheel in a disposable environment, create/save sample state, upgrade from verified beta wheel with no dependency downloads, load state and confirm original files and aliases survive; test clean installation separately |
| Security | Independent review of endpoint handling, prompt/data boundaries, terminal escape handling, filesystem and state races, resource limits and build dependencies; document or resolve findings before release |
| Reliability | Test normal exit, Ctrl+C, nonzero exit and native shell handoff across supported OSes; record repeated offline startup, interactive idle, and sustained workloads separately, with CPU/RAM and machine details |
| Compatibility | macOS opt-in matrix before claiming current macOS support; other untested configurations explicitly identified |
| Publication | Review notes, hashes and exact commit; owner approval before creating tags or publishing any artifact |

### Upgrade verification procedure (pending)

Use a disposable virtual environment and isolated temporary home, not a
real user's workspace. Obtain the published alpha wheel from
[its release](https://github.com/teldigi5-wq/MOXYSHELL/releases/tag/v0.1.0)
and compare its SHA-256 against the published checksum. Build the candidate
from a clean checkout and run `python -m moxyshell verify-dist --directory dist --source .`.
Install the alpha wheel locally, create a virtual text file and alias, and
save using the shell. Record the state file hash. Upgrade using
`python -m pip install --no-index --no-deps --upgrade PATH_TO_BETA_WHEEL`.
Confirm `moxyshell --version` prints 0.2.0b1, load the saved state, verify
the contents and alias, and confirm loading did not alter the persisted
snapshot. Re-save and reload in the beta if appropriate. Preserve evidence
of the commands, results and exact artifact hashes. The release's original
wheel must be used for this gate, not a newer development build wearing the
0.1.0 version.

For repeatable offline acceptance, use the developer-only verifier:

```text
python -m moxyshell.services.upgrade_verification --alpha PATH_TO_ALPHA_WHEEL --directory dist --source .
```

It verifies the candidate wheel and sdist against the trusted checkout,
requires the saved original Alpha wheel SHA-256, stages checksum-matching
wheel bytes in a disposable directory, creates an isolated home and virtual
environment, installs with no package index or dependencies, checks package
identity, installed console entry-point presence and module versions, saves a synthetic file and alias in Alpha,
then upgrades and restores them without changing the saved snapshot hash.
It never updates the user's installation, downloads packages, or uses their
saved workspace. Console launcher execution remains covered by the clean-install
CI check; this upgrade harness invokes the installed module directly. The output records both wheel digests and the snapshot
digest. This is a local compatibility test of trusted artifacts, not
authenticated remote provenance, a sandbox against hostile wheel code, or
an automatic update mechanism. Network acquisition, provenance and live
cross-platform upgrade acceptance remain separate release gates.

PR #56 implemented the local upgrade verifier. Owner Windows passed
1,301 of 1,308 discovered tests (seven skips), built the wheel and source
archive, and successfully restored the file and alias without changing the
snapshot checksum. All four CI jobs passed (run 51496948298); merged at
`bc1dc3a`.

The update-discovery candidate adds explicit `check-updates` and optional
`--include-prerelease`. It checks a fixed official GitHub API endpoint
anonymously using HTTPS, with bounded metadata, a socket timeout and elapsed
time checks between reads. The first 30 results are considered; canonical
version comparison excludes drafts, and prereleases are opt-in. Only fixed
official release links and validated matching-wheel SHA-256 metadata are
rendered. No startup polling, arbitrary URLs, redirects, download,
installation, code execution or credential access. The first step toward
an update workflow is discovery only; authenticated release provenance and
a reviewed installation mechanism remain open. Network availability,
upstream rate limits, and live owner/platform checks remain separate.

PR #57 passed 1,317 of 1,324 discovered tests (seven skips) on owner
Windows 11. Both live update checks completed: the published Alpha was
reported only after explicitly including prereleases, and the running
Beta development version was correctly identified as newer. All four
automatic CI jobs passed (run 51500461092), and PR #57 merged at
`1757588`.

The attested-candidate workflow is a developer-only, manually dispatched
release verification step, not a publication workflow. It requires the
exact reviewed official main commit, builds and verifies both packages
with read-only repository permissions, and checks the installed wheel in
an isolated environment. A separate GitHub-hosted job with attestation
permissions downloads the exact successful build artifact and checks both
SHA-256 digests against the build job outputs. It does not check out or
execute artifact code. The GitHub attestation action signs the two verified
subjects. All workflow action references are pinned to commit SHA. The nine
source-only gate tests exercise the exact inline Python checks, including
tamper, unexpected-file and wrong-commit rejection; Linux CI runs these tests.
See [candidate provenance verification](#candidate-provenance-verification).

On 24 December 2026, PR #58 passed the owner Windows regression suite
(1,317 passed of 1,324 discovered, seven skips), nine gate tests and all
four PR CI jobs (run 51517806528). It merged at
`3c094cb21c74e32de3b5e734d3601f0ba237074a`; main CI run 51518556886
also passed. Manual [candidate run 51518946571](https://github.com/teldigi5-wq/MOXYSHELL/actions/runs/51518946571),
attempt 1, succeeded in both jobs. Artifact 17739124746 contained the
two distributions; [attestation 86208743](https://github.com/teldigi5-wq/MOXYSHELL/attestations/86208743)
signed both. The owner independently verified both files with GitHub CLI
using the reviewed signer/source digest, main ref, workflow and hosted
runner constraints. The SHA-256 digests matched the signing job logs:

- Wheel: `b1c2c023631740a4228a8c7509fe7424eead5967c36958166d8c6e395abacf2c`
- Sdist: `edaa2632983e67bd35b801bc14da24a40209c34e903563f6a083e16191df5696`

A disposable wheel with its first byte flipped had digest
`f564dd8da19d61f8810c676729067107d9fbe2d1d5e27641536c974053b3a147`;
GitHub returned HTTP 404 for that digest (no matching attestation).
This is a successful negative online lookup, not an offline signature
verification test; the original wheel was not modified.

The next build-hardening candidate uses a shared
`.github/build-requirements.txt` wheel-only hash lock for both CI and the
manual release candidate. The original five verified build-tool versions
are retained; the Windows-only colorama dependency is explicitly pinned.
Hashes were checked against each version's PyPI wheel detail page (linked
in the lock). Build orchestration uses a disposable virtual environment,
removes inherited pip/Python configuration, selects the official PyPI
index, requires hashes for all resolved dependencies, force-reinstalls
locked wheels, checks installed dependencies and disables build isolation
to avoid a second unpinned dependency resolution. Ordinary CI actions
are also pinned to the already selected candidate action commits.
No build dependencies are added to MOXYSHELL's runtime requirements.
Offline tests cover wheel hash rejection, a locally available unlisted
dependency, environment cleanup and failure propagation. Hosted
hash-locked installation and a fresh candidate attestation remain
required. This does not lock the bootstrapped pip/interpreter, hosted
runner image, bundled dependencies inside a wheel, or prove that the
approved dependency bytes are safe. Independent review remains open.
No public release or tag has been created.


### Candidate provenance verification

This procedure creates candidate artifacts and signed build provenance,
not a public release or a Git tag. After the attestation workflow is
reviewed and merged, confirm the exact main commit and its successful CI.
An authorized maintainer must explicitly approve a manual run. Use a
current, trusted GitHub CLI; see [GitHub artifact attestation
documentation](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
and [CLI verification reference](https://cli.github.com/manual/gh_attestation_verify).

Replace `REVIEWED_COMMIT_SHA` with the full reviewed 40-character SHA:

```text
gh workflow run attested-candidate.yml --repo teldigi5-wq/MOXYSHELL --ref main -f expected_sha=REVIEWED_COMMIT_SHA
```

Wait for both build and attest jobs to succeed. A successful build without
the successful signing job is not sufficient. Inspect the run's commit,
workflow and job results, then download only its candidate artifact into
an empty directory. Substitute the exact run ID, commit and run attempt
from that successful run:

```text
gh run download RUN_ID --repo teldigi5-wq/MOXYSHELL --name moxyshell-candidate-REVIEWED_COMMIT_SHA-RUN_ATTEMPT --dir verified-candidate
```

Verify both artifacts independently before considering an install or
publication. Use the wheel and source archive filenames matching the
candidate version. For Beta 1:

```text
gh attestation verify verified-candidate/moxyshell-0.2.0b1-py3-none-any.whl --repo teldigi5-wq/MOXYSHELL --signer-workflow teldigi5-wq/MOXYSHELL/.github/workflows/attested-candidate.yml --signer-digest REVIEWED_COMMIT_SHA --source-ref refs/heads/main --source-digest REVIEWED_COMMIT_SHA --deny-self-hosted-runners
gh attestation verify verified-candidate/moxyshell-0.2.0b1.tar.gz --repo teldigi5-wq/MOXYSHELL --signer-workflow teldigi5-wq/MOXYSHELL/.github/workflows/attested-candidate.yml --signer-digest REVIEWED_COMMIT_SHA --source-ref refs/heads/main --source-digest REVIEWED_COMMIT_SHA --deny-self-hosted-runners
```

Both commands must exit successfully. Never replace the reviewed commit
with a value supplied by an untrusted artifact. A separate local copy
with a changed byte must fail attestation verification; never install it.
Retain the verified artifact bytes, exact reviewed source SHA, run ID,
artifact digests and verification output. Candidate artifacts expire after
seven days. A future release must publish the same verified bytes or
repeat verification of the new artifacts; do not rebuild and assume the
old attestation still applies.

Attestations establish origin and integrity under GitHub's trust model,
not absence of malware, vulnerabilities, compromised dependencies or
mistakes in the reviewed source. The release workflow does not create
tags, edit release metadata, upload public release assets or install
anything on a user's machine. A separate approval is required for release
publication. Alpha has no provenance created by this candidate workflow.

## Release gates

| Phase | Work | Acceptance evidence |
| --- | --- | --- |
| Host diagnostics | Read-only host OS, architecture, interpreter and CPU info; opt-out | Unit tests, width tests and passing cross-platform CI |
| Reliability | Bound input, virtual file sizes, transfer histories, aliases and pipeline work; handle interrupted writes and corrupt state | Boundary tests, fuzz/property tests, repeatable crash-recovery tests |
| Security | Threat model; audit parsing, numeric evaluation, terminal escape handling and persistence; verify no unintended host access | Reviewed threat model and regression tests for discovered issues |
| Quality | Static checks, coverage targets and performance/memory budgets; broaden supported Python versions and CPU architectures with real tests | CI gates and published benchmark methods |
| Distribution | Version single source of truth, release builds from verified tags, integrity and provenance, installation/upgrade instructions | Clean install/upgrade tests, verified artifacts and release checklist |
| Stability | Public beta feedback, compatibility policy, documented known limits, review of high-severity unresolved defects | Reviewed release candidate, user acceptance and documented support policy |

## Non-goals until separately reviewed

- Automatic model-driven host process execution, privilege escalation or untrusted plugin execution.
- Claims of isolation from malicious code running in the same Python process.
- Telemetry, network transfers or autonomous AI execution by default.
- Production certification based only on a test count.

Explicit native shell handoff gives the human user the operating system's
existing permissions. It is not a sandbox and the virtual resource budgets
do not constrain native commands. Any future AI-driven host actions or
integrated real filesystem tools require a separate permission design and
review before implementation.

## Current status

The v0.1.0 release is immutable for this development path: do not replace its
tag or packages. Develop the next release on reviewed branches, run the
default Windows/Ubuntu matrix and perform clean wheel installation.
macOS CI is temporarily opt-in because hosted runner jobs could not acquire
runners. Treat macOS validation as deferred for current changes; before
claiming macOS compatibility for a new release, run the full six-job matrix
on the candidate with manual workflow dispatch and include_macos enabled. Beta preparation changes the development package version only; it does not
create a tag or publish a new release.

For privacy, set `MOXYSHELL_HIDE_HOST_INFO=1` before launch to suppress
startup host diagnostics. These values are read locally for the banner,
not sent by this feature to a server.


## Command and session budgets (development)

| Budget | Limit |
| --- | ---: |
| Command length, including whitespace | 65,536 Unicode code points |
| Arguments per command or expanded stage | 4,096 |
| Expanded command token payload, including separators | 65,536 code points |
| Pipeline stages | 16 (existing limit) |
| Pipeline output | 16 MiB UTF-8 (existing limit) |
| Session history | 1,000 entries and 1,048,576 code points |
| Virtual filesystem depth (root = 0, including files) | 64 |
| Virtual filesystem nodes (root, files and directories) | 10,000 |
| Virtual filesystem storage (UTF-8 names and file contents) | 16 MiB |
| Simulated download history | 1,000 latest records |
| Saved or active aliases | 1,000 entries and 1,048,576 combined name/expansion code points |

Excessive command length is rejected before recording history. Invalid but
bounded syntax may still be recorded, as in v0.1.0. The oldest history
entries are evicted as either history budget is exceeded. Alias updates
and restored snapshots must meet the alias storage budget; old snapshots
that exceed it are rejected without changing active state.

The interactive editor discards an overlong line rather than executing
a truncated command. Ctrl+U explicitly clears the line and overflow state.
The plain input fallback still relies on Python's input() and validates
the result before execution. These limits are not a hard process-memory
cap. Live path validation and copy/move preflight enforce the same
64-level depth limit as snapshots; over-depth operations leave the tree unchanged.
Simulated download history evicts the oldest records without deleting virtual
files; history remains session-local.

The virtual filesystem additionally checks the combined UTF-8 byte size of
node names (including root) and file contents, plus the number of nodes before
growth. New files, overwrites, appends, recursive directory creation, subtree
copies and name growth via moves are preflighted; a rejected primitive does
not alter the existing tree or its timestamps. Deletion and shrinking can
free capacity. State loading validates the candidate tree before replacing
the live state. The serialized snapshot has its own 16 MiB limit; metadata
and JSON escaping can cause saving to reach that limit earlier than the
live storage quota. Capacity checks scan the virtual tree on growth, and do
not bound transient allocations, total Python RAM, native shell processes,
AI inference, or external Python code directly mutating model objects.
Multi-operation commands are not general transactions.


## Native/AI initial development gate

- Default launch remains virtual; native mode requires `--native` or an explicit
  user-configured `MOXYSHELL_DEFAULT_MODE=native` environment preference.
- Native mode requires interactive input and output and warns of real changes.
- AI requests require an explicit CLI invocation and send only the chosen prompt.
- No redirects, automatic proxy configuration, tool execution or stored credentials.
- Local HTTP or remote HTTPS only; bounded response size and per-operation timeout.
- Validate real Windows, Linux and macOS terminal behavior, local and remote
  provider compatibility, and review the security boundaries before release.

## Offline baseline measurement

Use `moxyshell benchmark --samples 5 --json` to record a fresh-process diagnostic baseline on each supported OS and Python version. The workload excludes AI requests and hides host probes. Track wall-time minimum/median/maximum, process CPU median and maximum sampled peak RAM. Do not compare mixed machines as a regression gate, or interpret peak RAM as idle RAM; interactive workloads, native subprocesses and provider inference require separate measurements. A 15-second timeout is per benchmark child, not an application-wide execution limit. No production resource thresholds have been established yet.

## Distribution integrity checks

CI verifies the wheel and source archive against the checked-out source before installing the wheel. The verifier checks exact expected file membership and bytes, wheel RECORD SHA-256 and sizes, MIT license, package version, pure-Python wheel tag, zero declared runtime dependencies, and console entry point. It rejects unexpected members, path traversal, links, case collisions and oversized members/archives without extracting or executing the distributions. Use one freshly built wheel and source archive from a trusted, unchanged source tree.

The verifier prints distribution SHA-256 digests for local comparison. It is not a malware/secret scanner, signature, authenticated provenance, SBOM, reproducibility guarantee, or proof of an uncompromised build environment. The archives and source should not be concurrently modified. Archive validation is scoped to MOXYSHELL's current setuptools distribution layout. Signed releases and broader supply-chain review remain pending.

## Security review baseline

See [security policy and trust boundaries](SECURITY.md) for the current
threat-model baseline and reporting guidance. AI display rendering visibly
escapes explicit bidirectional formatting controls without rewriting
conversation history or structured action data. This is one targeted
display-hardening measure, not a complete audit. Virtual command results,
prompt fields, interactive editor history/completions, offline assistant output
and download progress labels escape control characters at display time.
Theme styling is applied by the renderer, not supplied by command results.
Stored data and programmatic pipeline results are unchanged. Review of filesystem
race conditions, residual display spoofing and quota performance, native shell behavior,
provider privacy, dependency/build provenance and recovery remains open.

## Calculator review baseline

Both calculators use bounded AST evaluation rather than executing Python.
The basic engine preflights integer powers that provably exceed its magnitude
limit. Scientific mode uses an explicit Decimal context (round-to-nearest,
ties-to-even, fixed exponent limits, explicit domain/overflow/underflow traps),
canonicalizes zero, rejects oversized function argument lists before evaluating
them, and rejects nonzero angles that underflow during radians conversion.
Basic floating-point arithmetic and scientific trigonometry are approximate;
the bounds are not a formal numerical verification or a hard wall-time cap.


## Snapshot parser and recovery baseline

Version-1 snapshots retain the 16 MiB encoded size limit. Before decoding
JSON, a quote-aware structural scan bounds nesting to 132 levels and
structural punctuation outside quoted strings to 162,064 characters.
These limits accommodate the maximum virtual tree and alias counts; quoted
file contents do not consume the structural budget. Duplicate keys,
nonstandard JSON constants, unsupported fields and invalid UTF-8 alias
expansions are rejected. Version-1 snapshots produced by MOXYSHELL remain
compatible; manually extended snapshots with additional fields are rejected.
Validation precedes live state replacement. Regression tests cover dense and
deep malformed input, maximum valid node/alias counts and depth, escaped
strings, and a failed file fsync preserving the previous snapshot. This
does not guarantee recovery after power loss, directory metadata durability,
or protection from hostile concurrent changes to the host snapshot path.


## Snapshot file boundary

Snapshot reads reject non-regular files, multiple hard links and leaf
reparse points; compare the selected path's identity to the opened file
descriptor and check size and timestamps before and after the bounded read.
On platforms providing them, non-following and nonblocking open flags reduce
the risk of following a replaced leaf or blocking on a FIFO. Saving rejects
non-ordinary existing destinations and checks that the destination remains
unchanged immediately before atomic replacement, including when no snapshot
existed at entry. A detected conflict removes the temporary file and leaves
the competing writer's destination intact. These are best-effort checks,
not a lock or atomic compare-and-swap. Ancestor links, concurrent changes
after the final check, filesystems with weak metadata semantics, and
power-loss durability remain outside these guarantees.


## Version consistency and release gate

The package version is declared once in `moxyshell/__init__.py` as
`__version__`. Setuptools reads that attribute for package metadata.
The CLI `--version`, fresh virtual session, initial virtual version file,
offline AI context and HTTP User-Agent use the declaration. The verifier
reads the literal from the selected source without importing that source,
checks the dynamic setuptools configuration and compares both archives and
metadata against it. The verifier accepts a restricted canonical
MAJOR.MINOR.PATCH format and optional a, b or rc suffix with a
nonnegative integer (for example 0.2.0b1). Noncanonical spellings,
local versions, development and post-release suffixes remain rejected. The
installed-wheel check compares its metadata and CLI to the checkout.
Restored virtual files are user data and are not automatically rewritten
during upgrades. Existing version-1 snapshot schema and internal service
versions are separate from the package version.

The beta preparation branch declares 0.2.0b1. The existing public
v0.1.0 artifacts remain unchanged. Build into an empty distribution
directory, verify, test clean installation and upgrades, and obtain explicit
owner approval before tagging the exact verified commit or publishing.
Review release notes, public release links and README badges separately.


## Temporary CI runner policy

Automatic CI covers Python 3.11 and 3.12 on Windows and Ubuntu, on pull
requests and pushes to main. Manual workflow dispatch with include_macos
enabled adds the identical two macOS jobs; the option is false by default.
This avoids duplicate automatic feature-branch push runs and temporarily
defers macOS runner allocation. No macOS tests are removed or marked as
passed. Earlier cancelled runs and jobs remain historical evidence.
Restore automatic macOS coverage once runner availability improves, and
require current successful macOS results before advertising tested macOS
support for a later release.

# Production readiness roadmap

The public v0.1.0 release is an alpha virtual terminal, not an operating
system shell or a security sandbox for arbitrary code. This roadmap defines
the work needed before describing a later release as stable for its intended
scope: educational and offline virtual-shell productivity.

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

- Arbitrary host process execution, OS administration or untrusted plugin execution.
- Claims of isolation from malicious code running in the same Python process.
- Telemetry, network transfers or autonomous AI execution by default.
- Production certification based only on a test count.

Host filesystem integration, if requested later, needs an explicit design,
permission boundaries and a dedicated review before implementation.

## Current status

The v0.1.0 release is immutable for this development path: do not replace its
tag or packages. Develop the next release on reviewed branches, run the
existing Windows/Ubuntu/macOS matrix and perform clean wheel installation
before tagging a new version. The current changes do not update the package
version or publish a new release.

For privacy, set `MOXYSHELL_HIDE_HOST_INFO=1` before launch to suppress
startup host diagnostics. These values are read locally for the banner,
not sent by this feature to a server.

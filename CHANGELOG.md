# Changelog

## 0.2.0b1 - Beta 1 (unreleased)

### Added

- Host OS, architecture, runtime and CPU diagnostics; opt-in native shell handoff.
- AI profiles, model discovery, bounded interactive chat and compatible streaming.
- Local OpenAI-compatible endpoints (including Ollama), OpenAI, OpenRouter, Groq, Gemini and Anthropic adapters.
- Command previews, approval-controlled read-only actions, optional local audit and constrained new text-file creation/revision.
- Offline diagnostics, benchmark and distribution integrity verifier.

- Direct user-invoked HTTPS downloader with bounded size, numeric progress, optional expected SHA-256 and no-overwrite publication (M4.1 development).

- Read-only system monitor with measured CPU/RAM, filesystem capacity, optional process snapshot and explicitly invoked NVIDIA GPU/VRAM diagnostics (M4.2 development).

- Explicit SearXNG search, bounded HTTPS text retrieval and approval-controlled source-based AI summaries with local source link (M4.3 development).
- Bounded public HTTPS same-origin crawler and offline keyword search of a new local JSON index (M4.3a development), with applicable robots group selection and explicit missing-index diagnostics.
- Keyless English Wikipedia article search and coverage-first offline keyword ranking (M4.3b development).

### Hardened

- Virtual input, history, file storage, resource and numeric evaluation limits.
- Snapshot parsing and best-effort file boundary protections; display control escaping.
- Single-source versioning with canonical prerelease support; package metadata and archive consistency checks.

### Release status

- Post-alpha integration CI passed on Windows and Ubuntu (Python 3.11/3.12).
- macOS remains temporarily opt-in; current verification pending.
- Beta candidate CI, original-release upgrade verification, independent security review and extended reliability checks remain release gates.
- No release or tag has been created for this version.

## 0.1.0 - Initial release candidate

### Added

- Virtual filesystem and 58 built-in commands.
- Offline MoxyAI assistant with five personalities.
- TOML-based MozKit workspace provisioning.
- Simulated file downloads and transfer history.
- Geometric fox branding and six terminal themes.
- Command aliases, autocomplete and keyboard history.
- Local virtual workspace persistence.
- Text-processing and productivity commands.
- Pipes and output redirection.
- Interactive onboarding.
- Scientific calculator and configurable precision.
- Windows and POSIX keyboard implementations.
- Installable Python package and console entry point.
- Cross-platform build and installation CI.

### Validation

- 721 automated tests discovered.
- 716 tests passed on Windows.
- Five platform-specific tests skipped on Windows.
- Independent Windows wheel installation verified.
- All six CI configurations passed.
- Windows, Ubuntu and macOS verified.
- Python 3.11 and 3.12 verified.
- Isolated wheel installation verified across all platforms.

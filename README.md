<div align="center">

<img src="assets/moxyshell-fox.svg" alt="MOXYSHELL geometric fox mascot" width="150" />

# MOXYSHELL

### Explore. Execute. Evolve.

A cross-platform terminal project with an offline virtual shell, opt-in native shell and AI connectivity (development branch).

[![MOXYSHELL CI](https://github.com/teldigi5-wq/MOXYSHELL/actions/workflows/ci.yml/badge.svg)](https://github.com/teldigi5-wq/MOXYSHELL/actions/workflows/ci.yml)
![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
[![Public release](https://img.shields.io/badge/release-v0.1.0%20alpha-FF8D42)](https://github.com/teldigi5-wq/MOXYSHELL/releases/tag/v0.1.0)
![Development target](https://img.shields.io/badge/development-0.2.0b1-blue)
![Commands](https://img.shields.io/badge/commands-58-FF8D42)
![Dependencies](https://img.shields.io/badge/runtime_dependencies-zero-success)
![Mode](https://img.shields.io/badge/modes-virtual%20%7C%20native-success)

</div>

---

## Overview

MOXYSHELL is a Python-based virtual terminal designed for
learning, experimentation and productivity.

It combines a simulated filesystem, an offline rule-based
assistant, workspace provisioning, mathematical tools and
an interactive terminal interface in one environment.

The released v0.1.0 is a virtual terminal. Current development adds an
explicit native mode that hands control to the operating system's shell,
plus an opt-in text-only AI gateway. Virtual mode remains the default.

For authorized system administration, opt in explicitly:

```bash
python -m moxyshell --root
```

Windows requests normal UAC elevation for a separate system PowerShell window
(starting in the Windows system directory); Linux/macOS request a root Bash/Zsh
session using `sudo` and its configured policy. Already elevated sessions
can hand off directly. Denial is not bypassed, no arbitrary command arguments
are accepted, and AI tools gain no automatic privileges. This mode is
destructive-capable; type `exit` to leave. The implementation has automated
regression coverage. Owner Windows 11 validation on `e3cc7c2` confirmed an
elevated PowerShell token; Linux/macOS live elevation remains pending; all four PR #41 CI jobs passed.

**Release status:** v0.1.0 Alpha is the published release. The consolidated
`main` candidate is version 0.2.0b1 (Beta 1); it is not a published beta or a
production-ready release. See the [development stages](#development-roadmap)
and [release gates](docs/PRODUCTION_READINESS.md).

## Validated development milestones

These are development checkpoints, not a new published release or a
production-readiness claim. See the [full release gates](docs/PRODUCTION_READINESS.md).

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

## Features

### Virtual Filesystem

- File and directory management
- Linux-inspired navigation and commands
- Virtual storage inspection
- Hierarchical directory visualization
- Local filesystem state persistence

### Interactive Terminal

- Geometric fox startup logo
- Six terminal color themes
- Categorized command reference
- Command aliases
- TAB autocomplete
- Keyboard history navigation
- Interactive line editing
- Windows and POSIX keyboard backends
- Narrow-terminal rendering support
- Read-only host OS, architecture, Python runtime and logical CPU information

### MoxyAI

An offline, deterministic assistant with:

- Five assistant personalities
- Session-local conversation memory
- Context-aware filesystem assistance
- Built-in command knowledge
- Interactive conversation mode

MoxyAI is a rule-based simulation, not a trained
large language model. It does not require an external
AI service.

### MozKit

TOML-based virtual workspace provisioning.

Available presets:

- Python Developer
- Security Engineering
- Open Source Contributor

MozKit supports provisioning previews, overwrite
protection and rollback after failed operations.

### Scientific Calculator

- Arithmetic expressions
- Arbitrary-size integer calculations within configured limits
- Scientific functions
- Factorials and combinatorics
- Configurable numerical precision
- Input validation and restricted expression evaluation

### Productivity

- Command shortcuts
- Text-processing utilities
- Pipes and output redirection
- Interactive onboarding
- Simulated file downloads
- Transfer history and cancellation

## Getting Started

### Requirements

- Python 3.11 or newer (target compatibility)
- A terminal with UTF-8 support

Python 3.11 and 3.12 are tested on Windows and Ubuntu by default.
Earlier releases passed macOS CI; current macOS validation is temporarily
opt-in due to hosted runner allocation problems.

No third-party runtime dependencies are required.

### Windows

From PowerShell, open the project directory:

```powershell
python main.py
```

### Linux and macOS

From the project directory:

```bash
python3 main.py
```

## Installation

Create and activate a Python virtual environment
before installing MOXYSHELL.

### Install from source

```bash
python -m pip install .
```

### Install a locally built wheel

Use a clean build directory (no older wheel or source archive). Install
the build tool first with `python -m pip install build`. This installs
an unpublished development build; the [published alpha](https://github.com/teldigi5-wq/MOXYSHELL/releases/tag/v0.1.0)
remains available separately.

```bash
# Build and verify this development checkout before installing.
python -m build
python -m moxyshell verify-dist --directory dist --source .
python -m pip install dist/moxyshell-0.2.0b1-py3-none-any.whl
python -m moxyshell --version
```

### Launch MOXYSHELL

```bash
moxyshell
```

Alternatively:

```bash
python -m moxyshell
```

The original development entry point remains supported:

```bash
python main.py
```

MOXYSHELL is not currently published to PyPI.

## Real HTTPS downloads (unreleased development)

The top-level CLI now has a separate real download command. The original
`download` inside the default virtual shell is still an offline simulation.

```bash
python -m moxyshell download "https://raw.githubusercontent.com/teldigi5-wq/MOXYSHELL/e44a6f8170f0519caa6bc9b417a495e259b61af8/LICENSE" --output moxy-license.txt --sha256 9d8b8ba5eef90489f6299a475706839bbc1b056078e58c1e8d0230c9646773f5
```

Use a trusted existing directory and a new portable filename. Transfers use
direct HTTPS with normal certificate validation, a default 100 MiB limit
(configurable 1–512 MiB), numeric progress and SHA-256. The destination is
published only after successful transfer and validation; existing files
are never overwritten. The expected hash is optional but recommended.
A computed hash alone does not establish authenticity. Downloaded files
are never executed or extracted.

This initial mode does not follow redirects, use proxies or supply
authentication. Local destination filesystems must support hard links.
Socket timeouts and a between-read transfer deadline provide bounded
operation checks, not a hard wall-clock limit. See
[real download details](docs/NATIVE_AI.md#real-https-downloads) for limits.

## Live system monitor (unreleased development)

```bash
python -m moxyshell monitor
python -m moxyshell monitor --interval 1 --processes 10
python -m moxyshell monitor --json
```

Reads actual system CPU utilization, physical memory availability and
capacity of the selected filesystem. Windows and Linux support CPU/RAM
and optional process snapshots; other platforms currently report those
metrics as unavailable. Use `--path` to select a filesystem and
`--processes` to list up to 50 visible processes ranked by measured
resident memory. NVIDIA utilization and VRAM are optional through an
explicit absolute path to a trusted `nvidia-smi` binary:

```powershell
python -m moxyshell monitor --nvidia-smi (Get-Command nvidia-smi.exe).Source
```

There is no automatic executable discovery, AI call, upload or process
termination. See [measurement details](docs/NATIVE_AI.md#live-system-monitor)
for limitations, including container/processor group scope and GPU support.

## Web search, source reading and AI summaries (unreleased development)

```bash
python -m moxyshell web-search "Python programming language"
python -m moxyshell web-search "Python virtual environments" --endpoint http://127.0.0.1:8888
python -m moxyshell web-read "https://raw.githubusercontent.com/teldigi5-wq/MOXYSHELL/e44a6f8170f0519caa6bc9b417a495e259b61af8/LICENSE"
python -m moxyshell web-summary "https://raw.githubusercontent.com/teldigi5-wq/MOXYSHELL/e44a6f8170f0519caa6bc9b417a495e259b61af8/LICENSE" --profile coder --question "Summarize this license."
```

The default Wikipedia provider queries the official English Wikipedia API
(no API key or local service); it searches encyclopedia articles, not the
general web. Queries go to Wikimedia and results are unverified. General
web search requires a separately running SearXNG-compatible instance with
JSON search enabled, at an explicitly chosen HTTPS or literal loopback HTTP
origin. The search query is sent to that instance, which may forward it to
external engines. No search provider is installed or configured automatically.
Results are unverified and never automatically opened. An explicit --provider
wikipedia still works; supplying --endpoint selects SearXNG unless a provider
is explicitly chosen. MOXYSHELL has no daily query quota or mandatory API fee,
but network costs and upstream service rate limits and availability still apply.

Page reading retrieves one explicitly selected HTTPS URL, with a 512 KiB
response limit and 6000-character text excerpt. Only UTF-8/ASCII HTML and
plain text are supported; no redirects, JavaScript, images, cookies or
automatic link traversal. AI summaries require exact SEND approval of the
question and extracted text. The source link is recorded in the local
output; the model receives only the excerpt and question (not URL metadata).
Summaries can still be incomplete, misleading or wrong and are not
independent fact checks. See [web information details](docs/NATIVE_AI.md#web-search-and-source-reading)
for privacy and protocol limits.

## Native web crawler and offline search (unreleased development)

```bash
python -m moxyshell web-crawl www.python.org
python -m moxyshell search-local "Python documentation"
# Optional: search all managed indexes
python -m moxyshell search-local "Python documentation" --all
```

The crawler retrieves link-discovered public HTTPS text from one selected
origin (up to 20 attempted pages, depth 0–2) and writes a new, bounded
JSON text index. Without --output, indexes are saved under the user's
`~/.moxyshell/web-indexes` directory; without --index, search uses the newest
managed filename and displays its path. For explicit paths, both old options
remain supported. Offline search ranks keyword matches in that file without
an API key, model, search service or network connection. It is not a global
web search engine. With `--all`, validated managed indexes are searched together,
keeping the latest retrieval timestamp per URL, with deterministic filename
selection when timestamps tie (not a guarantee of chronological order). An
in-memory SQLite FTS5 candidate filter
is used when available, with an exact Python fallback. The JSON files remain
the only persistent indexes; persistent FTS caching and speed measurements
are still planned. The separate SearXNG integration is optional.
Crawls require a readable robots.txt policy for the MOXYSHELL user agent and may be refused
by sites or by the conservative policy. Content requests may follow up to three
same-origin HTTPS redirects under a shared time budget; robots.txt redirects,
scripts, cookies, query URLs, cross-origin crawling and automatic AI sharing
remain unsupported. Indexes contain untrusted source excerpts and URLs; use a trusted local output directory.
See [native web engine](docs/WEB_ENGINE.md) for actual limits and future plans.

### Startup performance (development)

Non-interactive commands defer loading the virtual shell and unrelated command
services until selected. A paired local benchmark against revision `88e84d1`
on the same five-page index measured a median fresh-process CLI lookup of
357.7 ms before and 297.7 ms after (nine samples per revision, one warm-up
excluded, alternating order, Windows Python 3.12, UTF-8). This is a 16.8%
reduction for this workload; machine load, Python startup, index size and
providers affect latency. This is not a network-search speed guarantee.
Owner Windows validation at `528ee96`: 1,210 tests discovered, 6 skipped;
version, live Wikipedia and offline lookup passed. PR #40 CI run
51037730673 completed successfully.

## Native mode and AI (unreleased development)

Run `python -m moxyshell --native` from an interactive terminal to hand off
to the real OS shell (Windows PowerShell, Bash on Linux, Zsh on macOS,
with POSIX sh fallback). Commands act on real files, devices and processes
with the current OS user permissions, inherited working directory and console
I/O. No automatic elevation or AI authorization is granted. Virtual mode
remains the default unless the user explicitly configures native mode.

```powershell
python -m moxyshell --native --shell cmd
python -m moxyshell --native --shell pwsh --profiles
```

`--shell` chooses an installed shell by name; the platform default is `auto`.
Windows auto mode prefers Windows PowerShell and falls back to system CMD
only if PowerShell is unavailable. Linux prefers Bash and macOS prefers Zsh;
each searches known executable directories before falling back to POSIX sh.
PowerShell 7 in standard MSI locations on Windows, or known system locations
on Unix, can be selected explicitly where installed. Explicit unavailable
selections fail instead of falling back. `--profiles` allows normal startup settings (including CMD AutoRun),
subject to the shell's execution policies. It is off by default where the
shell supports suppression. Use only trusted startup scripts.

Optional current-session defaults in PowerShell:

```powershell
$env:MOXYSHELL_DEFAULT_MODE = "native"
$env:MOXYSHELL_NATIVE_SHELL = "powershell"
python -m moxyshell
```

`--virtual` overrides the mode preference; `--shell` overrides the native
shell preference. Remove those environment variables to restore defaults.
Neither preference affects subcommands or grants root access. Windows CMD and
PowerShell live launch were verified on 83d4ec6 and all four PR #42 CI jobs
passed. PowerShell 7, POSIX interactive shells and opt-in profile behavior
still require live validation. Auto-discovery fallback refinements require
validation on the next candidate.

Discover available models with `moxyshell ai-models`, then use
`moxyshell ai --model MODEL_ID --max-tokens 4096 "Your question"` with a
compatible endpoint. Save an explicit endpoint/model with `moxyshell ai-profile add`,
and inspect offline resource diagnostics with `moxyshell doctor`.
Use `moxyshell ai-chat --profile PROFILE_NAME` for an interactive, bounded
in-memory conversation. Add `--stream` for live SSE text output on compatible providers.
Switch saved profiles with `/switch NAME` inside chat; the prior context is cleared.
AI responses remain text-only. The dedicated `--provider openai` adapter
uses the official Responses API in buffered mode; the existing compatible
provider is unchanged. Dedicated `--provider openrouter` and `--provider groq`
options use their fixed official HTTPS chat-completions endpoints, with model
discovery, buffered replies and streaming. Users supply their own API key
through an explicitly named environment variable. `--provider gemini` uses
Google's native generateContent API for buffered text conversations and model
discovery. `--provider anthropic` uses the native Claude Messages API for
buffered text chat and model discovery. Gemini and Anthropic streaming
are not yet supported.

Use `moxyshell ai-suggest --profile PROFILE_NAME "List Python files"` for
an OS-aware command preview. It displays a suggested command, explanation
and AI-estimated risk without executing anything.

### Approval-controlled AI actions

`moxyshell ai-action --profile PROFILE_NAME "Show free disk space on this volume"` selects a fixed, read-only local operation and previews its exact scope. Type `RUN` to approve. Supported actions are current-filesystem disk usage, immediate directory entry names (up to 100), and basic Python/OS/CPU information. No shell commands, model-selected paths, file contents, automatic execution, or result uploads. This is not a general-purpose agent or a sandbox.

For optional local audit metadata, add `--audit` to `ai-action`. Use `moxyshell ai-audit --limit 20` to review recent approved actions offline. Audit records do not contain prompts, paths, API keys or results.

For explicit read-only filesystem scopes, use `ai-action --workspace PATH --directory RELATIVE_PATH`. The workspace and subdirectory are selected by the user, checked locally and never added to the AI prompt. They are shown before approval; traversal, linked directories and reparse points are rejected. This is a path safety policy, not an OS sandbox.

Use `ai-create --workspace PATH --filename NAME.txt --profile PROFILE_NAME "Draft a short note"` to preview an AI draft and explicitly approve creation of a new UTF-8 text file. Existing files are never overwritten. Only a user-selected plain .txt filename and up to 8192 bytes of text are supported; type `CREATE` to confirm.

Use `ai-revise --workspace PATH --source original.txt --filename revised.txt --profile PROFILE_NAME "Improve the wording"` to explicitly share a selected plain-text file, inspect a diff, and approve a separate revised copy. Two confirmations (SEND and CREATE) are required. The original is never overwritten.

For repeatable offline performance measurements, run `moxyshell benchmark --samples 5`. It times fresh diagnostic-process launches and reports wall time, process CPU time, peak RAM and memory-sample availability. Add `--json` for machine-readable output. It does not load models or measure interactive idle usage.

After building distributions, run `python -m moxyshell verify-dist --directory dist --source .` to check wheel RECORD hashes, archive membership, expected source bytes and package metadata. CI runs the verifier before isolated installation. These are local consistency checks, not release signatures or authenticity guarantees.

See [Native mode and AI integration](docs/NATIVE_AI.md) for usage, security
boundaries and supported endpoints. These features are not present in the
published v0.1.0 package.

## Quick Start

```text
guest@moxy:/ $ help
guest@moxy:/ $ mkdir demo
guest@moxy:/ $ cd demo
guest@moxy:/demo $ touch hello.txt
guest@moxy:/demo $ ls
guest@moxy:/demo $ pwd
```

### Command Aliases

```text
alias ll ls
ll
unalias ll
```

### MoxyAI

```text
moxyai ask "How do I use mkdir?"
moxyai-mode architect
moxyai chat
moxyai-info
```

### MozKit

```text
mozkit list
mozkit inspect developer
mozkit plan developer
mozkit apply developer
```

### Scientific Mathematics

```text
calc 125 * 256
calc --scientific factorial(100)
```

### Terminal Themes

```text
theme
theme ember
theme midnight
theme forest
theme violet
```

## Command Reference

MOXYSHELL currently provides 58 built-in commands.

| Command | Description |
| --- | --- |
| `alias` | Create or list command aliases |
| `append` | Append file contents |
| `basename` | Extract the final path component |
| `calc` | Evaluate arithmetic and scientific expressions |
| `cat` | Read file contents |
| `cd` | Change working directory |
| `clear` | Clear the terminal screen |
| `clear-history` | Clear session command history |
| `cp` | Copy files or directories |
| `cut` | Extract delimiter-separated fields |
| `date` | Show current date |
| `dirname` | Extract the parent directory path |
| `download` | Simulate a virtual file download |
| `download-history` | Display simulated transfer history |
| `download-info` | Display download engine information |
| `downloads` | List downloaded virtual files |
| `du` | Display virtual storage usage |
| `echo` | Display text |
| `env` | Display virtual environment variables |
| `exit` | Close MOXYSHELL |
| `find` | Find virtual files and directories |
| `grep` | Search matching lines |
| `head` | Display the first lines |
| `help` | List available commands |
| `history` | Show command history |
| `load` | Restore a saved virtual workspace |
| `ls` | List directory contents |
| `mkdir` | Create directories |
| `moxyai` | Launch offline assistant |
| `moxyai-history` | Show AI conversations |
| `moxyai-info` | Show AI capabilities |
| `moxyai-mode` | Manage AI personalities |
| `moxyai-reset` | Reset AI session |
| `mozkit` | Provision virtual workspaces using TOML presets |
| `mv` | Move or rename files |
| `pwd` | Show current directory |
| `rev` | Reverse characters in each line |
| `rm` | Remove files or directories |
| `rmdir` | Remove empty directories |
| `save` | Save the virtual workspace |
| `sort` | Sort text lines |
| `stat` | Display file metadata |
| `state` | Inspect workspace persistence |
| `tail` | Display the last lines |
| `tee` | Save and forward text streams |
| `theme` | List or select terminal color themes |
| `time` | Show current time |
| `touch` | Create or update files |
| `tree` | Display directory hierarchy |
| `tutorial` | Launch interactive terminal training |
| `unalias` | Remove a command alias |
| `uniq` | Filter consecutive duplicate lines |
| `uptime` | Show session uptime |
| `version` | Show shell version |
| `wc` | Count lines, words and bytes |
| `which` | Inspect registered commands and aliases |
| `whoami` | Show current user |
| `write` | Write file contents |

## Project Architecture

```text
MOXYSHELL/
|-- main.py
|-- pyproject.toml
|-- MANIFEST.in
|-- assets/
|   `-- moxyshell-fox.svg
|-- moxyshell/
|   |-- __init__.py
|   |-- __main__.py
|   |-- cli.py
|   |-- core/
|   |-- commands/
|   |-- services/
|   |-- ui/
|   `-- vfs/
|-- scripts/
|   `-- verify_installation.py
|-- tests/
|-- docs/
`-- .github/
    `-- workflows/
        `-- ci.yml
```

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

## Documentation

- [Complete command reference](docs/COMMANDS.md)
- [System architecture](docs/ARCHITECTURE.md)
- [Native mode and AI integration](docs/NATIVE_AI.md)
- [Production-readiness roadmap](docs/PRODUCTION_READINESS.md)
- [Security policy and trust boundaries](docs/SECURITY.md)
- [MozKit documentation](docs/MOZKIT.md)
- [Contribution guidelines](CONTRIBUTING.md)

## Safety and Scope

The default virtual mode is an educational terminal environment. Native
mode explicitly delegates to a real OS shell with the current user's
rights; it is not a sandbox. The separate AI command sends only the supplied
prompt to the selected endpoint (interactive chat also sends retained chat context)
and never executes returned model text.

- Virtual shell downloads are simulated. Explicit top-level `moxyshell download` performs a real HTTPS transfer.
- The virtual MoxyAI simulation operates offline. The opt-in AI gateway can contact a user-selected endpoint.
- MozKit provisions virtual workspaces.
- Mathematical expressions are evaluated through a
  restricted calculation engine.

The startup banner displays platform and runtime information locally. Set
`MOXYSHELL_HIDE_HOST_INFO=1` before launch to hide these fields. It does not
display the host username, hostname, IP address or environment variables.
The reported CPU architecture is the one exposed by the OS/runtime and may
reflect emulation; Python bitness describes the interpreter.

Manual workspace persistence stores unencrypted JSON in
`~/.moxyshell/state.json`. Conversation memory and command
history are not persisted.

Command input, argument counts, alias storage and session history have
explicit resource limits. Older history entries are evicted when the
history budget is exceeded. See [production readiness](docs/PRODUCTION_READINESS.md)
for limits and remaining hardening work.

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
- [ ] Verify direct isolated installation from the source distribution separately.
- [x] Windows upgrade from the actual published v0.1.0 wheel at beta preparation commit 7c6daac preserved the original file, alias and snapshot hash.
- [x] Repeat upgrade smoke check against main candidate 9e1dcda with the local v0.1.0 wheel matching its saved SHA-256: original virtual file and alias restored, saved snapshot hash unchanged. This is local artifact consistency evidence, not fresh remote provenance verification.
- [ ] Complete independent security review and resolve release-blocking findings.
- [ ] Measure native shell behavior, interactive CPU/RAM and sustained workloads.
- [ ] Run macOS verification; until then, do not claim current macOS validation.
- [ ] Review known limitations, compatibility and release notes.
- [ ] Obtain explicit owner approval before tagging or publishing.

See the [detailed production-readiness roadmap](docs/PRODUCTION_READINESS.md)
for evidence requirements and the [security policy](docs/SECURITY.md) for
trust boundaries. Completion of a feature is not equivalent to a stability
or security certification.

## License

MOXYSHELL is distributed under the MIT License.

Copyright (c) 2026 Poojana Kaveesh Sellahewa.

See [LICENSE](LICENSE) for the full license text.

---

<div align="center">

**MOXYSHELL**

Explore. Execute. Evolve.

</div>


## Project Attribution

MOXYSHELL is an independent educational project inspired
by the SLIIT Mozilla coding challenge.

MoxyAI is a rule-based offline assistant simulation,
not a hosted large language model.

MozKit-inspired workspace presets are educational
simulations, not an official Mozilla integration.

This project is not an official Mozilla or Firefox product.
Third-party trademarks remain the property of their
respective owners.


## Development Disclosure

AI assistance was used during development, including
implementation guidance, automated test development
and technical documentation.

MOXYSHELL is not represented as an entirely unaided
competition submission.

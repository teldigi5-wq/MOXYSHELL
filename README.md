<div align="center">

<img src="assets/moxyshell-fox.svg" alt="MOXYSHELL fox mascot" width="120" />

# MOXYSHELL

**Explore. Execute. Evolve.**

An open-source Python terminal for learning, real-system work and optional web and AI tools.

[![CI](https://github.com/teldigi5-wq/MOXYSHELL/actions/workflows/ci.yml/badge.svg)](https://github.com/teldigi5-wq/MOXYSHELL/actions/workflows/ci.yml)
[![MIT License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
[![Latest published release](https://img.shields.io/badge/release-v0.1.0%20alpha-FF8D42)](https://github.com/teldigi5-wq/MOXYSHELL/releases/tag/v0.1.0)

</div>

MOXYSHELL starts in a virtual, offline workspace so you can practise commands without changing real files. Switch to native mode when you want your real operating-system shell. Search, monitoring and AI tools are separate, explicit commands.

**Release status:** [v0.1.0 Alpha](https://github.com/teldigi5-wq/MOXYSHELL/releases/tag/v0.1.0) is published. The main branch contains the experimental 0.2.0b1 (Beta 1) candidate; the examples below use that development version. It is not a published beta or a production-ready replacement for your system terminal.

## Install and launch

Requires Python 3.11 or newer and a UTF-8-capable terminal. No third-party runtime dependencies.

Clone the repository, create a virtual environment and install from source:

```bash
git clone https://github.com/teldigi5-wq/MOXYSHELL.git
cd MOXYSHELL
python -m venv .venv
```

Activate the environment:

- Windows PowerShell: `.\.venv\Scripts\Activate.ps1`
- Linux/macOS: `source .venv/bin/activate` (use `python3` instead of `python` above if needed).

```bash
python -m pip install .
moxyshell
```

MOXYSHELL is not currently on PyPI. For wheel installation and the original `python -m moxyshell` entry point, see the [user guide](docs/USER_GUIDE.md#installation). To check for published updates without installing anything, run `moxyshell check-updates`.

## Try three things

### 1. Learn commands in an offline virtual workspace

After launching `moxyshell`, enter these commands at its prompt:

```text
mkdir demo
cd demo
touch hello.txt
ls
pwd
exit
```

The output includes `hello.txt` and `/demo`. These files are virtual, not real files on your PC. Try `help` for the full command list. In supported interactive terminals, type `cat hel` and press Tab to complete the virtual filename; completion also understands common options, aliases and pipelines.

### 2. Use your real system shell

```bash
moxyshell --native
```

MOXYSHELL selects Windows PowerShell on Windows and the supported OS/user shell on Linux or macOS. Type `exit` to return. To choose Command Prompt on Windows, use `moxyshell --native --shell cmd`.

For a short startup banner without host diagnostics, use `moxyshell --native --compact`.

Native commands run with your real user permissions and can change or delete real files. [Administrator/root mode](docs/USER_GUIDE.md#overview) is a separate explicit, OS-authorized option.

### 3. Search without an API key

```bash
moxyshell web-search "Python programming language"
```

The default provider is Wikipedia, not a general web index. Results are unverified and never opened automatically. No MOXYSHELL API fee or account is required, but internet access and upstream availability/rate limits apply. [Web engine and offline indexing](docs/WEB_ENGINE.md) covers crawling, local search and optional self-hosted search.

For a reviewed research session, run `moxyshell web-research "Python documentation"` and select up to three sources. It returns numbered, unverified evidence excerpts without AI or a new local index. Add `--ai-profile local` with a configured AI profile to request optional source-cited synthesis after explicit approval.

## What else can it do?

- **Virtual shell:** 58 commands, autocomplete, history, themes, aliases, calculator, workspace presets and offline MoxyAI simulation.
- **System tools:** read-only live monitoring, HTTPS downloads with optional checksum validation and native shell selection.
- **Optional AI:** user-selected local/cloud endpoints; AI requests and supported actions have explicit trust boundaries. Models never gain automatic shell or administrator access. With a configured local model profile, use `moxyshell ai-review moxyshell/core/parser.py --profile coder` from the source checkout for an approval-controlled, read-only code review. Optionally add `--context tests/test_resource_limits.py` to include a selected test file.

## Project status

Windows and Ubuntu CI test Python 3.11 and 3.12, build packages and test clean wheel installs. Current macOS validation is opt-in and still pending. Windows 11 owner testing on PR #58 discovered 1,324 tests (1,317 passed, 7 skipped). The first Beta 1 candidate build produced signed wheel and source distributions, independently verified on Windows. See [candidate verification evidence](docs/PRODUCTION_READINESS.md#candidate-provenance-verification). This is not a published release.

Beta 1 priorities are security review, performance, platform validation, install/upgrade reliability and user feedback. See the [release acceptance checklist](docs/PRODUCTION_READINESS.md).

## Documentation and contributing

- [User guide](docs/USER_GUIDE.md) and [command reference](docs/COMMANDS.md)
- [Architecture](docs/ARCHITECTURE.md), [native and AI tools](docs/NATIVE_AI.md), [web engine](docs/WEB_ENGINE.md)
- [Security and trust boundaries](docs/SECURITY.md)
- [Development milestones and CI evidence](docs/DEVELOPMENT.md), [changelog](CHANGELOG.md)
- [Contribution guidelines](CONTRIBUTING.md)

Feedback, reproducible bug reports and contributions are welcome. Read the security policy before reporting sensitive findings.

MIT License | Copyright (c) 2026 Poojana Kaveesh Sellahewa. Independent educational project inspired by the SLIIT Mozilla coding challenge; not an official Mozilla product. AI assistance was used in implementation, tests and technical documentation.

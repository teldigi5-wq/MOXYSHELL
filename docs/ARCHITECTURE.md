# MOXYSHELL Architecture

## Design Philosophy

MOXYSHELL uses modular Python components to separate
command execution, virtual state, service behavior
and terminal presentation.

The project prioritizes offline operation,
testability and educational use.

## System Overview

```mermaid
flowchart TD
    A[User Input] --> B[Interactive Line Editor]
    B --> C[Shell Runtime]
    C --> D[Parser and Alias Resolution]
    D --> E[Command Registry]
    E --> F[Command Controllers]
    F --> G[Virtual Filesystem]
    F --> H[MoxyAI]
    F --> I[MozKit]
    F --> J[Download Engine]
    F --> K[Mathematical Tools]
    F --> L[Other Productivity Tools]
    G --> M[Command Results]
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N[Terminal Presentation]
```

This diagram represents the logical architecture,
rather than every internal call relationship.

## Component Responsibilities

| Component | Responsibility |
| --- | --- |
| main.py | Application entry point |
| moxyshell/core | Runtime, parsing, registry and session management |
| moxyshell/commands | Command registration and orchestration |
| moxyshell/vfs | Virtual filesystem and filesystem models |
| moxyshell/services | Independent feature engines |
| moxyshell/ui | Terminal rendering and interaction |
| tests | Automated verification |
| docs | Technical and user documentation |

## Command Execution

1. Read command input.
2. Parse and validate the command.
3. Resolve aliases when applicable.
4. Dispatch through the command registry.
5. Execute the corresponding controller.
6. Return and render command output.

Pipeline and redirection support extend this
basic execution model.

## Virtual Filesystem

MOXYSHELL represents files and directories inside
a virtual filesystem.

Commands operate on virtual paths rather than
directly exposing the host filesystem.

Persistence provides local storage of virtual state.

## MoxyAI Architecture

MoxyAI separates:

- Intent recognition
- Knowledge lookup
- Response generation
- Personality behavior
- Conversation memory
- Shell context

It is a deterministic, rule-based assistant.

It does not execute commands autonomously and does
not communicate with external AI services.

## MozKit Architecture

MozKit loads workspace definitions from TOML.

Its provisioning workflow supports:

- Preset validation
- Workspace previews
- Virtual file creation
- Existing workspace protection
- Failure and interruption rollback

## Mathematical Tools

The calculation subsystem uses restricted expression
evaluation and numerical operations with configured
resource limits.

It is not a general-purpose Python interpreter.

## Terminal Interface

The presentation layer includes:

- ANSI terminal colors
- Geometric fox branding
- Read-only host and Python runtime diagnostics
- Theme management
- Width-aware rendering
- Progress indicators
- Autocomplete
- History navigation
- Interactive input editing

Windows and POSIX keyboard backends provide
platform-specific input handling.

The startup diagnostics use standard-library platform and CPU-count probes
through `moxyshell/services/system_info.py`. Missing probe values fall back
to Unknown. The banner applies its existing width and color handling. No
host command execution capability is exposed by these diagnostics.

## Testing Strategy

The test suite includes:

- Component tests
- Command integration tests
- Error handling tests
- Filesystem behavior tests
- Mathematical correctness tests
- Terminal rendering tests
- Platform-specific input tests

## Continuous Integration

The GitHub Actions matrix targets:

- Windows
- Ubuntu
- macOS
- Python 3.11
- Python 3.12

Actual platform compatibility remains subject to
successful CI verification.

## Trust Boundaries

Virtual content and command arguments should not
be treated as trusted executable code.

Changes affecting persistence, command parsing,
expression evaluation or host filesystem access
require careful regression testing.


## Package Distribution

MOXYSHELL uses a dedicated Python package namespace.

The `moxyshell` console command invokes
`moxyshell.cli:main`.

The distribution includes Python modules and bundled
MozKit TOML resources. No third-party runtime dependencies
are declared.

Workspace state is stored under the user's home directory,
outside the installed package.

The configured CI matrix runs source tests, builds the
wheel and verifies a separate installation.


## Native mode and AI gateway (development)

`moxyshell --native` requires an interactive terminal. The application
renders the startup banner with a real-system warning and delegates to a
known platform shell (Windows PowerShell, Bash or Zsh with POSIX sh as
fallback). Native shell commands, history, process lifecycle and real
filesystem changes follow that shell's semantics and OS permissions;
the virtual registry and its data are not used in this mode.

Separately, `moxyshell ai` makes one explicitly requested text-only
chat-completion request using the standard library. The caller chooses
the model, base endpoint and optional environment variable containing
a bearer key. It does not read project files, attach shell history,
invoke tools or execute model output. The opt-in `ai-chat` command adds bounded,
process-local user/assistant message pairs, with oldest-pair eviction and an
explicit reset. Only the selected endpoint receives these messages. Optional SSE streaming adds
bounded incremental terminal output with validated completion markers and no
retention of incomplete turns. Explicit in-session model/profile switches clear the
retained context and replace endpoint credentials before any subsequent request. See [Native mode and AI](NATIVE_AI.md).

The provider dispatcher retains the compatible chat-completions adapter and
adds an explicitly selected OpenAI Responses adapter (buffered text only,
fixed official HTTPS endpoint, explicit key reference, no tools or remote
conversation IDs). Named OpenRouter and Groq providers reuse the bounded
Chat Completions transport with fixed official HTTPS endpoints and explicit
key references. The Gemini adapter uses a fixed Google HTTPS endpoint,
header-based API key authentication, native generateContent messages and
first-page model discovery. It accepts buffered text only and rejects tool
or non-text output. The Anthropic adapter pins the official endpoint and
API version header for buffered native Messages requests and first-page
model discovery, with explicit bearer key references and the same
text-only boundaries. No new runtime dependency or automatic cloud
fallback is introduced. Compatible profile files remain version 1; provider-specific
profiles use version 2.

## AI command previews

The opt-in `ai-suggest` subcommand reuses the provider dispatcher for a
bounded buffered request containing only the explicit task, target OS/shell
family and formatting instructions. A strict JSON envelope, single-line
printable fields and response size limits constrain presentation, not command
semantics. It only displays text and an unverified model-estimated risk label;
there is no execution, local-file access, command-history capture, or execution
approval mechanism in this stage.

## Approval-controlled AI actions

The `ai-action` subcommand uses the established provider dispatcher to choose one identifier from a small read-only catalog. A strict JSON validator rejects arbitrary commands, parameters, paths and unknown actions. The interactive local approval stage displays a fixed description and scope, then accepts only exact `RUN` input. Execution dispatches to Python filesystem/runtime APIs, with no shell invocation or subprocess creation. The local result is never sent back to the provider. This deliberately separates model selection from execution and is not a sandbox or a general-purpose autonomous agent.

## Opt-in local action auditing

The `ai-action --audit` switch records an approval row before executing a supported operation and updates the row with completed, failed or interrupted status. The SQLite transaction commits before dispatch, and an unavailable approval store prevents execution. A failed completion update does not cause a retry. The metadata-only store retains the newest 500 approvals and exposes an offline read-only viewer. A pending approval does not prove execution or completion. This is a local troubleshooting record, not a tamper-evident or comprehensive audit system.

## Explicit workspace path policy

For scoped read-only actions, user-supplied workspace and relative directory arguments are validated independently of the model. The root is canonicalized and ordinary directory components are checked for symlinks/reparse points, relative-path ambiguity and traversal. Directory identities are captured before the provider request and checked again before preview and execution. The model receives a restricted action catalog, never the selected path. This is a best-effort path policy for fixed read-only operations, not a race-free confinement mechanism, mount boundary or OS sandbox.

## Explicit text creation

The separate `ai-create` subcommand receives a user-selected workspace and filename. The provider supplies only a bounded plain-text draft, validated before rendering an escaped full preview with a digest. The approval token is CREATE. After approval, optional audit start is committed, the workspace is revalidated, and a new file is opened exclusively (with descriptor-relative/no-follow checks on supported POSIX systems). Existing files are never opened for writing. Windows path-based checks are not race-free. The operation writes exact UTF-8 bytes and does not invoke a shell, upload the result, or retry. A failed write can leave a partial new file.

## Controlled revised text copies

The separate `ai-revise` subcommand reads one explicitly selected, bounded plain-text source with regular-file/link/identity checks. It displays the full escaped source and selected endpoint and requires SEND before providing the source and task to the model. A strict JSON response is parsed into a revised draft, the source is checked again, and a unified escaped diff and digests are displayed. CREATE approval authorizes only a separate exclusive new-file write; the source is never opened for writing. The original is rechecked immediately before creation, and optional local auditing records metadata only. This is deliberately a copy workflow, not an in-place editor or race-free sandbox.


## Virtual filesystem capacity

The virtual tree enforces a maximum of 64 path components, 10,000 total
nodes (root included), and 16 MiB of combined UTF-8 names and file contents.
The limits are shared with snapshot validation where applicable. Growth
operations are checked before mutation; replacing a file checks its net
byte change, and recursive copies check the entire new subtree. These are
logical storage budgets, not a process-level memory cap. The separate
serialized snapshot size limit includes JSON overhead.


## Native web information engine

The CLI loads `services/web_info.py` for explicit SearXNG querying, single
HTTPS text retrieval and an approved AI summary. `services/web_crawl.py`
adds a separate bounded crawl pipeline: seed validation → robots policy →
same-origin link queue → public-address HTTPS transport → bounded text
extraction → exclusive JSON index publication. The crawler resolves each
connection to numeric public unicast addresses and connects to a checked
address while TLS retains the original hostname. This is a defensive
network policy, not network isolation. The index contains retrieval time,
source URLs, excerpts and truncation flags. Offline keyword ranking reads
only the selected validated index and performs no network or AI request.

The initial portable JSON index avoids an additional database schema and
runtime dependency; SQLite FTS, richer document extraction, named public
search APIs and multi-source AI synthesis remain later increments. See
[web engine design and limitations](WEB_ENGINE.md).


The first named knowledge-search adapter (`services/web_search.py`) queries
the official English Wikipedia Action API through the existing bounded HTTPS
transport. The CLI defaults to this provider when no endpoint or explicit
provider is supplied, rejects a custom endpoint for it, and never silently
falls back to another provider. Parsed snippets are
displayed as untrusted text, with generated Wikipedia article source links.
Offline index ranking prioritizes distinct matching full words over repeated
navigation labels and shows contextual snippets and term coverage. The JSON
index schema is unchanged.

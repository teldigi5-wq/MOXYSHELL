# Native mode and AI connectivity (unreleased)

The current development branch adds two separate, opt-in capabilities.
The v0.1.0 release and the default virtual environment are unchanged.

## Real system mode

```bash
moxyshell --native
```

The startup banner identifies the selected shell, then hands over the
interactive terminal. On Windows it launches system Windows PowerShell;
with system CMD as a fallback if PowerShell is unavailable. On Linux it
prefers Bash; on macOS it prefers Zsh. Linux and macOS have a POSIX sh fallback. Bash, Zsh and PowerShell are launched without the
usual user profile options where supported, and the shell keeps its own
prompt, command grammar, cwd, history and environment. The shell inherits
the caller's working directory and environment. Type `exit` to leave.

Native commands act on real files with the rights of the current user.
Do not run as administrator/root unless you understand the consequences.
There is no sandbox, destructive-command interceptor or native resource
quota in this milestone. The virtual mode's 58 commands are not injected
into the native shell; native commands and installed programs are available.
Explicit native mode refuses non-interactive input/output.

### Select your native shell

| Choice | Supported installation locations |
| --- | --- |
| `auto` | Windows PowerShell then CMD; Linux Bash then sh; macOS Zsh then sh |
| `powershell` | Windows system PowerShell |
| `cmd` | Windows system Command Prompt |
| `pwsh` | Windows MSI PowerShell 7 under OS-known Program Files; POSIX fixed system executable directories |
| `bash`, `zsh`, `sh` | Linux/macOS fixed system executable directories |

```bash
moxyshell --native --shell bash --profiles
```

Choose only installed shells. Discovery uses absolute known OS paths, not cwd,
PATH, arbitrary commands or environment-provided Windows directory paths.
Custom ZIP, Store and other nonstandard PowerShell installations are not yet
discovered. On POSIX both auto and explicit names use `/bin`, `/usr/bin`, `/usr/local/bin`,
then `/opt/homebrew/bin` on macOS only. Auto tries each preferred shell across
these locations before checking the fallback. An
unavailable explicit shell is an error. Launch remains a direct native process
handoff with inherited terminal and working directory.

`--profiles` intentionally permits ordinary interactive startup scripts and
CMD AutoRun. It does not modify execution policy or request elevation. Default
options suppress PowerShell/Bash/Zsh profiles and CMD AutoRun where supported;
POSIX sh implementations may still read ENV and system shell settings may apply.
Only enable profiles from trusted configuration; this is not a sandbox.

You can set `MOXYSHELL_DEFAULT_MODE=native` in your own terminal environment to
make the no-argument launch native, or `virtual` to keep the default. Set
`MOXYSHELL_NATIVE_SHELL` to one of the listed choices for the default native
shell. Explicit mode and shell flags override these values, and subcommands
are independent. Profiles require the explicit `--profiles` flag. No automatic
persistent settings changes, arbitrary startup commands or elevation options
are accepted. `--root` rejects `--shell` and `--profiles` and retains its
fixed OS-authorized behavior. The AI command-suggestion target detection is
unchanged and does not automatically follow this native selection preference.


## Root / administrator mode (unreleased)

```bash
python -m moxyshell --root
```

Use this only when you intentionally need OS administrator access. The CLI
requires an interactive terminal and prints an elevation request, not a claim
that administrator access has already been granted. `--root` is mutually
exclusive with `--native`, `--virtual` and all subcommands, including AI tools.

- Windows: uses the operating system's system-directory API to locate Windows
  PowerShell rather than PATH or the SystemRoot environment variable. When the
  caller is not elevated, the OS processes the `runas` request through UAC;
  a separate visible elevated shell starts in the Windows system directory.
  The original terminal waits for the shell to exit and reports its exit code;
  cancellation returns 130. An already elevated terminal hands off directly.
- Linux/macOS: uses the absolute OS Bash/Zsh path and a standard absolute
  sudo path (`/usr/bin/sudo` or `/bin/sudo`). sudo requests the root user and
  controls authentication and authorization (`-H -u root --`); it may require
  credentials, or refuse according to local policy. If already running as
  root, no sudo invocation is needed. The caller's terminal and cwd are used.
- No forced password collection, escalation bypass, elevated Python relaunch,
  arbitrary command argument, shell script, automatic AI action, or privilege
  persistence. Normal user startup profiles are disabled in the selected
  shells as far as their standard startup flags allow; system policy still
  applies. `exit` closes the shell. Never run untrusted code as administrator,
  including a user-writable MOXYSHELL checkout.

Acceptance: mocked authorization/cancellation and exit-code tests, read-only
Windows API probes, owner-approved UAC live check, sudo live check on Linux and
macOS, and hosted Windows/Ubuntu CI. Owner Windows 11 validation on `e3cc7c2` confirmed a real elevated PowerShell
session with an Administrator-token check returning True. Live denial and
Linux/macOS elevation remain pending; automated tests deliberately never
request real administrator privileges.

## Real HTTPS downloads

This is a direct human-invoked CLI tool, not an AI action or virtual shell
command. Run it outside the virtual prompt:

```bash
python -m moxyshell download "https://example.org/file.txt" --output file.txt --max-mib 100 --timeout 30 --deadline 300
```

Replace the example URL with a direct trusted HTTPS file URL. A known
SHA-256 from a separate trusted source can be supplied with `--sha256`.
The default limit is 100 MiB; the maximum configurable limit is 512 MiB.
Output must be a new portable filename in a trusted existing directory.
Direct requests use normal OS/Python trust roots and hostname verification;
no inherited proxies, cookies, credentials, redirect following, retries,
decompression, archives extraction or executable launching. Query strings
are sent to the selected host and are not printed by MOXYSHELL; avoid
putting secrets in CLI arguments. Private endpoints can be deliberately
selected by the human user; this is not a network sandbox.

Only HTTP 200 is accepted. Content-Length and chunked framing are checked;
EOF-delimited transfers require a supplied digest. The socket timeout
(1–120 seconds) bounds individual blocking operations, and the transfer
budget (1–1800 seconds) is checked between reads; neither is a hard DNS or
header deadline. Interactive stderr displays throttled numeric progress.
Ctrl+C cancels while transferring. The result contains byte count, elapsed
time and SHA-256; without an expected digest it proves no authenticity.

A temporary staging file in the selected directory is fsynced before
publication using an exclusive hard link. Local filesystems without hard
link support are rejected; no unsafe overwrite fallback. Existing targets,
including links, are refused; a destination created by another writer
during transfer is not replaced. Staging cleanup is attempted on failures
or cancellation; forced termination or concurrent directory mutation can
leave a .part file. Path identity checks are best effort, not protection
against malicious processes sharing the user's permissions or unusual
filesystem semantics. A cancellation immediately after publication may
leave a complete file. Inspect the destination before retrying. Do not
automatically trust or run downloaded content.

## Live system monitor

The explicit `monitor` CLI subcommand is separate from the process-only
`doctor` diagnostic and offline launch benchmark. It samples CPU counters
twice using a 0.1–5 second interval (default 0.5), then reads memory and
selected filesystem capacity. On Windows it uses GetSystemTimes and
GlobalMemoryStatusEx; Linux reads procfs. CPU usage measures the sampled
counter interval, not an instantaneous value. Windows kernel time includes
idle; Linux guest counters are already included and are not counted twice.
Linux I/O wait is treated as idle; MemAvailable is the kernel's availability
estimate. Windows CPU results can be limited to the caller's processor
group on large systems. Container/VM/namespace/cgroup metrics may reflect
different scopes; they are not hard workload limits.

`--processes N` optionally examines up to 4096 visible processes and lists
at most 50, sorted by readable resident memory (Linux VmRSS, Windows working
set). Exited/protected processes can be missing or have unavailable memory.
Enumeration can be partial; the counts and completeness flag report the
scan, not guaranteed global process totals. Resident values include shared
pages and should not be summed as physical RAM usage. No command lines,
environment, user names or process termination. Names are escaped before
display. Keep diagnostic output private if process names are sensitive.

`--path PATH` selects an existing filesystem for capacity. Prefer local
paths: mounted remote volumes may cause OS-managed network traffic or
blocking. On macOS and other currently unsupported backends, CPU, RAM
and process values are unavailable; portable disk usage remains available.

`--nvidia-smi ABSOLUTE_PATH` is an explicit optional invocation of the
user-trusted NVIDIA utility with fixed query arguments, no shell, a
five-second subprocess timeout, and CSV validation (up to 32 GPUs and
16 KiB of captured output accepted). Captured subprocess output is checked
after the child completes; this is not a sandbox for an untrusted executable.
Report GPU utilization, total/used VRAM when advertised, and unavailable
values otherwise. No AMD/Intel GPU probes, per-process GPU use, live GPU
control, automatic tool download or automatic executable search.
There is no GPU requirement for MOXYSHELL itself.

`--json` returns schema version 1 with null for unavailable metrics and
explicit process/GPU request flags. These are local snapshots only, not
continuous monitoring, AI-generated estimates, or an application-specific
RAM/CPU measurement. No AI model or endpoint is contacted.

## Web search and source reading

These commands are explicit human-invoked tools; regular AI chat still does
not automatically browse the web. A configured SearXNG instance must allow
JSON response format. Provide its origin only (no path, query or credentials).
Plain HTTP is accepted only for numeric loopback addresses; HTTPS is accepted
for user-selected origins. A POST to /search sends q, format=json and
categories=general. Up to ten unique direct HTTPS results are displayed
with title and short snippet. No automatic result opening, ranking guarantee,
freshness guarantee or assessment of truth. A local search instance may
send queries to remote engines and maintain logs. Connection refusal,
timeouts, DNS, TLS and invalid/undecodable HTTP responses are reported
separately without echoing network exception details. If loopback search
fails, check the configured service is running and JSON search is enabled.

Use `web-read URL` for a single direct HTTPS request. Headers and text are
validated; only UTF-8 or ASCII text/plain or text/html are supported.
There is no redirect following, credentials, cookies, proxy inference,
execution or loading of subresources. Both search and page retrieval bound
the response body to 512 KiB. Socket timeouts and a between-read time budget
(1–120 seconds, default 30) are not a hard DNS/header deadline. HTTPS uses
normal certificate and hostname validation. These are user-selected network
targets, not an SSRF sandbox for automated model-selected URLs.

The HTML parser removes common script/style/hidden blocks and extracts
text without rendering CSS or executing scripts; malformed markup,
navigation, hidden or unrelated text may still appear. The text excerpt
is capped at 6000 characters; truncation is flagged. No PDF, binary, image
or dynamic browser support, no web cache. Text is escaped for terminal
display. Source text is untrusted, including possible prompt injection.

`web-summary URL --profile NAME --question "..." ` fetches the page before
showing the endpoint, model, exact extracted excerpt and user question.
The source request has already occurred at preview time. Only after exact
SEND approval is the excerpt/question sent to the selected AI endpoint;
source labels identify the excerpt as [1]. The selected URL (including its
query parameters) is shown locally but is not sent as model metadata;
content itself could still contain URLs, personal information or secrets.
Never put credentials in a URL or share sensitive source text without
review. Model output is text-only, escaped, and may cite [1] incorrectly
or hallucinate. MOXYSHELL prints the actual retrieved source link
independently of the model. No answer verification, autonomous tool calls,
result uploads to other endpoints or ongoing conversation is performed.

## Local AI

Start Ollama separately, then discover the model IDs advertised by the server:

```bash
moxyshell ai-models
```

Choose an installed chat model from that list (embedding-only models are not
chat models). For example, if the server advertises `qwen3.5:4b-q4_K_M`:

```bash
moxyshell ai --model qwen3.5:4b-q4_K_M --timeout 120 --max-tokens 4096 "Explain what git status does."
```

The default base URL is `http://127.0.0.1:11434/v1`; substitute a model
actually installed on your machine. For another compatible local server,
specify its base URL (not the full chat completions endpoint):

```bash
moxyshell ai-models --base-url http://127.0.0.1:1234/v1
moxyshell ai --base-url http://127.0.0.1:1234/v1 --model my-model "Hello"
```

## Cloud-compatible AI

Set a provider's key in an environment variable outside the application.
Use the name of that variable, never its value, as a command argument:

```bash
moxyshell ai --base-url https://api.openai.com/v1 --model YOUR_MODEL --api-key-env OPENAI_API_KEY "Explain a shell pipeline."
```

To list advertised models on a compatible provider, use `ai-models` with the
same `--base-url`, `--api-key-env` and `--timeout` options. Discovery sends a
GET request to `/models`, without a prompt. It does not install models, test
chat capabilities, or follow provider pagination. Some servers do not support
this endpoint; an explicit model ID can still be used for chat.

Replace the model with one your provider supports. The first adapter supports
the OpenAI-compatible chat completions JSON subset, including text responses
and the `max_tokens` parameter. Providers with other formats, function calls and automatic execution
are not supported. SSE streaming is available as an explicit option. Interactive text conversations use the same adapter.
Some providers or models reject the legacy parameter; use a compatible model.
Real provider compatibility is subject to testing, and cloud API calls can
incur charges under the user's provider account.

## Dedicated OpenAI Responses provider

The default `compatible` provider remains unchanged (including Ollama).
An explicit `--provider openai` selects the official Responses API at
`https://api.openai.com/v1`. It requires an explicitly named API key
environment variable and an accessible model ID. Do not put the key value
in command arguments, URLs, profiles, logs, or source code. A ChatGPT
subscription is not an API credential. API usage may incur provider charges.

```bash
moxyshell ai-models --provider openai --api-key-env OPENAI_API_KEY
moxyshell ai-profile add openai-cloud --provider openai --model YOUR_MODEL --api-key-env OPENAI_API_KEY
moxyshell ai --profile openai-cloud "Explain binary search."
moxyshell ai-chat --profile openai-cloud
```

Replace `YOUR_MODEL` with a text-capable Responses model available to your
API account. The dedicated adapter does not accept alternative endpoint URLs,
uses the Responses API `max_output_tokens` option and requests `store: false`.
It sends only explicit prompt/conversation text, requests no tools and does
not use remote conversation IDs. Requesting no response storage does not
guarantee that the provider retains no abuse-monitoring or other logs.
Only completed text/refusal messages or token-limit partial text are supported;
reasoning metadata is ignored, tool outputs are rejected, and incomplete turns
are not retained. This adapter is initially buffered only; do not use
`--stream` with it. Switching to it from streaming chat is rejected without
changing the old target; start chat without streaming to select it.
Model listing uses the existing `/models` endpoint and does not establish
chat compatibility for every model. No live API account was used in tests.

Official reference: https://developers.openai.com/api/reference/resources/responses/methods/create

## Dedicated OpenRouter and Groq providers

Use `--provider openrouter` or `--provider groq` to select the official
HTTPS endpoint without entering a URL. Both use the existing text-only
Chat Completions adapter, including SSE streaming and model discovery.
The endpoints are pinned to `https://openrouter.ai/api/v1` and
`https://api.groq.com/openai/v1` respectively. Each requires an explicit
API key environment variable name. For custom endpoints, use `compatible`.

Set your own keys in the current environment before making requests.
The following examples assume those variables have already been configured:

```bash
moxyshell ai-profile add openrouter-native --provider openrouter --model openrouter/free --api-key-env OPENROUTER_API_KEY
moxyshell ai-chat --profile openrouter-native --stream --timeout 120

moxyshell ai-models --provider groq --api-key-env GROQ_API_KEY
moxyshell ai-profile add groq-cloud --provider groq --model YOUR_MODEL --api-key-env GROQ_API_KEY
moxyshell ai --profile groq-cloud --stream "Explain binary search in three sentences."
moxyshell ai-chat --profile groq-cloud --stream --timeout 120
```

Choose an accessible text-chat model from discovery; advertised models are
not necessarily chat-compatible or free. OpenRouter's free router may
select different models and may be subject to provider limits. Requests
may incur charges; check account quotas and billing first.
The shared adapter currently sends the legacy `max_tokens` option
(which Groq documents as deprecated); models requiring a different
request format are not supported. The model list retains the existing
1 MiB response and 1,000-entry limits, so a large catalogue may fail
discovery; a known model ID can still be used directly.

Existing compatible profiles are unchanged. A new profile name is
recommended for dedicated providers rather than overwriting old profiles.
Use `/switch NAME` in interactive chat to select a different profile;
the conversation context is cleared before any subsequent request.
Cloud inference runs remotely; no local model download or GPU is
required for the client. The shared HTTP transport identifies itself using
its MOXYSHELL application user-agent instead of Python's default identity.
A provider can still deny requests; the client does not retry with other
identities, follow redirects, or use inherited HTTP proxies. Prompts and retained text are sent to the
selected service. No credentials or live service calls are needed for
the automated tests.

Official references:
- https://openrouter.ai/docs
- https://console.groq.com/docs/openai
- https://console.groq.com/docs/api-reference

## Dedicated Google Gemini provider

The `gemini` provider uses Google's native REST `generateContent` API
at `https://generativelanguage.googleapis.com/v1beta`. It accepts only
the fixed official endpoint and an explicit API key environment variable
name. The key is sent in Google's `x-goog-api-key` header, never the URL.
Configure your own key from Google AI Studio in the current environment.

```bash
moxyshell ai-models --provider gemini --api-key-env GEMINI_API_KEY
moxyshell ai-profile add gemini-cloud --provider gemini --model YOUR_MODEL --api-key-env GEMINI_API_KEY
moxyshell ai --profile gemini-cloud "Explain binary search in two sentences."
moxyshell ai-chat --profile gemini-cloud --timeout 120
```

Choose a text-capable model accessible to your account (use the bare ID,
without the `models/` prefix). Discovery filters the first page to models
advertising `generateContent`; other modalities may still be advertised.
It does not paginate automatically or guarantee access to a particular
model. Known model IDs can be entered directly.

The adapter sends explicit text and bounded retained history, maps assistant
messages to Google's model role, and expects one candidate with
`maxOutputTokens` set to the CLI limit. It leaves candidate count at the
provider default because Gemini 3 and 4 do not support that parameter. Thinking can consume tokens in that
limit. Thought metadata is not displayed or retained. Tool calls, non-text
parts, blocked or unsuccessful responses are rejected. Token-limit partial
responses are not retained in history. No tools, provider-side conversation
IDs, or automatic model fallback are requested.

This initial adapter supports **buffered text only**, not SSE streaming.
Use chat without `--stream` when selecting Gemini. Switching to Gemini
from a streaming chat is rejected without changing the previous target.
All existing bounds and network protections remain in place.
API usage is subject to the user's account limits and billing; no live
Google API key was used for automated tests.

Official references:
- https://ai.google.dev/api/generate-content
- https://ai.google.dev/api/models
- https://aistudio.google.com/apikey

## Dedicated Anthropic Claude provider

`--provider anthropic` selects the native Claude Messages API at
`https://api.anthropic.com/v1`. It sends the explicitly selected API key
environment variable as a bearer credential and pins the
`anthropic-version: 2026-10-21` header. No alternate endpoint is allowed.
Use a developer key scoped to a workspace that can use the chosen model;
organization-scoped keys requiring a separate workspace header are not
supported by this adapter.

```bash
moxyshell ai-models --provider anthropic --api-key-env ANTHROPIC_API_KEY
moxyshell ai-profile add claude-cloud --provider anthropic --model YOUR_MODEL --api-key-env ANTHROPIC_API_KEY
moxyshell ai --profile claude-cloud "Explain binary search."
moxyshell ai-chat --profile claude-cloud --timeout 120
```

Only configure a key if you intend to use the live service. There is no
key requirement for installing MOXYSHELL, running unit tests, or using
your other providers. A saved profile records only the environment
variable name; a missing key prevents a network request. Account usage
may incur charges. Model discovery returns IDs from the first page
without testing individual model access.

The adapter requests buffered text, sends only the explicit prompt and
bounded conversation history, and sets the requested output token limit.
No tools, remote conversation IDs, automatic fallback, or extended
thinking configuration is requested. Text is sanitized for terminal
display, thinking blocks are ignored, and tool/non-text outputs and
unsupported stop reasons are rejected. Token-limit partial responses are
not retained in history. SSE streaming is not yet supported; switching to
this provider from a streaming chat is rejected without changing the
previous configuration. No live credentials were used in the tests.

Official references:
- https://platform.claude.com/docs/en/api/overview
- https://platform.claude.com/docs/en/api/messages/create
- https://platform.claude.com/docs/en/api/models/list

## AI command suggestions (preview only)

Ask for an operating-system command in natural language:

```bash
moxyshell ai-suggest --profile PROFILE_NAME "List Python files in the current directory."
moxyshell ai-suggest --profile PROFILE_NAME --target linux-bash "Show available disk space."
```

Replace `PROFILE_NAME` with a saved profile. The same explicitly selected
provider/model/key options as `ai` are supported. The preview uses a
buffered request, even when the provider normally supports streaming.
Use `--target` to specify a shell: `windows-powershell`, `windows-cmd`,
`windows-pwsh`, `linux-bash`, `linux-zsh`, `linux-sh`, `linux-pwsh`,
`macos-zsh`, `macos-bash`, `macos-sh` or `macos-pwsh`. Otherwise the
normal MOXYSHELL native launcher supplies a shell-family hint to its children;
outside a launched shell, the configured native shell preference or platform
default is used. If you switch shells again inside that session, explicitly
select `--target` because the hint may be stale. It is not a security or
privilege check. For example, CMD uses `cls` to clear the screen:

```powershell
moxyshell ai-suggest --profile PROFILE_NAME --target windows-cmd "Clear the screen."
```

No actual executable path,
current directory, environment data, local files or history is sent;
the request contains the explicit task, target OS/shell and formatting
instructions. Avoid entering secrets or private content, especially
when using a cloud endpoint.

A valid response contains one single-line command (or null), a single-line
explanation and a model-estimated risk label. The preview refuses malformed,
oversized, truncated, multi-line or nonprintable suggestions. The
model is asked to prefer non-destructive commands, but these constraints
are **not a shell syntax validator, risk classifier, sandbox or guarantee
of safety**. A syntactically acceptable line may contain multiple operations.
Inspect every suggestion and its effects before manually choosing to use it.
No command will be executed by this subcommand, no output will be captured
from the shell and no proposed command is persisted by MOXYSHELL.

## Saved endpoint profiles

Create a profile explicitly (no network request is made):

```bash
moxyshell ai-profile add local --model qwen3.5:4b-q4_K_M
moxyshell ai-profile list
moxyshell ai-profile show local
moxyshell ai-models --profile local
moxyshell ai --profile local --max-tokens 4096 "Explain Git branches."
```

Use a model actually advertised by your endpoint. For a remote compatible
provider, supply `--base-url https://YOUR_ENDPOINT/v1` and, if needed,
`--api-key-env YOUR_API_KEY_ENV` when adding the profile. Set the actual key
in that environment variable separately. Never put secrets in the model ID,
URL, or profile name. The JSON file records provider/endpoint/model and the optional
environment variable name, not its value; it is not encrypted. Profiles
are stored under `~/.moxyshell/ai-profiles/`. Existing compatible profiles remain
version 1; dedicated provider profiles use version 2. No profile is selected
automatically, and saving/listing/showing profiles never contacts a provider.
To change a profile, explicitly remove it using `ai-profile remove NAME`
before adding a replacement. Profile options cannot be combined with a
separate model, URL or credential option; `--timeout` and `--max-tokens`
remain per-request settings. An interrupted write may leave an invalid
profile; remove and recreate it if needed.

## Interactive AI chat

```bash
moxyshell ai-chat --profile coder --timeout 120
```

Or use `--model MODEL_ID` and optional endpoint/auth arguments instead of a
profile. An interactive terminal is required. Each turn sends the current
prompt and retained user/assistant messages to the selected endpoint.
Remote provider requests may use more tokens and incur costs. The default
history is eight completed turns; `--history-turns` accepts 0–16, where
zero disables retention. The aggregate message text is capped at 32,768
Unicode code points (not a model-specific token budget); older complete
pairs are dropped to fit. Providers may have lower context limits.
Failed, empty, truncated and oversized turns are not retained.
Responses are text-only. The default still waits for a complete reply.

Local chat controls:

- `/help`: show chat controls.
- `/models`: explicitly request model IDs from the current endpoint (network).
- `/profiles`: list locally saved profiles (offline).
- `/switch NAME`: select a saved profile, including its endpoint and optional key variable name.
- `/model ID`: select a model ID on the current endpoint, retaining its credential configuration.
- `/info`: display active settings; no key value is printed.
- `/status`: display retained turn count and character count (not token usage).
- `//TEXT`: send a prompt beginning with a literal slash; unknown single-slash controls are kept local.
- `/reset`: clear in-memory context (does not erase provider logs or console scrollback).
- `/exit`: leave chat; Ctrl+C also ends the session.

Every successful model or profile switch, even to the same target, clears retained
conversation context. A failed switch leaves the old configuration and context
unchanged. Switching itself makes no network request. Saved profile files are not
changed, and timeout, output and history limits and streaming mode remain the
same during the session. Subsequent explicit prompts use the displayed endpoint.
A provider may reject an unadvertised model.\n\nNo transcript is saved by MOXYSHELL; terminal software or the chosen provider
may retain its own logs. No AI output is executed as a shell command.

## Live response streaming

Use `--stream` on either one-shot or interactive chat with the compatible, OpenRouter or Groq provider:

```bash
moxyshell ai --profile coder --stream --timeout 120 "Explain binary search."
moxyshell ai-chat --profile coder --stream --timeout 120
```

The selected provider must support OpenAI-compatible server-sent events
(SSE), with a text choice, finish reason (`stop` or `length`), and
`[DONE]` marker. A single repeated terminal reason with empty content and
usage metadata is accepted, as observed in OpenRouter-compatible streaming.
Extra text, conflicting finish reasons and provider-reported errors still fail;
provider error payloads are not printed. There is no automatic retry or buffered fallback.
Only sanitized content deltas are displayed; reasoning metadata and usage
metadata are not shown, and tool calls are not supported.
Stream framing counts toward the 1 MiB response byte limit, with additional
64 KiB line and 128 KiB event limits. The provider may enforce smaller
limits. Output appears as chunks arrive rather than after the entire reply.
A truncated, cancelled, invalid or disconnected response is not added to
conversation context. During a streamed chat response Ctrl+C closes the
client response and returns to the prompt; Ctrl+C at the chat prompt exits.
This does not guarantee cancellation of inference on the remote provider.
One-shot Ctrl+C exits with status 130. Timeouts remain per socket operation,
not absolute request deadlines.

## Offline diagnostics

```bash
moxyshell doctor
```

Shows host information (unless hidden using `MOXYSHELL_HIDE_HOST_INFO=1`),
current process peak memory and cumulative CPU time. The memory probe is
best effort on Windows, Linux and macOS, and shows Unknown if unavailable.
These readings exclude separate Ollama/native processes, do not measure
idle resource usage, and do not contact an AI provider.

## Safety and privacy

- One-shot chat sends the explicitly supplied prompt and model name;
  interactive chat additionally sends bounded in-memory conversation context.
  Neither attaches filesystem data, shell history, hostname or automatic system context.
- The request does not follow redirects or inherit proxy configuration.
- Non-loopback endpoints require HTTPS. The user is responsible for trusting
  the chosen endpoint and local server.
- No key is sent unless the user specifies an environment variable name.
  Credentials and conversation contents are not saved by the gateway.
- Prompts passed on a command line can be visible in shell history and process
  listings. Do not include secrets.
- Prompts are limited to 32,768 Unicode code points; responses to 1 MiB.
  The default requested output budget is 2,048 tokens; `--max-tokens`
  accepts 1–8,192. The provider may enforce a lower limit. When it reports
  `finish_reason: length`, a warning is written to stderr; the partial text
  remains on stdout. Discovery accepts at most 1,000 model entries.
  For streaming, framing counts toward the 1 MiB response limit.\n  Default network timeout is
  30 seconds per socket operation (not an absolute wall-clock deadline).
- Response text is printed after filtering terminal control characters. Explicit
  Unicode bidirectional formatting controls appear as visible `\uXXXX` escapes
  in buffered and streamed chat output and endpoint displays. Ordinary Unicode
  letters, including RTL text, and joiners remain supported. This display-only
  transformation does not alter retained chat context or structured action data.
  It does not prevent visually similar characters, deceptive text, or false
  claims. Model text is not interpreted as code.
- The AI gateway is not a permission or isolation boundary for native commands.

The existing default launch remains `moxyshell` (or `moxyshell --virtual`).
Development changes should be tested before publishing a new release.

## Approval-controlled AI actions

```bash
moxyshell ai-action --profile PROFILE_NAME "Show free disk space on this volume"
moxyshell ai-action --profile PROFILE_NAME "List the immediate entries in the current directory"
moxyshell ai-action --profile PROFILE_NAME "Show Python version and logical CPU count"
```

The selected endpoint receives the user prompt and a fixed action catalog, not the current directory, file names or contents, host diagnostics, chat history or output. The user should not include sensitive material in the prompt. The model returns a single action identifier or null; invalid, extra-field, unsupported or truncated responses fail closed. There is no free-form command, argument or path interpretation.

MOXYSHELL displays its own operation description and local scope before asking for the exact input `RUN`. Any other input or EOF cancels, and Ctrl+C interrupts. Non-interactive use is rejected before making an AI request. There is no `--yes` or streaming mode. All actions run through fixed Python APIs at the current user's permissions. Results are displayed locally, not returned to the model.

The catalog supports disk usage of the filesystem containing the current directory, up to 100 immediate directory entry names (not recursive, no file contents; names escaped for terminal safety), and OS identifier/Python version/logical CPU count. Filesystem probes may block on inaccessible or slow mounts; the AI request timeout does not cover local filesystem operations. This is not a security sandbox or a general command execution mechanism. Changes, arbitrary shell execution and automatic retries are not supported.

## Optional local action audit

```bash
moxyshell ai-action --profile PROFILE_NAME --audit "Show free disk space on this volume"
moxyshell ai-audit --limit 20
```

Audit is off by default. When enabled, explicit approval must be recorded before the built-in operation runs. Cancellation and refused proposals do not create records. Each approved operation records a random identifier, UTC approval time, allowlisted action name, outcome and completion time. No prompt, provider, model, credential, path, output or error details are stored. The fixed local SQLite file is `~/.moxyshell/ai-actions.sqlite3`; only the latest 500 approval records are retained, and the viewer reads 1–100 records without contacting a provider or creating a database. A record still marked approved means its final outcome is unknown (e.g., a crash). If final recording fails, the action is not retried automatically. A filesystem probe may still block; auditing does not impose an execution timeout.

The database is unencrypted and is not tamper-proof, a compliance-grade audit trail, or a complete history. On POSIX, the new database is created with owner-only permissions; on Windows it inherits home-directory permissions. Local users and administrators with filesystem access may read or change the log. To remove audit data, close MOXYSHELL processes first and delete the database locally; this does not guarantee secure erasure.

## Explicit workspace scope

```bash
moxyshell ai-action --profile PROFILE_NAME --workspace . --directory moxyshell/services "List immediate directory entries"
```

The optional `--workspace` selects an existing directory, and `--directory` selects an existing relative directory inside it (defaults to `.`). Absolute/drive-relative subpaths, parent traversal, Windows reserved or ambiguous names, symlinks and reparse points at the selected root or descendant directory components are rejected. Both slash conventions are accepted for relative paths. The canonical workspace root and selected directory are displayed before approval. The path and directory identities are checked again immediately before the operation, including after approval and audit recording. Scope validation occurs before contacting the provider. The provider receives only the prompt and the restricted filesystem action catalog, not the selected paths. In workspace mode only disk-space and immediate directory listing are available; disk usage describes the filesystem containing the directory, not the workspace's own size. No file contents are read.

This is not OS-level isolation: filesystem mounts may be present inside the workspace, and a concurrent path replacement between the final check and the actual filesystem call cannot be ruled out. Use trusted local directories; filesystem operations remain subject to current user permissions and may block on slow mounts. No model-defined paths, recursive scans, writes, or arbitrary shell execution are enabled. Without these options the original current-directory behavior remains available. Optional audit records intentionally omit paths.

## Approval-controlled text file creation

```bash
moxyshell ai-create --profile PROFILE_NAME --workspace . --directory docs --filename notes.txt --audit "Draft a short project note"
```

The user must select an existing workspace and a simple new filename ending with lowercase `.txt`. An optional relative directory defaults to the root. Filename characters are restricted to ASCII letters, digits, underscores and hyphens (starting with a letter or digit; maximum 64 characters before the extension); reserved Windows device names are rejected. Existing targets, invalid paths and non-interactive requests are rejected before contacting the provider. The provider receives the prompt and a fixed drafting instruction only, not the selected filename, paths, file contents or local diagnostics.

The model returns a strict JSON object containing a text draft or null. Invalid, truncated, control-containing and oversized drafts are rejected. The preview displays the exact destination, byte length, SHA-256 and every text line in escaped form. Only the exact interactive input `CREATE` authorizes writing those UTF-8 bytes. No shell execution, upload, overwrite, existing-file edit, recursive creation or script-file generation is enabled. The operation uses exclusive creation and never retries automatically. An interrupted or failed write can leave a partial new file; inspect it locally. Optional audit metadata records the action type and outcome without content or paths.

On supported POSIX systems, directory-descriptor-relative creation and no-follow checks provide additional protection against directory substitutions. On Windows, the standard-library implementation uses path revalidation immediately before exclusive creation. Neither is a full sandbox or guarantees confinement under concurrent hostile directory moves or mount changes. Use trusted workspaces and review all generated text. This is experimental, not a production-grade write sandbox.

## Controlled text revision (separate copy)

```bash
moxyshell ai-revise --workspace . --directory docs --source notes.txt --filename revised-notes.txt --profile PROFILE_NAME --audit "Improve clarity"
```

This workflow intentionally does not edit the original in place. Both names follow the simple .txt filename restrictions, and the output must not exist. The selected source must be an existing regular single-link UTF-8 text file of 1–8192 bytes; links, reparse points, hard links, invalid UTF-8 and non-printable controls are refused. LF and CRLF source line endings are accepted; the generated copy uses the AI's validated LF text. No file enumeration or additional source reads are sent to the provider.

Unlike ai-create, revision requires sharing the entire selected source and the user task with the chosen endpoint. MOXYSHELL displays the source contents in escaped form, model and endpoint, and requires exact `SEND` before contacting the provider. Use a trusted local model or review privacy implications first; cancellation before SEND does not transmit the source. After a valid non-identical revision, MOXYSHELL shows a unified escaped line diff, original and new digests, and exact output path. A separate `CREATE` confirmation is required. Cancelling after SEND cannot undo the already-sent request. The original identity and exact bytes are rechecked before sending, after the response, and immediately before output creation. If modified, the revision is refused; the original is never overwritten. The existing exclusive creation primitive and its limitations apply. The optional local audit stores only action metadata, not either filename, source, draft or prompt.

AI output is unverified and may invent facts. This copy-based workflow preserves the original but is not an in-place editor, race-free filesystem sandbox, or protection against disclosure by a selected endpoint. Windows path races and slow filesystem operations remain limitations.

## Offline performance benchmark

```bash
moxyshell doctor --json
moxyshell benchmark --samples 5
moxyshell benchmark --samples 5 --json
```

JSON diagnostics use a versioned format. The benchmark starts 3–20 fresh Python processes running `moxyshell doctor --json` with host detail probes hidden, no model/provider calls, and a 15-second child timeout. Wall time includes launch, imports, diagnostics and exit. CPU time and peak RAM are measured from the child process up to its diagnostic sample point, not the benchmark parent. The report provides minimum/median/maximum elapsed time, median CPU time and maximum available peak RAM with sample count; unsupported memory measurements remain unavailable. Results vary by machine, OS, Python version, import caches and system load. They do not quantify idle interactive-shell, native child-command, GPU, local inference or remote provider usage. JSON output contains no paths, API keys, prompts, or model responses.


## Local web crawling and search

Use `web-crawl` to create a new bounded local index, and `search-local`
to query its cached excerpts without a network or AI provider. The crawler
does not automatically send its results to any AI. See
[web engine](WEB_ENGINE.md) for scope and setup.


For encyclopedia search without a separate search server, use
`web-search QUERY`; explicit `--provider wikipedia` is also supported. The supplied query is sent to the official
English Wikipedia API, not to an AI provider. It is not general web search.


### Local source-code review

From the project root, select a small primary source file and an existing local
AI profile (replace `coder` with your saved profile name):

```text
moxyshell ai-review moxyshell/core/parser.py --profile coder
moxyshell ai-review src/main.py --profile coder --workspace . --question "Explain this code and suggest tests"
```

The current directory is the default workspace. The selected path must
be workspace-relative, with ordinary ASCII components and a supported
code extension (Python, JavaScript/TypeScript, Java, C/C++, C#, Go, Rust,
Ruby, PHP, Swift, Kotlin, or shell scripts). Source must be an ordinary,
single-link, printable UTF-8 file of 1–8192 bytes. Links, reparse points,
hidden path components, common credential filenames and certain likely
credential patterns in the question/source are refused. This screening is
intentionally conservative and incomplete; it cannot establish that a
file is safe to disclose.

Review requires an interactive terminal and a compatible literal loopback
endpoint (for example `http://127.0.0.1:11434/v1`), without an API key.
Cloud providers, hostnames and non-loopback endpoints are rejected. The
local server itself must be trusted: the client cannot establish whether it
logs, retains or forwards requests. The default socket timeout is 120
seconds to allow local model startup; it is not a total inference deadline.

The full question and escaped, numbered source lines are shown before
`SEND`. Only that selected snapshot and fixed review instructions are sent,
not separate path metadata, unselected sibling files or environment variables. Press
Enter instead to cancel; no automatic retry or cloud fallback is used.
The source is rechecked before sending and after the response; if it
changes during inference, the advice refers to the earlier snapshot.
Use a trusted workspace; these are best-effort path and identity checks,
not an OS isolation boundary.

Output is unverified advice, not a static analyzer, automatically applied
patch or executed test. It is displayed as inert text. MOXYSHELL does not
write, execute, edit, install or upload files as part of code review.
#### Evidence-aware review with selected context

Add `--context` once or twice to include related code or tests in the
same approved request:

```text
moxyshell ai-review moxyshell/core/parser.py --profile coder --context moxyshell/core/limits.py --context tests/test_resource_limits.py --question "Review parser correctness using the supplied implementation and tests"
```

The primary file and context files use the same path, content and
credential checks. Maximum three distinct files, 8192 bytes per file
and 16384 bytes combined; the complete serialized prompt must also fit
the 32768-character gateway budget. There is no automatic project scan,
test discovery or hidden file retrieval. Every selected file is previewed
with a stable ID and numbered lines; only the reviewed content, question,
IDs, roles, line numbers and fixed instructions are shared. Paths remain
local unless they appear in the selected text or question. After SEND approval, every selected
snapshot must still match before network transmission; changes during inference produce
a stale-snapshot warning.

With context supplied, MOXYSHELL requests a JSON-schema-constrained
response through the compatible chat-completions API and sets temperature
to zero. The local endpoint must support structured responses; an endpoint
may reject or ignore this option. Compact numbered source text reduces
prompt overhead without dropping selected lines. The model must return
bounded structured findings and limitations. Each finding includes one to
four distinct file/line references. MOXYSHELL checks that each referenced ID and line exists in
the approved snapshot and displays the corresponding local path mapping.
Invalid, duplicate, out-of-range or malformed references and truncated
responses are refused without showing partial findings. There is no
automatic retry or fallback. Errors distinguish invalid JSON, finding
structure and invalid references without displaying the rejected model
response. If the local endpoint does not support structured responses,
review one file without context or choose a compatible local endpoint.
A valid reference does **not** establish
that the claim is factually supported; a model can still misread code.
An empty findings list is not proof of correctness. The original
single-file command retains compatible free-text output.

For large source trees, review small individual files or related groups;
automatic project-wide retrieval, test execution and multi-file changes
remain outside this milestone.

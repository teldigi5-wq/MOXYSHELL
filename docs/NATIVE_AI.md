# Native mode and AI connectivity (unreleased)

The current development branch adds two separate, opt-in capabilities.
The v0.1.0 release and the default virtual environment are unchanged.

## Real system mode

```bash
moxyshell --native
```

The startup banner identifies the selected shell, then hands over the
interactive terminal. On Windows it launches system Windows PowerShell;
on Linux it prefers Bash; on macOS it prefers Zsh. Linux and macOS have
a POSIX sh fallback. Bash, Zsh and PowerShell are launched without the
usual user profile options where supported, and the shell keeps its own
prompt, command grammar, cwd, history and environment. The shell inherits
the caller's working directory and environment. Type `exit` to leave.

Native commands act on real files with the rights of the current user.
Do not run as administrator/root unless you understand the consequences.
There is no sandbox, destructive-command interceptor or native resource
quota in this milestone. The virtual mode's 58 commands are not injected
into the native shell; native commands and installed programs are available.
Explicit native mode refuses non-interactive input/output.

## Local AI

Start Ollama separately, ensure the desired model is installed, then run:

```bash
moxyshell ai --model qwen3.5:9b "Explain what git status does."
```

The default base URL is `http://127.0.0.1:11434/v1`; substitute a model
actually installed on your machine. For another compatible local server,
specify its base URL (not the full chat completions endpoint):

```bash
moxyshell ai --base-url http://127.0.0.1:1234/v1 --model my-model "Hello"
```

## Cloud-compatible AI

Set a provider's key in an environment variable outside the application.
Use the name of that variable, never its value, as a command argument:

```bash
moxyshell ai --base-url https://api.openai.com/v1 --model YOUR_MODEL --api-key-env OPENAI_API_KEY "Explain a shell pipeline."
```

Replace the model with one your provider supports. The first adapter supports
the OpenAI-compatible chat completions JSON subset, including text responses
and the `max_tokens` parameter. Providers with other formats, streaming,
conversation memory, function calls and automatic execution are not supported.
Some providers or models reject the legacy parameter; use a compatible model.
Real provider compatibility is subject to testing, and cloud API calls can
incur charges under the user's provider account.

## Safety and privacy

- The AI model receives only the explicitly supplied prompt and model name;
  no filesystem data, terminal history, hostname or automatic system context.
- The request does not follow redirects or inherit proxy configuration.
- Non-loopback endpoints require HTTPS. The user is responsible for trusting
  the chosen endpoint and local server.
- No key is sent unless the user specifies an environment variable name.
  Credentials and conversation contents are not saved by the gateway.
- Prompts passed on a command line can be visible in shell history and process
  listings. Do not include secrets.
- Prompts are limited to 32,768 Unicode code points; responses to 1 MiB.
  The requested output budget is 2,048 tokens. Default network timeout is
  30 seconds per socket operation (not an absolute wall-clock deadline).
- Response text is printed after filtering terminal control characters.
  It may still contain misleading content. It is not interpreted as code.
- The AI gateway is not a permission or isolation boundary for native commands.

The existing default launch remains `moxyshell` (or `moxyshell --virtual`).
Development changes should be tested before publishing a new release.

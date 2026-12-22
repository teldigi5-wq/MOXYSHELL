# Contributing to MOXYSHELL

Thank you for your interest in improving MOXYSHELL.

## Development Requirements

- Python 3.11 or newer as the target runtime
- Git
- A UTF-8-capable terminal

## Run Locally

```bash
python main.py
```

On systems where Python is named python3:

```bash
python3 main.py
```

## Testing

Before submitting changes, run:

```bash
python -m unittest discover -s tests -v
```

Validate Python syntax:

```bash
python -m compileall -q moxyshell main.py scripts
```

Platform-specific skips may be expected.
Unexpected failures must be investigated.

## Engineering Guidelines

- Keep runtime dependencies minimal.
- Preserve offline functionality.
- Separate business logic from terminal presentation.
- Validate user-controlled input.
- Protect existing virtual filesystem content.
- Include regression tests for bug fixes.
- Maintain Windows and POSIX compatibility.
- Document externally visible behavior changes.

## Adding Commands

When introducing a new command:

1. Implement its controller or supporting service.
2. Register the command with the shell.
3. Add its MoxyAI knowledge entry.
4. Update categorized help information.
5. Add unit and integration tests.
6. Update the command manual and README.
7. Verify the complete regression suite.

## Pull Requests

Each proposed change should include:

- A clear description of the problem.
- A summary of the implementation.
- Relevant test results.
- Documentation updates when required.
- Disclosure of third-party assets or dependencies.

## Security

Do not include:

- Credentials or access tokens
- Private keys
- Personal information
- Local runtime state
- Generated Python caches
- Temporary backups

Avoid exposing host filesystem operations through
virtual shell commands.

## Responsible Development

Respect third-party licenses, asset ownership and
applicable project or competition rules.

Contributions must be compatible with the MIT License.


## Package Verification

Install build tooling in an isolated development environment:

```bash
python -m pip install build
python -m build
python -m moxyshell verify-dist --directory dist --source .
python scripts/verify_installation.py
```

The installation verifier creates a separate environment,
installs the wheel without runtime dependencies, executes
CLI smoke tests and runs the complete regression suite.

Use a clean `dist/` directory containing exactly one wheel.

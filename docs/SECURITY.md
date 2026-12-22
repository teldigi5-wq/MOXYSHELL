# Security policy and trust boundaries

MOXYSHELL is an MIT-licensed experimental terminal and AI integration.
The published v0.1.0 is an alpha, and later development branches are not
security-certified or recommended for unattended or safety-critical use.
There is no guaranteed patch response time or long-term support policy yet.

## Reporting vulnerabilities

Please report suspected security vulnerabilities privately through the
repository's Security tab if private vulnerability reporting is available,
or contact the maintainer privately. Do not post working exploits, tokens,
private files or sensitive diagnostics in public issues. Include the
affected version or commit, OS and Python version, reproducible steps using
non-sensitive test data, actual and expected behavior, and potential impact.
Do not test against systems or accounts you do not own or have permission
to test.

## Trust boundaries

| Surface | Intended boundary | Remaining limitations |
| --- | --- | --- |
| Virtual shell | Virtual workspace, bounded commands and logical storage quotas | Not an OS sandbox or hard memory limit; local state is unencrypted |
| Virtual display | Renderer escapes control characters in virtual command output, editor history/completions, prompt fields and offline assistant/progress output | Not protection against all misleading text; native shell output and OS-managed input echo are outside this boundary |
| Workspace persistence | Bounded snapshot bytes and JSON structure, strict version-1 fields, ordinary single-link leaf checks, candidate validation before restore; temporary-file save, best-effort conflict check and atomic replacement | No encryption, hostile-path confinement or guaranteed power-loss recovery |
| Web information | Explicit target/search query; bounded direct text retrieval; exact SEND approval before model receives excerpt | Search instance may forward/log queries; untrusted source text can mislead models; no browser sandbox or fact-check guarantee |
| System monitor | Explicit local snapshot, optional process names and fixed NVIDIA query with trusted absolute binary path | Process information can be sensitive; OS scope/permissions vary; optional external binary must be trusted; remote mounts may block |
| Real HTTPS download | Explicit user URL, TLS verification, size checks, staged SHA-256, exclusive publication | No content authenticity without trusted hash; not a network or filesystem sandbox; forced termination can leave staging files |
| Native web crawl | Explicit seed, direct HTTPS, checked public numeric address, strict same-origin link queue, conservative robots policy, bounds and exclusive index creation | Not network isolation, full robots implementation, malware scanner or verified facts; untrusted excerpts stored locally |
| Native mode | Explicit launch of the user's OS shell | Real commands have current user permissions; no AI interception or resource sandbox |
| AI chat and suggestions | Explicit endpoint and model, text-only responses, no autonomous shell execution | Provider may log input or return misleading text; local servers are trusted by the user |
| AI actions | Allowlisted built-in operations, exact approval, local results | Read-only probes may block; workspace validation is not OS isolation |
| AI create/revise | Explicit workspace and paths, escaped preview, exclusive new .txt file creation | Concurrent filesystem changes are not fully preventable; interrupted writes may leave partial files |
| AI revision sharing | Exact SEND confirmation before transmitting the selected complete text and task | Remote storage, logging and retention are controlled by the endpoint operator |
| Audit database | Optional local action metadata, bounded retention | Unencrypted and editable; not a tamper-proof or complete audit trail |
| Distribution verifier | Offline consistency checks against a trusted source tree | Not authenticated provenance, malware detection or a security audit |

## User precautions

- Run as a normal user, not an administrator. Review every native command.
- Treat all AI results as untrusted, including suggested commands and claims
  about security. Explicit bidi formatting controls are displayed as escapes
  in AI chat; this does not prevent deceptive text, Unicode lookalikes or
  all forms of display spoofing.
- Virtual terminal output displays ESC, C0/C1 controls (except newline and
  tab in multiline output), explicit bidi controls and lone surrogates as
  visible escapes. Carriage returns are escaped even in CRLF text. Single-line
  fields also escape newline and tab. This applies to displayed text only;
  virtual files, history and pipeline results retain their original contents.
- Keep API keys in the chosen environment variables, not in profiles, source
  files, commit messages, prompts, command-line values or public logs.
- Verify the selected endpoint before sending prompts or documents; only
  share material you are permitted to send. Local inference is private only
  to the extent that the chosen local server and its configuration are trusted.
- Use trusted local workspaces for file actions. Keep backups and review the
  exact SEND and CREATE previews. Do not treat a workspace as confinement
  against hostile concurrent processes or mounts.
- Install only artifacts obtained through sources you trust. Compare hashes
  and verify distributions against the intended source before installation.

See [native mode and AI integration](NATIVE_AI.md) for protocol, privacy, and
filesystem details, and the [production readiness roadmap](PRODUCTION_READINESS.md)
for work still required before a stable release.

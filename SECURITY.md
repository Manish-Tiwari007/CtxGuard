# Security Policy

## Supported Versions

Security fixes apply to the latest released minor version (`0.1.x`).

## Scope and Honest Guardrails

1. **Redaction Is Best-Effort**: Built-in secret detection masks known token signatures and high-entropy assignments, but cannot detect every custom credential format. Never treat `--redact` as an authorization or compliance boundary; exclude sensitive paths explicitly in `.ctxguardignore`.
2. **Untrusted Repository Isolation**: `ctxguard` passes explicit Git `-c` flags suppressing external diff drivers, hooks, and fsmonitor hooks from target repositories.
3. **MCP Containment**: `ctxguard mcp` operates strictly read-only inside `--workspace` and rejects path traversals or external symlinks.

## Reporting a Vulnerability

Please report suspected vulnerabilities privately via GitHub Security Advisories (`Security > Advisories > Report a vulnerability`) rather than opening a public issue. Include reproduction steps, affected version, and minimal proof-of-concept inputs.

# Repository Coding Standards for CtxGuard

1. Target Python 3.11+ with `src/ctxguard/` package layout and PEP 561 `py.typed` marker.
2. Require complete type annotations on all functions, methods, and module constants (`mypy --strict` must pass).
3. Keep domain logic pure and decoupled from CLI (`typer`) and MCP I/O layers so core modules are unit-testable without subprocesses or stdio mocking.
4. Never shell out with `shell=True`; pass argument arrays to `subprocess.run` and route all Git commands through `ctxguard.git_safe`.
5. Never execute external drivers or hooks from a target repository's `.git/config`; pass safe `-c` overrides on every Git invocation.
6. Enforce workspace boundary containment (`resolved_path.is_relative_to(workspace_root)`) before reading any file path or following any symlink.
7. Treat secret redaction as a best-effort content guardrail, never print raw matched secret substrings to stdout, stderr, or logs, and document this boundary accurately.
8. Validate live PyPI queries strictly against `https://pypi.org/pypi/<pkg>/json` over HTTPS with timeouts; never download or install wheels/sdists during `ctxguard check`.
9. Maintain deterministic output ordering (lexicographically sorted relative paths inside priority tiers) across `pack`, `budget`, and `check`.
10. Write or update `pytest` tests before or alongside every behavioral change; do not merge failing checks or `# type: ignore` suppressions without an inline justification.
11. Keep runtime dependencies minimal (`typer`, `rich`, `httpx`, optional `tiktoken` and `mcp` extras) and support full offline operation for `pack`, `budget`, and `check --offline`.
12. Consult `.specify/memory/constitution.md` and the active feature specification under `specs/` before introducing new CLI flags or output schemas.

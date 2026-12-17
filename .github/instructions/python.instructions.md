---
description: "Python 3.11+ coding, typing, testing, and safe-subprocess conventions for CtxGuard."
applyTo: "src/**/*.py,tests/**/*.py"
---

# Python Module & Test Standards

- Use `from __future__ import annotations` only when forward references require it; prefer Python 3.11+ native syntax (`list[str]`, `dict[str, int]`, `X | Y`, `StrEnum`, `tomllib`).
- Represent domain records with immutable `@dataclass(frozen=True, slots=True)` structures in `ctxguard.models`.
- Raise domain-specific exceptions inherited from `CtxGuardError` (defined in `ctxguard.errors`) rather than leaking raw `OSError`, `subprocess.CalledProcessError`, or HTTP client exceptions across boundaries.
- Use `pathlib.Path` everywhere for filesystem operations; convert to POSIX-style relative strings (`rel_path.as_posix()`) for serialized output and sorting.
- All Git operations must flow through `ctxguard.git_safe.run_git()` with explicit timeout, disabled config hooks, and credential-redacted logging.
- Tests must use `tmp_path` fixtures with real temporary Git repos initialized via `git init` for integration cases—avoid mocking away path traversal or subprocess argument construction.
- Never include real-looking credential prefixes that trigger GitHub push protection inside test literals unless constructed dynamically at test runtime (e.g., `"sk-" + "test" + "0" * 32`).

# Technical Implementation Plan: CtxGuard Core

- Feature Spec: `specs/001-ctxguard-core/spec.md`
- Constitution: `.specify/memory/constitution.md`

## 1. Technology Stack Decisions

- **Language & Runtime**: Python 3.11+ (uses built-in `tomllib`, `sys.stdlib_module_names`, `difflib`, `pathlib`, `dataclasses`).
- **Package Manager & Build**: `uv` for local dev/CI; `hatchling` build backend in `pyproject.toml` using `src/ctxguard/` layout.
- **CLI Framework**: `typer` (>=0.12) with `rich` for terminal formatting and structured JSON/XML/Markdown emission.
- **HTTP Client (Live PyPI Checks)**: `httpx` (>=0.27) with strict timeouts (`5.0s`), TLS verification enabled, and `follow_redirects=False` (or domain-pinned redirects within `pypi.org`), plus injected `httpx.MockTransport` for offline unit tests.
- **Token Counting**: Optional dependency `tiktoken` (`[project.optional-dependencies] tokens = ["tiktoken>=0.7"]`) with zero-dependency deterministic fallback (`max(1, (len(text) + 3) // 4)`).
- **MCP Server**: Official Python `mcp` SDK (`[project.optional-dependencies] mcp = ["mcp>=1.2"]`) running over `stdio` transport; core business functions remain callable even if `mcp` optional extra is omitted.
- **Quality Toolchain**: `ruff` (lint + format), `mypy --strict`, `pytest` + `pytest-cov`.

## 2. Package Architecture (`src/ctxguard/`)

- `src/ctxguard/models.py`: Frozen dataclasses (`SourceCandidate`, `RedactionFinding`, `ContextSlice`, `PackResult`, `ModelCostEstimate`, `BudgetReport`, `DependencyFinding`).
- `src/ctxguard/errors.py`: Typed error hierarchy (`CtxGuardError`, `WorkspaceBoundaryError`, `GitExecutionError`, `NetworkLookupError`).
- `src/ctxguard/fs_guard.py`: Canonical root validation (`resolve_safe_path`), symlink containment, binary detection (NUL-byte heuristic), and pure-Python `.gitignore`/`.ctxguardignore` glob matching using `fnmatch`/regex translation with zero extra dependencies.
- `src/ctxguard/git_safe.py`: Hardened `git` wrapper passing `-c protocol.file.allow=never -c core.fsmonitor=false -c core.hooksPath=<os.devnull> -c diff.external= -c gpg.program=false -c credential.helper=`, URL secret scrubbing, NUL-delimited `diff --name-only -z`, and untracked file discovery.
- `src/ctxguard/tokenizer.py`: `TokenCounter` protocol implementing `TiktokenCounter` (if installed) and `HeuristicCounter`, plus indicative pricing calculator from bundled `data/pricing.json` or `--pricing`.
- `src/ctxguard/redactor.py`: Rule-based + Shannon-entropy credential detector masking common provider/token/private-key patterns to `[REDACTED:<RULE_ID>]` while tracking counts without storing raw secrets.
- `src/ctxguard/packer.py`: Priority tiering (Tier 1 changed/untracked, Tier 2 local Python AST import neighbors, Tier 3 root metadata like `pyproject.toml`/`README.md`), greedy token-budget packing, hunk fallback for oversized files, and Markdown/XML/JSON renderers.
- `src/ctxguard/pypi_checker.py`: Extracts imports via `ast.parse` and dependencies from `pyproject.toml` (`tomllib`) / `requirements*.txt`; filters `sys.stdlib_module_names` and local packages; checks Damerau-Levenshtein typosquat distance against bundled `data/top_pypi.json` and optional live `https://pypi.org/pypi/<pkg>/json` queries.
- `src/ctxguard/mcp_server.py`: Workspace-pinned stdio MCP server registering `pack_diff`, `check_dependencies`, and `estimate_budget` read-only tools.
- `src/ctxguard/cli.py`: Typer entry point wiring `pack`, `budget`, `check`, and `mcp` subcommands with deterministic exit codes (`0`, `1`, `2`).

## 3. Constitution Compliance Check

- **Article I (Security)**: Enforced centrally in `git_safe.py`, `fs_guard.py`, `redactor.py`, and `pypi_checker.py`.
- **Article II (Offline)**: Zero required network calls for `pack`, `budget`, and `check --offline`; optional extras (`tiktoken`, `mcp`) degrade cleanly with explicit error/fallback.
- **Article III (Typing/Testability)**: Zero business logic inside `cli.py` or `mcp_server.py`; pure functions/classes in core modules.

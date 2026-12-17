# Implementation Task Breakdown (`001-ctxguard-core`)

Execute tasks sequentially respecting dependencies. Tasks marked `[P]` may execute in parallel once prior phases complete. Write tests first inside each task.

## Phase 1: Project Scaffolding and Core Models
- [ ] **T001** Verify `pyproject.toml` and create `src/ctxguard/__init__.py`, `src/ctxguard/py.typed`, and `src/ctxguard/errors.py` matching `plan.md`.
- [ ] **T002** Create `src/ctxguard/models.py` with all frozen dataclasses and enums from `data-model.md`.
- [ ] **T003** Create bundled data assets `src/ctxguard/data/pricing.json` and `src/ctxguard/data/top_pypi.json` (canonical PEP 503 names) plus loader tests.

## Phase 2: Security Boundaries (Filesystem, Git, Redaction)
- [ ] **T004** Write failing tests in `tests/test_fs_guard.py` (traversal `..`, external symlink escape, binary detection, `.gitignore`/`.ctxguardignore`), then implement `src/ctxguard/fs_guard.py`.
- [ ] **T005** Write failing tests in `tests/test_git_safe.py` (using a `tmp_path` repo with malicious `.git/config` `diff.external` and URL credential strings), then implement `src/ctxguard/git_safe.py`.
- [ ] **T006** [P] Write failing tests in `tests/test_redactor.py` (synthetic keys, private key headers, entropy fallback, ensuring raw secrets never appear in findings), then implement `src/ctxguard/redactor.py`.

## Phase 3: Tokenization and Budget Reporting (`US2`)
- [ ] **T007** Write failing tests in `tests/test_tokenizer.py` covering deterministic heuristic fallback, optional `tiktoken` detection, and custom pricing JSON override, then implement `src/ctxguard/tokenizer.py`.

## Phase 4: Diff-First Context Packer (`US1`)
- [ ] **T008** Write failing tests in `tests/test_packer.py` covering Tier 1/2/3 ranking, AST local import discovery, strict `--max-tokens` cap, oversized hunk truncation, and deterministic output sorting.
- [ ] **T009** Implement `src/ctxguard/packer.py` including Markdown, XML, and JSON renderers (`--redact`, `--fail-on-secret`).

## Phase 5: Supply-Chain & Slopsquat Checker (`US3`)
- [ ] **T010** Write failing tests in `tests/test_pypi_checker.py` covering `pyproject.toml`, `requirements*.txt`, AST imports, stdlib/local exclusion, PEP 503 normalization, Damerau-Levenshtein typosquat heuristics, and mocked `httpx` PyPI responses (`200`, `404`, timeout).
- [ ] **T011** Implement `src/ctxguard/pypi_checker.py` with domain-pinned `https://pypi.org/pypi/.../json` queries and `--offline` mode.

## Phase 6: CLI Surface (`US1`, `US2`, `US3`)
- [ ] **T012** Write CLI integration tests in `tests/test_cli.py` using Typer `CliRunner` asserting exact subcommands, flags, stdout/stderr separation, and exit codes `0`, `1`, `2`.
- [ ] **T013** Implement `src/ctxguard/cli.py` wiring `pack`, `budget`, and `check`.

## Phase 7: Read-Only Sandboxed MCP Server (`US4`)
- [ ] **T014** Write failing tests in `tests/test_mcp_server.py` verifying `pack_diff`, `check_dependencies`, `estimate_budget`, path escape rejection, and zero writes.
- [ ] **T015** Implement `src/ctxguard/mcp_server.py` and wire `ctxguard mcp` in `src/ctxguard/cli.py`.

## Phase 8: CI/CD, Documentation Convergence, and Release Readiness
- [ ] **T016** [P] Verify `.github/workflows/ci-and-release.yml` passes all lint, strict `mypy`, and cross-platform `pytest` checks.
- [x] **T017** [P] Verify `README.md` examples and `specs/001-ctxguard-core/quickstart.md` match actual CLI help output and exit codes.
- [ ] **T018** Run final `/pre-release-audit` check and tag `v0.1.0` for PyPI OIDC Trusted Publishing.

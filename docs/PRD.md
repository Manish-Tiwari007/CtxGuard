# Product Requirements Document: CtxGuard

- Document Status: Approved Blueprint (v1.0)
- PyPI Distribution: `ctxguard-ai` (Python 3.11+); import package and CLI: `ctxguard`
- License: MIT
- Primary Interfaces: CLI (`ctxguard`), Read-Only MCP Server (`ctxguard mcp`), CI JSON Output

## 1. Executive Summary and Problem Statement

AI coding workflows routinely fail along three predictable fault lines: developers overflow token budgets and leak credentials by pasting unpruned full-repository dumps into chat windows; repository packers that invoke native `git` commands risk arbitrary command execution from crafted `.git/config` hooks or credential exposure in remote URLs; and open-source maintainers face review fatigue from bloated AI-generated pull requests containing hallucinated or typosquatted PyPI dependencies ("slopsquatting").

`ctxguard` is an open-source, local-first Python CLI and read-only Model Context Protocol (MCP) server built to make AI-assisted coding and pull-request triage token-efficient, reproducible, and safer by default. Rather than dumping entire repositories indiscriminately, `ctxguard` ranks `git diff` hunks, changed modules, and immediate local imports inside a strict token budget, masks common secret formats while suppressing untrusted Git config execution, prices prompts offline, and validates newly added Python dependencies against PyPI metadata before installation or merge.

## 2. Target Personas

1. **Open-Source Maintainer (Primary)**: Reviews community and AI-assisted pull requests, needs rapid context for diff review, wants automated CI detection of hallucinated or suspiciously named PyPI packages, and requires predictable, non-destructive tooling.
2. **AI-Assisted Developer / Solo Builder**: Uses GitHub Copilot, Codex CLI, Claude Code, or web chat interfaces daily and needs exact, budgeted repository context without leaking `.env` tokens or overspending on oversized prompts.
3. **Agent / IDE Integrator**: Connects an AI coding assistant via local stdio MCP (`ctxguard mcp`) and requires workspace-confined, read-only context retrieval with deterministic structured errors.

## 3. Product Goals and Non-Goals

### Goals
- **G1 (Diff-First Budgeting)**: Automatically prioritize uncommitted changes, branch diffs, or PR diffs within a hard `--max-tokens` cap rather than truncating arbitrarily mid-file.
- **G2 (Defense-in-Depth Redaction & Git Isolation)**: Mask recognized secret patterns by default (`--redact` enabled out of the box), isolate Git subprocesses from target `.git/config` execution hooks, and strip credentials from remote URLs before logging.
- **G3 (AI Supply-Chain Gate)**: Detect non-existent PyPI packages (hallucinated imports/dependencies) and edit-distance typosquats in changed files or manifests with deterministic CI exit codes.
- **G4 (Zero-Secret Packaging & Portability)**: Ship as a pure-Python 3.11+ package with minimal runtime dependencies, offline fallback modes, and OIDC Trusted Publishing on PyPI.

### Non-Goals (Out of Scope for v0.1)
- Replacing full enterprise SAST/DAST scanners or acting as a cryptographic authorization boundary (pattern-based redaction is explicitly documented as a best-effort safeguard, not an access boundary).
- Supporting non-Python dependency registries (npm, Cargo, Go) in `v0.1.0` (scheduled for `v0.3.0` extensible plugins).
- Providing a cloud-hosted SaaS backend, telemetry collection, or remote repository cloning over unauthenticated HTTP endpoints.

## 4. Functional Requirements

| ID | Requirement | Priority | Acceptance Criterion |
| :--- | :--- | :--- | :--- |
| FR-001 | Diff-Prioritized Packing (`ctxguard pack`) | P0 | Given a Git repo and `--base` or working-tree diff, ranks changed files first, followed by directly imported local files, fitting strictly within `--max-tokens` (`--format markdown|xml|json`). |
| FR-002 | Secret Redaction (`--redact` default on) | P0 | Scans packed slices with pattern + entropy rules, replaces matches with `[REDACTED:<RULE_ID>]`, emits stderr summary without printing secret values, and exits `2` if `--fail-on-secret` is passed. |
| FR-003 | Safe Git Subprocess Isolation | P0 | All `git` invocations pass `-c protocol.file.allow=never -c core.fsmonitor=false -c core.hooksPath=<null> -c diff.external= -c gpg.program=false -c credential.helper=`; URLs containing userinfo or `token=`/`access_token=`/`private_token=` query parameters are sanitized before logging. |
| FR-004 | Supply-Chain Slopsquat Check (`ctxguard check`) | P0 | Extracts packages from `pyproject.toml`, `requirements*.txt`, and Python AST `import` statements in target/diffed files; queries PyPI JSON API (or runs `--offline` typosquat similarity against a bundled top-PyPI list); exits `2` on unregistered or suspicious typosquat matches. |
| FR-005 | Token & Cost Estimator (`ctxguard budget`) | P1 | Counts tokens via `tiktoken` (`cl100k_base` / `o200k_base`) when installed or a deterministic 4-chars/token offline fallback, printing per-file token trees and indicative cost comparisons using an overridable local pricing JSON table. |
| FR-006 | Sandboxed Read-Only MCP Server (`ctxguard mcp`) | P1 | Serves `pack_diff`, `check_dependencies`, and `estimate_budget` over stdio MCP strictly confined to `--workspace` canonical realpath; rejects path traversal (`..`, symlinks escaping root) and refuses all filesystem writes. |
| FR-007 | Respect Ignore Files | P1 | Honors `.gitignore`, `.ctxguardignore`, binary-file detection, lockfile exclusions, and explicit `--include` / `--exclude` globs deterministically. |

## 5. Non-Functional Requirements

- **NFR-001 (Performance)**: `ctxguard pack` on a 1,000-file repository with `--max-tokens 32000` completes in under 1.5 seconds on standard developer hardware.
- **NFR-002 (Determinism)**: Identical repository state and flags produce byte-for-byte identical Markdown/XML/JSON output ordering (sorted paths within priority tiers).
- **NFR-003 (Offline Resilience)**: `pack`, `budget`, and `check --offline` operate with zero network calls; live PyPI lookups in `check` enforce explicit 5-second per-request timeouts and concurrency caps.
- **NFR-004 (Type & Quality Rigor)**: 100% strict `mypy` compliance (`py.typed` exported), zero `ruff` warnings, and at least 90% unit/integration test coverage on core packing, redaction, path-sandbox, and PyPI-check modules.
- **NFR-005 (Cross-Platform)**: Runs cleanly on Linux, macOS, and Windows (Python 3.11, 3.12, 3.13, 3.14) without requiring Node.js or Rust toolchains.

## 6. Threat Model and Security Boundaries

1. **Untrusted Repository Execution**: A cloned repository may include malicious `.git/config` directives (`diff.external`, `core.fsmonitor`, `gpg.program`). Mitigation: `ctxguard` executes Git with clean `-c` flags disabling external diff drivers, hooks, and config overrides, and validates all resolved file paths against `workspace.resolve(strict=True)`.
2. **Symlink Escape in MCP Mode**: An AI agent or repo symlink could point to `/etc/passwd` or `~/.ssh/id_rsa`. Mitigation: Every read checks `Path.resolve().is_relative_to(workspace_root)` before opening; symlinks escaping the workspace are skipped and logged as warnings.
3. **False Sense of Security from Redaction**: Regex and entropy scanners cannot catch bespoke proprietary tokens or obfuscated secrets. Mitigation: Documentation and CLI headers explicitly label redaction as a best-effort guardrail, never an access boundary, and recommend `.ctxguardignore` for sensitive directories.
4. **Network / Supply-Chain Spoofing in `check`**: Live PyPI checks must validate TLS, disable arbitrary redirects (`follow_redirects=False` or domain-pin to `pypi.org`), parse only expected JSON fields (`info.name`, `info.version`, `releases`), and never download or execute package code.

## 7. Release Milestones

- **v0.1.0 (Core MVP)**: `ctxguard pack`, `ctxguard budget`, `ctxguard check`, `ctxguard mcp` stdio server, default secret redaction, safe Git wrapper, `.ctxguardignore`, `pyproject.toml`, CI matrix, and PyPI OIDC workflow.
- **v0.2.0 (CI Ecosystem)**: Dedicated GitHub Action wrapper (`SARIF` PR annotations, automated PR comment summary) and incremental caching.
- **v0.3.0 (Multi-Ecosystem)**: Optional npm (`registry.npmjs.org`) and Cargo (`crates.io`) slopsquat checks behind extensible checker plugins.

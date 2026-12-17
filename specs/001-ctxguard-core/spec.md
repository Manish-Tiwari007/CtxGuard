# Feature Specification: CtxGuard Core CLI and Read-Only MCP Server

- Feature ID: `001-ctxguard-core`
- Status: Clarified & Ready for Planning
- Scope: Technology-agnostic functional behavior for diff context packing, redaction, token budgeting, supply-chain dependency checking, and read-only workspace tool exposure.

## 1. User Scenarios and Acceptance Criteria

### User Story 1 (US1): Diff-Prioritized, Budgeted Context Packing (P0)
As an AI-assisted developer or maintainer, I want to pack my active changes (working tree diff or branch diff) along with relevant neighboring source files inside a strict token limit so I can hand an assistant focused, complete context without overflowing context windows or leaking secrets.

**Acceptance Criteria:**
- Given a version-controlled workspace with modified files, running the pack workflow produces a structured bundle prioritizing: (Tier 1) exact changed hunks and full changed files, (Tier 2) directly imported local sibling/referenced modules, and (Tier 3) project configuration/entry files, stopping before the selected rendered serialization (including wrappers and metadata) exceeds the requested token cap.
- If a single changed file exceeds the remaining token budget, the tool includes the changed diff hunk plus a clearly marked truncation notice rather than silently dropping the file or exceeding the cap.
- Binary files, version-control internals, virtual environments, build artifacts, lockfiles, and ignored paths are excluded automatically.
- Credential-like strings detected in packed content are replaced with `[REDACTED:<RULE_ID>]` by default, with counts reported separately on standard error and never containing the original secret text.
- If strict secret failure mode is requested and any redaction occurs, the command returns exit code `2`.

### User Story 2 (US2): Token and Indicative Cost Estimation (P1)
As a cost-conscious developer, I want to inspect per-file token counts and estimated prompt cost across selectable models before sending packed context so I can stay within subscription quotas or API budgets.

**Acceptance Criteria:**
- Running budget estimation on a workspace, file list, or piped standard input outputs total source files, total tokens, top largest files, and indicative input/output USD estimates using a local, user-overridable pricing table.
- Estimation works completely offline using a deterministic character heuristic when exact tokenizer data is unavailable, and clearly labels whether exact tokenization or heuristic estimation was used.

### User Story 3 (US3): AI Pull-Request Dependency and Slopsquat Check (P0)
As a project maintainer reviewing AI-assisted PRs, I want to verify whether dependencies added in manifests or source imports actually exist in the public package registry or look suspiciously similar to popular packages so I can block hallucinated or typosquatted dependencies before merge.

**Acceptance Criteria:**
- Given a diff or directory, the checker extracts candidate package names from dependency manifests and source imports, filtering out standard-library modules and local first-party packages.
- In online mode, each external candidate package is checked read-only against the canonical registry metadata endpoint; missing packages are flagged as `NOT_FOUND` (likely hallucinated).
- Both online and offline modes evaluate candidate names against a curated popular-package list using edit-distance and separator-confusion heuristics (`-` vs `_`, single-character swaps) and flag suspicious matches as `SUSPECT_TYPOSQUAT`.
- Detection of any `NOT_FOUND` or `SUSPECT_TYPOSQUAT` dependency returns exit code `2` and supports machine-readable JSON output for CI annotation.

### User Story 4 (US4): Sandboxed Read-Only MCP Integration (P1)
As an IDE or coding-agent user, I want to connect my assistant to a local MCP server confined to my repository workspace so the assistant can pull diff-scoped context, check dependencies, and measure token budgets dynamically without shell access or filesystem escapes.

**Acceptance Criteria:**
- Starting the MCP server binds strictly to a single canonical workspace directory.
- Calling context-packing, dependency-check, or budget tools with path arguments pointing outside the workspace (including via `..` traversal or external symlinks) fails cleanly with a structured access-denied error and performs zero reads outside the root.
- The server operates read-only and never modifies files, repository state, or configuration.

## 2. Edge Cases and Resolved Clarifications

- **Q1: What happens when run inside a directory that has no Git history or uncommitted changes?**
  *Clarification*: If full-workspace packing mode is selected in a non-Git directory, `pack` scans eligible workspace files safely without invoking `git`. If diff-based packing mode is requested in a non-Git directory, it fails clearly with exit code `1` and actionable guidance.
- **Q2: How are untracked new files handled in working-tree diff mode?**
  *Clarification*: Newly created non-ignored files are treated as Tier 1 additions alongside tracked modified files so newly generated code is never accidentally omitted.
- **Q3: What happens if a target repository contains a crafted `.git/config` or embedded remote URL token?**
  *Clarification*: External Git drivers, fsmonitor, GPG hooks, and repository-local hooks must be explicitly suppressed on every Git invocation, and URL userinfo or token query parameters must be scrubbed prior to logging or error output.
- **Q4: Are standard-library modules and local subpackages excluded from `check`?**
  *Clarification*: Yes. Built-in standard library modules and packages matching local source directory/project manifest names are excluded so only third-party package references are checked.

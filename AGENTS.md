# Autonomous Agent Operational Guide (`AGENTS.md`)

This file governs autonomous coding agents (GitHub Copilot Coding Agent, Copilot CLI, VS Code Agent Mode, and Codex CLI) working inside this repository.

## 1. Environment Bootstrap and Verification Commands

Install the development environment with `uv sync --all-extras --dev`, then run the full local verification suite before reporting any task complete:

1. `uv run ruff check src tests`
2. `uv run ruff format --check src tests`
3. `uv run mypy src tests`
4. `uv run pytest --cov=ctxguard --cov-report=term-missing`

## 2. Spec-Driven Development Workflow

- Read `.specify/memory/constitution.md` before designing or editing code.
- Check `specs/001-ctxguard-core/tasks.md` and implement tasks in dependency order.
- Write unit tests for new modules or edge cases before implementing production code, verify tests fail first, then implement and verify all checks pass.
- Do not modify `specs/*/contracts/` schemas without updating corresponding unit tests and documentation.

## 3. Repository Boundaries and Security Rules

- Never store API keys, PyPI tokens, or credentials in code, tests, or fixtures. Build any synthetic secret test strings programmatically at runtime or use clearly labeled dummy placeholders (`CTXGUARD_TEST_DUMMY_KEY_0000`).
- Never invoke `git` directly via raw `subprocess.run`; always use `ctxguard.git_safe.run_git()`.
- Never loosen path-traversal or symlink checks in `ctxguard.fs_guard` or `ctxguard.mcp_server`.
- Keep pull requests and diffs tightly scoped to the requested task ID; do not perform unrequested refactors across unrelated modules.

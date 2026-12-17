---
name: "build-feature"
description: "Implement the next incomplete task batch from specs/001-ctxguard-core/tasks.md using TDD."
---

Read `.specify/memory/constitution.md`, `specs/001-ctxguard-core/plan.md`, `specs/001-ctxguard-core/contracts/cli-and-mcp-contract.md`, and `specs/001-ctxguard-core/tasks.md`.

Identify the next unchecked task(s) in `tasks.md` whose dependencies are satisfied.
1. Summarize the task scope, affected files, and contract invariants.
2. Write or expand tests under `tests/` first so all acceptance criteria and edge cases are asserted.
3. Implement the corresponding modules under `src/ctxguard/`.
4. Run `uv run ruff check src tests`, `uv run mypy src tests`, and `uv run pytest`.
5. Report exact test output and mark completed tasks `[x]` in `tasks.md`.

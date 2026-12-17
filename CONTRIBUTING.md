# Contributing to CtxGuard

1. Fork the repository and create a branch from `main`.
2. Bootstrap the environment with `uv sync --all-extras --dev`.
3. Follow `.specify/memory/constitution.md` and write `pytest` tests covering new behavior or bug fixes before opening a pull request.
4. Ensure all local checks pass before submission:
   - `uv run ruff check src tests`
   - `uv run ruff format --check src tests`
   - `uv run mypy src tests`
   - `uv run pytest`
5. Keep pull requests focused, disclose AI-assisted generation transparently if applicable, and verify any newly introduced dependency actually exists on PyPI (`uv run ctxguard check .`).

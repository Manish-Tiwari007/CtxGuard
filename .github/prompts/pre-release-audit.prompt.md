---
name: "pre-release-audit"
description: "Run a full pre-release verification across code quality, security invariants, docs, and packaging."
---

Perform a release-readiness audit for the current repository state:
1. Verify `pyproject.toml` version, dependencies, entry points (`ctxguard = "ctxguard.cli:app"`), and `py.typed` packaging config.
2. Run `uv run ruff check src tests`, `uv run ruff format --check src tests`, `uv run mypy src tests`, and `uv run pytest --cov=ctxguard`.
3. Verify `docs/PRD.md`, `README.md`, `SECURITY.md`, and `specs/001-ctxguard-core/quickstart.md` match actual CLI subcommands, flags, and exit codes.
4. Audit `.github/workflows/ci-and-release.yml` to confirm OIDC Trusted Publishing (`id-token: write`) and zero plaintext token secrets.
5. Output a Go/No-Go checklist highlighting any discrepancies.

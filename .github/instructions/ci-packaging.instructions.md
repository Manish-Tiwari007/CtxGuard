---
description: "Packaging, GitHub Actions security, and PyPI Trusted Publishing OIDC standards."
applyTo: ".github/workflows/*.yml,pyproject.toml"
---

# CI/CD and Packaging Rules

- Configure `pyproject.toml` using PEP 621 `[project]` metadata, `hatchling` build backend, `src` package discovery, and `py.typed` inclusion.
- Pin GitHub Actions (`actions/checkout`, `astral-sh/setup-uv`, `pypa/gh-action-pypi-publish`) to specific major/minor versions or commit SHAs, and set minimal `permissions` per job (`contents: read` by default).
- Publish releases to PyPI exclusively via OpenID Connect (OIDC) Trusted Publishing (`id-token: write` scoped strictly to the `publish-pypi` job on version tags `v*`). Never configure `PYPI_API_TOKEN` secrets.
- Always gate `publish-pypi` behind passing `quality` (`ruff`, `mypy`, cross-OS `pytest`) and `build-dist` jobs.

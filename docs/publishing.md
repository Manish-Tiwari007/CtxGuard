# First PyPI Release

The PyPI distribution is `ctxguard-ai`. The Python import package and CLI command remain `ctxguard`.

## Configure PyPI Trusted Publishing

Before creating a release tag, sign in to PyPI and add a trusted publisher for the new project:

- Owner: `Manish-Tiwari007`
- Repository: `CtxGuard`
- Workflow filename: `ci-and-release.yml`
- GitHub environment: `pypi`

Do not create or store a PyPI API token. The workflow requests `id-token: write` only in its `publish-pypi` job. That job runs for `v*` tags and depends on the quality and distribution-build jobs.

## Publish

1. Confirm the PyPI name `ctxguard-ai` is available. PyPI names can be claimed by others before the first upload.
2. Confirm the `main` branch's GitHub Actions quality matrix and package build are green.
3. Ensure `[project].version` in `pyproject.toml` matches the release tag.
4. Create and push the matching version tag, for example `v0.1.0`.
5. Confirm the `CI and PyPI Release` workflow completes successfully and the distribution appears on PyPI.

Do not tag a release until the trusted publisher is configured. A failed first publishing attempt may require troubleshooting the repository, workflow filename, environment, or pending-publisher configuration in PyPI.

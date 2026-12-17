## Summary

<!-- Describe what changed and reference the task ID (e.g., T005) or issue number. -->

## Verification Checklist

- [ ] Added or updated `pytest` unit/integration tests
- [ ] `uv run ruff check src tests` and `uv run ruff format --check src tests` pass
- [ ] `uv run mypy src tests` passes with zero errors
- [ ] Security invariants checked (Git `-c` isolation, path containment, no unmasked secrets)
- [ ] Verified any new dependency (`uv run ctxguard check .`)

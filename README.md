# CtxGuard

Diff-first context packing, best-effort secret redaction, token/cost budgeting, and AI supply-chain checks for Python repositories and coding agents.

## Why CtxGuard?

- **Diff-First Token Budgeting (`pack`)**: Prioritizes changed files and local AST imports inside a `--max-tokens` cap that includes the selected serialized output format, wrappers, and metadata.
- **Hardened Git Execution**: Runs `git` with config hooks and external diff drivers disabled and strips credentials from remote URLs before logging.
- **Secret Redaction Guardrail**: Masks common credential formats (`[REDACTED:<RULE_ID>]`) by default. *(Note: pattern/entropy redaction is a best-effort content guardrail, not an access boundary.)*
- **Slopsquatting & Hallucinated Dependency Gate (`check`)**: Checks new imports and manifest entries against PyPI and typosquat heuristics to catch hallucinated packages in AI-assisted pull requests.
- **Read-Only Sandboxed MCP (`mcp`)**: Exposes local `pack_diff`, `check_dependencies`, and `estimate_budget` tools strictly within a single workspace directory.

## Installation

After the first PyPI release:

```bash
pip install ctxguard-ai
# Optional exact BPE tokenization and MCP server support:
pip install "ctxguard-ai[all]"
```

The distribution is named `ctxguard-ai` on PyPI; its Python import package and command remain `ctxguard`. It requires Python 3.11 or newer. The CI workflow is configured to test Python 3.11–3.14 on Linux, macOS, and Windows.

For development from a checkout, see [CONTRIBUTING.md](./CONTRIBUTING.md).

## Publishing

The first release requires a PyPI Trusted Publisher configured for this repository. See the [publishing guide](./docs/publishing.md); no PyPI API token is used.

## Quick Usage

```bash
# Pack your current Git diff under a 16k token cap
ctxguard pack . --max-tokens 16000 --format markdown

# Estimate token counts and model cost across the full repository
ctxguard pack . --mode full | ctxguard budget --stdin

# Check changed dependencies for missing or typosquatted PyPI packages
ctxguard check . --base origin/main

# Run offline heuristic dependency checks in CI
ctxguard check . --offline --json

# Start read-only workspace-confined MCP server
ctxguard mcp --workspace .
```

`pack` counts the complete rendered bundle against `--max-tokens`; the per-file token counts describe source content only. If the bundle structure leaves too little room for content, files may be skipped. `--tokenizer auto` uses `tiktoken` when available and otherwise uses a deterministic heuristic, so use `--tokenizer tiktoken` when an exact tokenizer is required.

## Exit Codes

- `0`: Success with no policy violations.
- `1`: Invalid flags, Git state error, or workspace boundary violation.
- `2`: Policy gate triggered (`--fail-on-secret` matched candidate secrets, or `check` flagged unregistered/suspect packages).

## License

MIT — see `LICENSE`. For security reporting and redaction limitations, see `SECURITY.md`.

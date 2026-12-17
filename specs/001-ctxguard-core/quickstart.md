# Quickstart and Local Verification Guide

## 1. Prerequisites
- Python 3.11 or newer (CI currently tests 3.11–3.14 on Linux, macOS, and Windows)
- `uv` (`https://docs.astral.sh/uv/`)
- `git` installed on `PATH`

## 2. Setup and Test Run
```bash
uv sync --all-extras --dev
uv run ruff check src tests
uv run ruff format --check src tests
uv run mypy src tests
uv run pytest --cov=ctxguard --cov-report=term-missing
```

## 3. CLI Smoke Checks
```bash
# Pack current Git diff within a 16k token cap
uv run ctxguard pack . --max-tokens 16000 --format markdown

# Estimate prompt cost from piped diff
git diff | uv run ctxguard budget --stdin

# Run offline slopsquatting / typosquat check
uv run ctxguard check . --offline --json

# Launch workspace-confined stdio MCP server
uv run ctxguard mcp --workspace .
```

`pack --max-tokens` limits the complete selected serialization, including wrappers and metadata. `PackResult.total_tokens` reports that rendered-output count, while each included slice's token count covers its source content. With `--tokenizer auto`, the count uses `tiktoken` when installed and otherwise uses a labeled heuristic.

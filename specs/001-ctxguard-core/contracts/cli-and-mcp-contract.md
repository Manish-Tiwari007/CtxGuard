# CLI and MCP Interface Contract

## 1. Exit Codes (Normative Across All CLI Subcommands)

- `0`: Completed cleanly with zero policy failures.
- `1`: Operational, invalid argument, invalid Git state, or boundary violation error.
- `2`: Policy gate triggered (`--fail-on-secret` matched candidate secrets in `pack`, or `check` detected `not_found` / `suspect_typosquat` packages).

## 2. Subcommands

### `ctxguard pack [PATH]`
- `--mode [diff|full]` (default: `diff`)
- `--base TEXT` (optional Git ref, e.g., `origin/main`)
- `--max-tokens INT` (default: `32000`, must be `>= 100`)
- `--format [markdown|xml|json]` (default: `markdown`)
- `--out PATH` (optional output file; defaults to stdout)
- `--include TEXT` (repeatable glob)
- `--exclude TEXT` (repeatable glob)
- `--redact / --no-redact` (default: `--redact`)
- `--fail-on-secret` (flag, default: `False`)
- `--tokenizer [auto|heuristic|tiktoken]` (default: `auto`)
- **Token cap**: `--max-tokens` applies to the complete selected serialization, including wrappers and metadata. `PackResult.total_tokens` reports that rendered-output count; each `ContextSlice.tokens` counts the slice's source content. If no content fits, it is listed as skipped; if required metadata alone exceeds the cap, packing fails rather than emitting an oversized bundle.
- **Diagnostics**: Token budget summary, skipped files, and redaction counts go exclusively to `stderr` when writing bundle to `stdout`.

### `ctxguard budget [PATH...]`
- `--stdin` (read text from stdin)
- `--output-tokens INT` (default: `1000`)
- `--tokenizer [auto|heuristic|tiktoken]` (default: `auto`)
- `--pricing PATH` (optional custom JSON pricing override)
- `--json` (emit structured `BudgetReport` JSON)

### `ctxguard check [PATH]`
- `--base TEXT` (scan changed files/manifests relative to Git ref)
- `--offline` (disable live PyPI HTTP queries; run top-PyPI typosquat heuristics only)
- `--json` (emit JSON array of `DependencyFinding` records)
- `--strict-errors` (treat `lookup_error` on network failure as exit code `2` rather than warning)

### `ctxguard mcp`
- `--workspace PATH` (default: `.`, resolved canonical root; mandatory containment boundary)
- Transport: `stdio` MCP only (no unauthenticated network listener).

## 3. MCP Tool Signatures (Read-Only)

1. **`pack_diff`**
   - Inputs: `base: str | None = None`, `max_tokens: int = 16000`, `mode: Literal["diff", "full"] = "diff"`, `include: list[str] = []`
   - Output: JSON string matching `PackResult` schema.
   - Boundary rule: Rejects any `include` pattern or internal path resolving outside `--workspace`.
2. **`check_dependencies`**
   - Inputs: `rel_paths: list[str] = []`, `offline: bool = False`
   - Output: JSON list of `DependencyFinding` objects.
3. **`estimate_budget`**
   - Inputs: `rel_paths: list[str] = []`, `assumed_output_tokens: int = 1000`
   - Output: JSON string matching `BudgetReport` schema.

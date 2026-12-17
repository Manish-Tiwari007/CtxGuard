# Domain Data Model (`src/ctxguard/models.py`)

## Core Enumerations

- `OutputFormat(StrEnum)`: `"markdown"`, `"xml"`, `"json"`
- `PackMode(StrEnum)`: `"diff"`, `"full"`
- `DependencyStatus(StrEnum)`: `"ok"`, `"not_found"`, `"suspect_typosquat"`, `"lookup_error"`, `"skipped_local_or_stdlib"`
- `RiskSeverity(StrEnum)`: `"info"`, `"medium"`, `"high"`

## Core Entities

1. **`SourceCandidate`**
   - `rel_path: str` (POSIX relative path from workspace root)
   - `tier: int` (`1` = changed/untracked, `2` = local AST import neighbor, `3` = manifest/docs)
   - `size_bytes: int`
   - `is_diff_target: bool`

2. **`RedactionFinding`**
   - `rel_path: str`
   - `rule_id: str` (e.g., `"OPENAI_KEY"`, `"GITHUB_PAT"`, `"AWS_ACCESS_KEY"`, `"PRIVATE_KEY_HEADER"`, `"HIGH_ENTROPY_ASSIGNMENT"`)
   - `line_number: int`
   - `match_count: int`
   *(Invariant: Never stores the matched secret substring.)*

3. **`ContextSlice`**
   - `rel_path: str`
   - `tier: int`
   - `tokens: int`
   - `truncated: bool`
   - `content: str` (redacted if redaction enabled)
   - `redactions: tuple[RedactionFinding, ...]`

4. **`PackResult`**
   - `workspace: str` (workspace directory name only, never leaking host absolute home/user path segments)
   - `mode: PackMode`
   - `tokenizer_id: str`
   - `max_tokens: int`
   - `total_tokens: int` (token count of the complete selected rendered pack output, including wrappers and metadata)
   - `included_slices: tuple[ContextSlice, ...]`
   - `skipped_paths: tuple[str, ...]`
   - `redaction_count: int`

5. **`ModelCostEstimate`**
   - `model_id: str`
   - `input_cost_usd: float`
   - `assumed_output_tokens: int`
   - `output_cost_usd: float`
   - `total_cost_usd: float`

6. **`BudgetReport`**
   - `tokenizer_id: str`
   - `total_files: int`
   - `total_tokens: int`
   - `top_files: tuple[tuple[str, int], ...]`
   - `estimates: tuple[ModelCostEstimate, ...]`

7. **`DependencyFinding`**
   - `package_name: str` (original)
   - `normalized_name: str` (PEP 503 normalized)
   - `source_file: str`
   - `status: DependencyStatus`
   - `similar_to: str | None`
   - `edit_distance: int | None`
   - `detail: str`

# Architectural Research and Design Trade-Offs

## 1. Diff-First Packing vs. Whole-Repository Serialization
- **Context**: Existing packers (`Repomix`, `Gitingest`, `code2prompt`) serialize entire matched file trees by default. While effective for architectural overviews, whole-repo serialization quickly saturates LLM context windows during targeted PR reviews and bug fixes.
- **Decision**: Default `ctxguard pack` to `--mode diff` (Tier 1: changed/untracked files; Tier 2: direct local imports; Tier 3: project manifests) while still supporting `--mode full` when explicit whole-repo context is desired.

## 2. Tokenizer Strategy (`tiktoken` Optional vs. Mandatory)
- **Context**: `tiktoken` provides exact `cl100k_base` / `o200k_base` BPE counts, but requires a compiled Rust wheel or downloaded BPE rank file on first execution—violating strict zero-network offline constraints in air-gapped CI environments.
- **Decision**: Make `tiktoken` an optional extra (`ctxguard[tokens]`) and bundle a zero-dependency heuristic counter (`max(1, (len(text) + 3) // 4)`), recording `"tokenizer": "tiktoken:<encoding>" | "heuristic:chars_div_4"` in every `BudgetReport`.

## 3. Git Subprocess Safety
- **Context**: Invoking `git` inside an untrusted directory inherits repository `.git/config` directives unless explicitly overridden.
- **Decision**: Prepend `-c` overrides on every `git` command and parse path lists exclusively via `-z` (`\x00` delimited) so newlines or special characters in filenames cannot break path parsing or inject arguments.

## 4. Bundled Top-PyPI Snapshot for Offline Typosquat Heuristics
- **Context**: Maintainers need fast CI feedback even without PyPI network calls (`--offline`).
- **Decision**: Ship a compact, deterministic JSON snapshot (`src/ctxguard/data/top_pypi.json`) containing top canonical PyPI package names (normalized via PEP 503 `re.sub(r"[-_.]+", "-", name).lower()`) and compute edit distance `<= 2` (and separator-confusion matches) cleanly in pure Python.

from dataclasses import dataclass
from enum import StrEnum


class OutputFormat(StrEnum):
    MARKDOWN = "markdown"
    XML = "xml"
    JSON = "json"


class PackMode(StrEnum):
    DIFF = "diff"
    FULL = "full"


class DependencyStatus(StrEnum):
    OK = "ok"
    NOT_FOUND = "not_found"
    SUSPECT_TYPOSQUAT = "suspect_typosquat"
    LOOKUP_ERROR = "lookup_error"
    SKIPPED_LOCAL_OR_STDLIB = "skipped_local_or_stdlib"


class RiskSeverity(StrEnum):
    INFO = "info"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True, slots=True)
class SourceCandidate:
    rel_path: str
    tier: int
    size_bytes: int
    is_diff_target: bool


@dataclass(frozen=True, slots=True)
class RedactionFinding:
    rel_path: str
    rule_id: str
    line_number: int
    match_count: int


@dataclass(frozen=True, slots=True)
class ContextSlice:
    rel_path: str
    tier: int
    tokens: int
    truncated: bool
    content: str
    redactions: tuple[RedactionFinding, ...]


@dataclass(frozen=True, slots=True)
class PackResult:
    workspace: str
    mode: PackMode
    tokenizer_id: str
    max_tokens: int
    total_tokens: int
    included_slices: tuple[ContextSlice, ...]
    skipped_paths: tuple[str, ...]
    redaction_count: int


@dataclass(frozen=True, slots=True)
class ModelCostEstimate:
    model_id: str
    input_cost_usd: float
    assumed_output_tokens: int
    output_cost_usd: float
    total_cost_usd: float


@dataclass(frozen=True, slots=True)
class BudgetReport:
    tokenizer_id: str
    total_files: int
    total_tokens: int
    top_files: tuple[tuple[str, int], ...]
    estimates: tuple[ModelCostEstimate, ...]


@dataclass(frozen=True, slots=True)
class DependencyFinding:
    package_name: str
    normalized_name: str
    source_file: str
    status: DependencyStatus
    similar_to: str | None
    edit_distance: int | None
    detail: str

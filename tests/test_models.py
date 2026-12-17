import pytest

from ctxguard.models import (
    ContextSlice,
    DependencyStatus,
    OutputFormat,
    PackMode,
    PackResult,
)


def test_models_are_immutable_and_use_string_enums() -> None:
    assert OutputFormat.JSON.value == "json"
    assert PackMode.DIFF.value == "diff"
    assert DependencyStatus.OK.value == "ok"

    result = PackResult(
        workspace="project",
        mode=PackMode.DIFF,
        tokenizer_id="heuristic:chars_div_4",
        max_tokens=100,
        total_tokens=1,
        included_slices=(
            ContextSlice(
                rel_path="README.md",
                tier=3,
                tokens=1,
                truncated=False,
                content="x",
                redactions=(),
            ),
        ),
        skipped_paths=(),
        redaction_count=0,
    )
    with pytest.raises(AttributeError):
        result.__setattr__("total_tokens", 2)

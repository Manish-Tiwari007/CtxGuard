import json
from pathlib import Path

import pytest

from ctxguard.models import PackMode
from ctxguard.packer import pack_workspace, render_pack
from ctxguard.tokenizer import HeuristicCounter


def test_full_pack_respects_budget_and_has_stable_path_order(tmp_path: Path) -> None:
    (tmp_path / "z.py").write_text("print('z')\n", encoding="utf-8")
    (tmp_path / "a.py").write_text("if x < y:\n    pass\n", encoding="utf-8")
    (tmp_path / "large.py").write_text("value = '" + ("x" * 1000) + "'\n", encoding="utf-8")

    result = pack_workspace(
        tmp_path,
        mode=PackMode.FULL,
        max_tokens=100,
        tokenizer="heuristic",
    )

    assert result.total_tokens <= result.max_tokens
    assert [item.rel_path for item in result.included_slices] == sorted(
        item.rel_path for item in result.included_slices
    )
    assert any(item.truncated for item in result.included_slices)
    assert json.loads(render_pack(result, "json"))["total_tokens"] <= 100
    assert "x &lt; y" in render_pack(result, "xml")


def test_diff_pack_prioritizes_modified_files(tmp_path: Path) -> None:
    import subprocess

    def git(*args: str) -> None:
        subprocess.run(
            ["git", "-C", str(tmp_path), *args],
            check=True,
            capture_output=True,
            text=True,
        )

    git("init", "-q")
    (tmp_path / "changed.py").write_text("value = 1\n", encoding="utf-8")
    git("add", "changed.py")
    git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "base")
    (tmp_path / "changed.py").write_text("value = 2\n", encoding="utf-8")
    (tmp_path / "new.py").write_text("value = 3\n", encoding="utf-8")

    result = pack_workspace(tmp_path, max_tokens=300, tokenizer="heuristic")

    assert result.mode is PackMode.DIFF
    assert {item.rel_path for item in result.included_slices} >= {"changed.py", "new.py"}
    assert all(item.tier == 1 for item in result.included_slices)


def test_oversized_untracked_file_is_truncated_not_dropped(tmp_path: Path) -> None:
    import subprocess

    subprocess.run(
        ["git", "-C", str(tmp_path), "init", "-q"],
        check=True,
        capture_output=True,
        text=True,
    )
    (tmp_path / "new.py").write_text("value = '" + ("x" * 5000) + "'\n", encoding="utf-8")

    result = pack_workspace(tmp_path, max_tokens=100, tokenizer="heuristic")

    assert len(result.included_slices) == 1
    assert result.included_slices[0].truncated
    assert result.total_tokens <= 100


@pytest.mark.parametrize("output_format", ["markdown", "xml", "json"])
def test_pack_respects_rendered_output_budget(
    tmp_path: Path,
    output_format: str,
) -> None:
    (tmp_path / "source.py").write_text(
        'value = "' + ("x" * 1000) + '"\n',
        encoding="utf-8",
    )

    result = pack_workspace(
        tmp_path,
        mode=PackMode.FULL,
        max_tokens=200,
        tokenizer="heuristic",
        output_format=output_format,
    )
    rendered = render_pack(result, output_format)

    assert HeuristicCounter().count(rendered) == result.total_tokens
    assert result.total_tokens <= result.max_tokens
    assert result.included_slices[0].truncated


def test_pack_skips_content_when_json_overhead_consumes_minimum_budget(
    tmp_path: Path,
) -> None:
    (tmp_path / "source.py").write_text(
        'value = "' + ("x" * 1000) + '"\n',
        encoding="utf-8",
    )

    result = pack_workspace(
        tmp_path,
        mode=PackMode.FULL,
        max_tokens=100,
        tokenizer="heuristic",
        output_format="json",
    )
    rendered = render_pack(result, "json")

    assert result.included_slices == ()
    assert result.skipped_paths == ("source.py",)
    assert HeuristicCounter().count(rendered) == result.total_tokens
    assert result.total_tokens <= result.max_tokens

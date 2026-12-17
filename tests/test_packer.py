import json
from pathlib import Path

import pytest

from ctxguard.errors import GitExecutionError
from ctxguard.git_safe import run_git
from ctxguard.models import PackMode
from ctxguard.packer import pack_workspace, render_pack
from ctxguard.tokenizer import HeuristicCounter


def _init_git(root: Path) -> None:
    run_git(root, ["init", "-q"])
    run_git(root, ["config", "user.name", "CtxGuard Tests"])
    run_git(root, ["config", "user.email", "ctxguard-tests@example.invalid"])


def _commit_all(root: Path, message: str) -> None:
    run_git(root, ["add", "-A", "--"])
    run_git(root, ["commit", "-qm", message])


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
    _init_git(tmp_path)
    (tmp_path / "changed.py").write_text("value = 1\n", encoding="utf-8")
    _commit_all(tmp_path, "base")
    (tmp_path / "changed.py").write_text("value = 2\n", encoding="utf-8")
    (tmp_path / "new.py").write_text("value = 3\n", encoding="utf-8")

    result = pack_workspace(tmp_path, max_tokens=300, tokenizer="heuristic")

    assert result.mode is PackMode.DIFF
    assert {item.rel_path for item in result.included_slices} >= {"changed.py", "new.py"}
    assert all(item.tier == 1 for item in result.included_slices)


def test_oversized_untracked_file_is_truncated_not_dropped(tmp_path: Path) -> None:
    _init_git(tmp_path)
    (tmp_path / "new.py").write_text("value = '" + ("x" * 5000) + "'\n", encoding="utf-8")

    result = pack_workspace(tmp_path, max_tokens=100, tokenizer="heuristic")

    assert len(result.included_slices) == 1
    assert result.included_slices[0].truncated
    assert result.total_tokens <= 100


def test_diff_pack_includes_local_imports_and_project_context_by_tier(
    tmp_path: Path,
) -> None:
    _init_git(tmp_path)
    package = tmp_path / "src" / "pkg"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    changed = package / "changed.py"
    changed.write_text("import pkg.helper\nvalue = 0\n", encoding="utf-8")
    (package / "helper.py").write_text("value = 1\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Sample\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text("[project]\nname='sample'\n", encoding="utf-8")
    _commit_all(tmp_path, "base")
    changed.write_text("import pkg.helper\nvalue = 2\n", encoding="utf-8")

    result = pack_workspace(tmp_path, max_tokens=2000, tokenizer="heuristic")
    slices = {item.rel_path: item.tier for item in result.included_slices}

    assert slices == {
        "README.md": 3,
        "pyproject.toml": 3,
        "src/pkg/changed.py": 1,
        "src/pkg/helper.py": 2,
    }


def test_full_pack_applies_include_exclude_and_skips_binary_and_lockfiles(
    tmp_path: Path,
) -> None:
    (tmp_path / "include.py").write_text("value = 1\n", encoding="utf-8")
    (tmp_path / "exclude.py").write_text("value = 2\n", encoding="utf-8")
    (tmp_path / "binary.dat").write_bytes(b"text\x00binary")
    (tmp_path / "requirements.lock").write_text("ignored\n", encoding="utf-8")

    result = pack_workspace(
        tmp_path,
        mode=PackMode.FULL,
        tokenizer="heuristic",
        include=("*",),
        exclude=("exclude.py",),
    )

    assert [item.rel_path for item in result.included_slices] == ["include.py"]
    assert result.skipped_paths == ("binary.dat",)


def test_diff_pack_rejects_flag_like_base(tmp_path: Path) -> None:
    _init_git(tmp_path)

    with pytest.raises(GitExecutionError, match="base revision"):
        pack_workspace(tmp_path, base="-invalid", tokenizer="heuristic")


def test_base_diff_content_is_truncated_to_rendered_budget(tmp_path: Path) -> None:
    _init_git(tmp_path)
    source = tmp_path / "source.py"
    source.write_text("value = 1\n", encoding="utf-8")
    _commit_all(tmp_path, "base")
    source.write_text("value = 2\n" + ("extra = 'x'\n" * 100), encoding="utf-8")

    result = pack_workspace(
        tmp_path,
        base="HEAD",
        max_tokens=150,
        tokenizer="heuristic",
    )
    rendered = render_pack(result)

    assert result.included_slices
    assert result.included_slices[0].truncated
    assert "diff --git" in result.included_slices[0].content
    assert HeuristicCounter().count(rendered) == result.total_tokens
    assert result.total_tokens <= result.max_tokens


def test_pack_rejects_unknown_render_format(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unknown output format"):
        pack_workspace(
            tmp_path,
            mode=PackMode.FULL,
            tokenizer="heuristic",
            output_format="yaml",
        )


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

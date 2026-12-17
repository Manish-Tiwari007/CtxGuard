from pathlib import Path

import pytest

from ctxguard.errors import WorkspaceBoundaryError
from ctxguard.fs_guard import is_binary, resolve_safe_path, should_exclude


def test_resolve_safe_path_rejects_traversal(tmp_path: Path) -> None:
    with pytest.raises(WorkspaceBoundaryError):
        resolve_safe_path(tmp_path, "../outside.txt")


def test_resolve_safe_path_rejects_symlink_escape(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    link = workspace / "escape.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlink creation is not permitted")

    with pytest.raises(WorkspaceBoundaryError):
        resolve_safe_path(workspace, "escape.txt")


def test_binary_and_ignore_detection(tmp_path: Path) -> None:
    binary = tmp_path / "binary.dat"
    binary.write_bytes(b"text\x00binary")
    assert is_binary(binary)

    (tmp_path / ".gitignore").write_text("*.log\n", encoding="utf-8")
    (tmp_path / ".ctxguardignore").write_text("private/\n", encoding="utf-8")
    assert should_exclude(tmp_path, "trace.log")
    assert should_exclude(tmp_path, "private/key.txt")
    assert not should_exclude(tmp_path, "src/main.py")

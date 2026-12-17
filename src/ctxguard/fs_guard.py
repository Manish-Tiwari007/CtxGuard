from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath

from ctxguard.errors import WorkspaceBoundaryError

_EXCLUDED_COMPONENTS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules",
        "build",
        "dist",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
    }
)
_EXCLUDED_SUFFIXES: tuple[str, ...] = (".lock",)


def resolve_safe_path(workspace_root: Path, rel_path: str | Path) -> Path:
    root = workspace_root.resolve(strict=True)
    candidate = (root / rel_path).resolve(strict=False)
    if not candidate.is_relative_to(root):
        raise WorkspaceBoundaryError(f"Path is outside the workspace: {rel_path}")
    return candidate


def is_binary(path: Path) -> bool:
    with path.open("rb") as stream:
        return b"\x00" in stream.read(8192)


def _ignored_by_file(root: Path, rel_path: str, file_name: str) -> bool:
    safe_ignore_file = resolve_safe_path(root, file_name)
    if not safe_ignore_file.is_file():
        return False
    ignored = False
    path = PurePosixPath(rel_path)
    for raw_line in safe_ignore_file.read_text(encoding="utf-8", errors="replace").splitlines():
        pattern = raw_line.strip()
        if not pattern or pattern.startswith("#"):
            continue
        negated = pattern.startswith("!")
        if negated:
            pattern = pattern[1:]
        directory_only = pattern.endswith("/")
        pattern = pattern.strip("/")
        if not pattern:
            continue
        has_slash = "/" in pattern
        candidates = [path.as_posix()]
        candidates.extend(parent.as_posix() for parent in path.parents if parent.as_posix() != ".")
        matched = any(
            fnmatchcase(candidate, pattern)
            if has_slash
            else any(fnmatchcase(part, pattern) for part in PurePosixPath(candidate).parts)
            for candidate in candidates
        )
        if directory_only:
            matched = matched and any(
                fnmatchcase(candidate, pattern) for candidate in candidates[1:]
            )
        if matched:
            ignored = not negated
    return ignored


def should_exclude(workspace_root: Path, rel_path: str) -> bool:
    normalized = PurePosixPath(rel_path).as_posix()
    components = PurePosixPath(normalized).parts
    if any(component in _EXCLUDED_COMPONENTS for component in components):
        return True
    name = components[-1] if components else ""
    if name.endswith(_EXCLUDED_SUFFIXES):
        return True
    root = workspace_root.resolve(strict=True)
    if _ignored_by_file(root, normalized, ".gitignore"):
        return True
    return _ignored_by_file(root, normalized, ".ctxguardignore")

import ast
import json
import os
import re
import sys
import tomllib
from importlib import resources
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote

import httpx

from ctxguard.errors import ConfigurationError
from ctxguard.fs_guard import is_binary, resolve_safe_path, should_exclude
from ctxguard.git_safe import run_git
from ctxguard.models import DependencyFinding, DependencyStatus

_DEPENDENCY_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_IMPORT_TO_DISTRIBUTION = {
    "PIL": "pillow",
    "cv2": "opencv-python",
    "yaml": "pyyaml",
    "sklearn": "scikit-learn",
    "bs4": "beautifulsoup4",
}
_STD_LIB = frozenset(normalize.lower() for normalize in sys.stdlib_module_names)
_TIMEOUT = httpx.Timeout(5.0)


def normalize_package_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _edit_distance(left: str, right: str) -> int:
    rows = len(left) + 1
    columns = len(right) + 1
    distance = [[0] * columns for _ in range(rows)]
    for row in range(rows):
        distance[row][0] = row
    for column in range(columns):
        distance[0][column] = column
    for row in range(1, rows):
        for column in range(1, columns):
            cost = 0 if left[row - 1] == right[column - 1] else 1
            distance[row][column] = min(
                distance[row - 1][column] + 1,
                distance[row][column - 1] + 1,
                distance[row - 1][column - 1] + cost,
            )
            if (
                row > 1
                and column > 1
                and left[row - 1] == right[column - 2]
                and left[row - 2] == right[column - 1]
            ):
                distance[row][column] = min(
                    distance[row][column],
                    distance[row - 2][column - 2] + 1,
                )
    return distance[-1][-1]


def _top_packages() -> tuple[str, ...]:
    try:
        resource = resources.files("ctxguard").joinpath("data/top_pypi.json")
        packages = json.loads(resource.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigurationError(f"Unable to load bundled PyPI list: {exc}") from exc
    if not isinstance(packages, list) or not all(isinstance(item, str) for item in packages):
        raise ConfigurationError("Bundled PyPI list must be an array of package names")
    return tuple(sorted({normalize_package_name(item) for item in packages}))


def _suspected_match(name: str, popular: tuple[str, ...]) -> tuple[str, int] | None:
    normalized = normalize_package_name(name)
    if normalized in popular or len(normalized) < 4:
        return None
    matches = [
        (candidate, _edit_distance(normalized, candidate))
        for candidate in popular
        if abs(len(normalized) - len(candidate)) <= 2
    ]
    close = [(candidate, distance) for candidate, distance in matches if distance <= 2]
    return min(close, key=lambda match: (match[1], match[0])) if close else None


def _parse_name(value: str) -> str | None:
    match = _DEPENDENCY_NAME.match(value)
    if match is None:
        return None
    return match.group(1)


def _project_info(root: Path) -> tuple[set[str], set[str]]:
    manifest = resolve_safe_path(root, "pyproject.toml")
    if not manifest.is_file():
        return set(), set()
    try:
        data: dict[str, Any] = tomllib.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigurationError(f"Invalid pyproject.toml: {exc}") from exc
    project = data.get("project", {})
    if not isinstance(project, dict):
        return set(), set()
    own_names: set[str] = set()
    if isinstance(project.get("name"), str):
        own_names.add(normalize_package_name(project["name"]))
    candidates: set[str] = set()
    dependencies: list[object] = []
    dependencies.extend(project.get("dependencies", []))
    optional = project.get("optional-dependencies", {})
    if isinstance(optional, dict):
        for group in optional.values():
            if isinstance(group, list):
                dependencies.extend(group)
    groups = data.get("dependency-groups", {})
    if isinstance(groups, dict):
        for group in groups.values():
            if isinstance(group, list):
                dependencies.extend(group)
    for raw_dependency in dependencies:
        if isinstance(raw_dependency, str):
            package = _parse_name(raw_dependency)
            if package:
                candidates.add(package)
    return candidates, own_names


def _requirements(root: Path, available_paths: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    for rel_path in available_paths:
        if not (
            PurePosixPath(rel_path).name.startswith("requirements")
            and PurePosixPath(rel_path).suffix == ".txt"
        ):
            continue
        text = resolve_safe_path(root, rel_path).read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            raw = line.split("#", 1)[0].strip()
            if (
                not raw
                or raw.startswith(("-", "http:", "https:", "git+"))
                or "://" in raw
                or raw.startswith((".", "/"))
            ):
                continue
            package = _parse_name(raw)
            if package:
                found.setdefault(normalize_package_name(package), rel_path)
    return found


def _python_sources(root: Path, available_paths: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    for rel_path in available_paths:
        if not rel_path.endswith(".py"):
            continue
        safe_path = resolve_safe_path(root, rel_path)
        try:
            tree = ast.parse(safe_path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names.extend(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names.append(node.module.split(".", 1)[0])
            for name in names:
                if name in _STD_LIB:
                    continue
                distribution = _IMPORT_TO_DISTRIBUTION.get(name, name)
                found.setdefault(normalize_package_name(distribution), rel_path)
    return found


def _all_paths(root: Path) -> list[str]:
    paths: list[str] = []
    for current, dirs, names in os.walk(root, followlinks=False):
        current_path = Path(current)
        dirs[:] = sorted(
            name
            for name in dirs
            if not (current_path / name).is_symlink()
            and not should_exclude(
                root,
                (current_path / name).relative_to(root).as_posix(),
            )
        )
        for name in sorted(names):
            path = current_path / name
            rel_path = path.relative_to(root).as_posix()
            if path.is_symlink() or should_exclude(root, rel_path):
                continue
            safe_path = resolve_safe_path(root, rel_path)
            if safe_path.is_file() and not is_binary(safe_path):
                paths.append(rel_path)
    return paths


def _selected_paths(root: Path, paths: list[str], base: str | None) -> list[str]:
    if base is None:
        return paths
    if not base or base.startswith("-"):
        raise ConfigurationError("The base revision must be a non-empty Git revision")
    output = run_git(
        root,
        ["diff", "--name-only", "-z", "--relative", base, "--"],
    )
    changed = {
        PurePosixPath(path.replace("\\", "/")).as_posix() for path in output.split("\x00") if path
    }
    return [path for path in paths if path in changed]


def _lookup_package(
    client: httpx.Client,
    package: str,
) -> tuple[DependencyStatus, str]:
    normalized = normalize_package_name(package)
    url = f"https://pypi.org/pypi/{quote(normalized, safe='')}/json"
    try:
        response = client.get(url)
    except httpx.TimeoutException:
        return DependencyStatus.LOOKUP_ERROR, "PyPI lookup timed out"
    except httpx.HTTPError:
        return DependencyStatus.LOOKUP_ERROR, "PyPI lookup failed"
    if response.status_code == 404:
        return DependencyStatus.NOT_FOUND, "Package is not registered on PyPI"
    if response.status_code != 200:
        return DependencyStatus.LOOKUP_ERROR, f"PyPI returned HTTP {response.status_code}"
    try:
        payload = response.json()
    except ValueError:
        return DependencyStatus.LOOKUP_ERROR, "PyPI returned invalid JSON"
    info = payload.get("info") if isinstance(payload, dict) else None
    registered_name = info.get("name") if isinstance(info, dict) else None
    if (
        not isinstance(registered_name, str)
        or normalize_package_name(registered_name) != normalized
    ):
        return DependencyStatus.LOOKUP_ERROR, "PyPI metadata did not match the requested package"
    return DependencyStatus.OK, "Package is registered on PyPI"


def check_dependencies(
    workspace: Path,
    rel_paths: tuple[str, ...] | None = None,
    offline: bool = False,
    base: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> tuple[DependencyFinding, ...]:
    root = workspace.resolve(strict=True)
    all_paths = _all_paths(root)
    paths = all_paths if rel_paths is None else list(rel_paths)
    safe_paths: list[str] = []
    for rel_path in paths:
        safe_path = resolve_safe_path(root, rel_path)
        if safe_path.is_file() and not should_exclude(root, rel_path) and not is_binary(safe_path):
            safe_paths.append(PurePosixPath(rel_path).as_posix())
    safe_paths = _selected_paths(root, sorted(set(safe_paths)), base)
    manifest_packages, own_names = (
        _project_info(root) if base is None or "pyproject.toml" in safe_paths else (set(), set())
    )
    requirement_sources = _requirements(root, safe_paths)
    source_packages = _python_sources(root, safe_paths)
    local_modules: set[str] = set()
    for path in all_paths:
        pure_path = PurePosixPath(path)
        if pure_path.suffix != ".py":
            continue
        parts = list(pure_path.with_suffix("").parts)
        if parts and parts[0] == "src":
            parts = parts[1:]
        if parts:
            local_modules.add(normalize_package_name(parts[0]))
    own_names.update(local_modules)
    popular = _top_packages()

    candidates: dict[str, tuple[str, str]] = {}
    for package in sorted(manifest_packages):
        candidates.setdefault(normalize_package_name(package), (package, "pyproject.toml"))
    for normalized, source_file in sorted(requirement_sources.items()):
        candidates.setdefault(normalized, (normalized, source_file))
    for normalized, source_file in sorted(source_packages.items()):
        candidates.setdefault(normalized, (normalized, source_file))

    findings: list[DependencyFinding] = []
    client: httpx.Client | None = None
    if not offline:
        client = httpx.Client(
            timeout=_TIMEOUT,
            follow_redirects=False,
            transport=transport,
        )
    try:
        for normalized, (package, source_file) in sorted(candidates.items()):
            if normalized in own_names or normalized in _STD_LIB:
                continue
            suspected = _suspected_match(normalized, popular)
            similar_to: str | None = None
            distance: int | None = None
            if offline:
                if suspected is None:
                    continue
                similar_to, distance = suspected
                findings.append(
                    DependencyFinding(
                        package_name=package,
                        normalized_name=normalized,
                        source_file=source_file,
                        status=DependencyStatus.SUSPECT_TYPOSQUAT,
                        similar_to=similar_to,
                        edit_distance=distance,
                        detail=f"Name is unusually similar to popular package {similar_to}",
                    )
                )
                continue
            if client is None:
                raise ConfigurationError("Online lookup client was not initialized")
            status, detail = _lookup_package(client, normalized)
            if status is DependencyStatus.OK and suspected is not None:
                similar_to, distance = suspected
                status = DependencyStatus.SUSPECT_TYPOSQUAT
                detail = f"Name is unusually similar to popular package {similar_to}"
            else:
                similar_to = suspected[0] if suspected else None
                distance = suspected[1] if suspected else None
            findings.append(
                DependencyFinding(
                    package_name=package,
                    normalized_name=normalized,
                    source_file=source_file,
                    status=status,
                    similar_to=similar_to,
                    edit_distance=distance,
                    detail=detail,
                )
            )
    finally:
        if client is not None:
            client.close()
    return tuple(
        sorted(
            findings,
            key=lambda item: (
                item.normalized_name,
                item.source_file,
                item.status.value,
            ),
        )
    )

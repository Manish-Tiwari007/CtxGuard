import ast
import json
import os
import xml.etree.ElementTree as ET
from dataclasses import asdict, replace
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath

from ctxguard.errors import GitExecutionError, WorkspaceBoundaryError
from ctxguard.fs_guard import is_binary, resolve_safe_path, should_exclude
from ctxguard.git_safe import run_git
from ctxguard.models import (
    ContextSlice,
    PackMode,
    PackResult,
    RedactionFinding,
    SourceCandidate,
)
from ctxguard.redactor import redact
from ctxguard.tokenizer import TokenCounter, get_counter

_TIER_THREE_PATHS = frozenset({"README.md", "pyproject.toml", "setup.py", "setup.cfg", "tox.ini"})
_TRUNCATION_NOTICE = "\n[...truncated to fit token budget...]\n"


def _relative_paths(output: str) -> set[str]:
    return {
        PurePosixPath(path.replace("\\", "/")).as_posix() for path in output.split("\x00") if path
    }


def _changed_paths(root: Path, base: str | None) -> set[str]:
    if base is not None and (not base or base.startswith("-")):
        raise GitExecutionError("The base revision must be a non-empty Git revision")
    diff_args = ["--name-only", "-z", "--diff-filter=ACMRTUXB", "--relative"]
    outputs: tuple[str, ...]
    if base is None:
        outputs = (
            run_git(root, ["diff", *diff_args, "--"]),
            run_git(root, ["diff", "--cached", *diff_args, "--"]),
        )
    else:
        outputs = (run_git(root, ["diff", *diff_args, base, "--"]),)
    untracked = run_git(root, ["ls-files", "--others", "--exclude-standard", "-z"])
    changed = set().union(*(_relative_paths(output) for output in outputs))
    return changed | _relative_paths(untracked)


def _walk_files(root: Path) -> list[str]:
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
            candidate = current_path / name
            rel_path = candidate.relative_to(root).as_posix()
            if candidate.is_symlink() or should_exclude(root, rel_path):
                continue
            paths.append(rel_path)
    return paths


def _matches_patterns(rel_path: str, include: tuple[str, ...], exclude: tuple[str, ...]) -> bool:
    if any(fnmatchcase(rel_path, pattern) for pattern in exclude):
        return False
    return not include or any(fnmatchcase(rel_path, pattern) for pattern in include)


def _module_index(paths: list[str]) -> dict[str, str]:
    index: dict[str, str] = {}
    for rel_path in paths:
        path = PurePosixPath(rel_path)
        if path.suffix != ".py":
            continue
        parts = list(path.with_suffix("").parts)
        if parts and parts[0] == "src":
            parts = parts[1:]
        if parts and parts[-1] == "__init__":
            parts.pop()
        if parts:
            index[".".join(parts)] = rel_path
    return index


def _local_imports(root: Path, changed: set[str], module_index: dict[str, str]) -> set[str]:
    found: set[str] = set()
    for rel_path in sorted(changed):
        if not rel_path.endswith(".py"):
            continue
        safe_path = resolve_safe_path(root, rel_path)
        try:
            tree = ast.parse(safe_path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, SyntaxError):
            continue
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
        for name in imported:
            module = name
            while module:
                if module in module_index:
                    found.add(module_index[module])
                    break
                module = module.rpartition(".")[0]
    return found - changed


def _candidate_paths(
    root: Path,
    mode: PackMode,
    base: str | None,
    include: tuple[str, ...],
    exclude: tuple[str, ...],
) -> tuple[list[SourceCandidate], set[str], list[str]]:
    all_paths = _walk_files(root)
    if mode is PackMode.FULL:
        changed: set[str] = set()
        selected = set(all_paths)
    else:
        changed = _changed_paths(root, base)
        selected = changed
    selected = {path for path in selected if _matches_patterns(path, include, exclude)}
    valid_paths: set[str] = set()
    skipped: list[str] = []
    for rel_path in sorted(selected):
        try:
            path = resolve_safe_path(root, rel_path)
            if not path.is_file() or is_binary(path) or should_exclude(root, rel_path):
                skipped.append(rel_path)
                continue
        except WorkspaceBoundaryError:
            skipped.append(rel_path)
            continue
        valid_paths.add(rel_path)

    index = _module_index(all_paths)
    tier_two = _local_imports(root, valid_paths, index) if mode is PackMode.DIFF else set()
    tier_three = (
        {path for path in all_paths if path in _TIER_THREE_PATHS}
        if mode is PackMode.DIFF
        else set()
    )
    tiers: dict[str, int] = {}
    for candidate_path in valid_paths:
        tiers[candidate_path] = 1
    for candidate_path in tier_two - valid_paths:
        if _matches_patterns(candidate_path, include, exclude):
            tiers[candidate_path] = 2
    for candidate_path in tier_three - valid_paths - tier_two:
        if _matches_patterns(candidate_path, include, exclude):
            tiers[candidate_path] = 3

    candidates: list[SourceCandidate] = []
    for rel_path, tier in sorted(tiers.items(), key=lambda item: (item[1], item[0])):
        path = resolve_safe_path(root, rel_path)
        if not path.is_file() or is_binary(path) or should_exclude(root, rel_path):
            skipped.append(rel_path)
            continue
        candidates.append(
            SourceCandidate(
                rel_path=rel_path,
                tier=tier,
                size_bytes=path.stat().st_size,
                is_diff_target=rel_path in changed,
            )
        )
    return candidates, changed, sorted(set(skipped))


def _build_pack_result(
    workspace: str,
    mode: PackMode,
    max_tokens: int,
    included: list[ContextSlice],
    skipped: list[str],
    redaction_count: int,
    counter: TokenCounter,
    output_format: str,
) -> PackResult:
    result = PackResult(
        workspace=workspace,
        mode=mode,
        tokenizer_id=counter.tokenizer_id,
        max_tokens=max_tokens,
        total_tokens=0,
        included_slices=tuple(included),
        skipped_paths=tuple(sorted(set(skipped))),
        redaction_count=redaction_count,
    )
    seen: set[int] = set()
    for _ in range(32):
        rendered_tokens = counter.count(render_pack(result, output_format))
        if rendered_tokens == result.total_tokens:
            return result
        if rendered_tokens in seen:
            raise RuntimeError("Could not stabilize the rendered token count")
        seen.add(result.total_tokens)
        result = replace(result, total_tokens=rendered_tokens)
    raise RuntimeError("Could not stabilize the rendered token count")


def _diff_content(root: Path, rel_path: str, base: str | None) -> str:
    if base is not None:
        return run_git(root, ["diff", base, "--", rel_path])
    return run_git(root, ["diff", "--", rel_path]) + run_git(
        root, ["diff", "--cached", "--", rel_path]
    )


def pack_workspace(
    workspace: Path,
    mode: PackMode = PackMode.DIFF,
    base: str | None = None,
    max_tokens: int = 32000,
    tokenizer: str = "auto",
    redact_secrets: bool = True,
    include: tuple[str, ...] = (),
    exclude: tuple[str, ...] = (),
    output_format: str = "markdown",
) -> PackResult:
    if max_tokens < 100:
        raise ValueError("max_tokens must be at least 100")
    root = workspace.resolve(strict=True)
    counter = get_counter(tokenizer)
    candidates, _changed, skipped = _candidate_paths(
        root,
        mode,
        base,
        include,
        exclude,
    )
    included: list[ContextSlice] = []
    redaction_count = 0
    for candidate in candidates:
        path = resolve_safe_path(root, candidate.rel_path)
        content = path.read_text(encoding="utf-8", errors="replace")
        findings: tuple[RedactionFinding, ...] = ()
        if redact_secrets:
            content, findings = redact(content, candidate.rel_path)
        content_slice = ContextSlice(
            rel_path=candidate.rel_path,
            tier=candidate.tier,
            tokens=counter.count(content),
            truncated=False,
            content=content,
            redactions=findings,
        )
        candidate_redactions = sum(finding.match_count for finding in findings)
        proposed = _build_pack_result(
            root.name,
            mode,
            max_tokens,
            [*included, content_slice],
            skipped,
            redaction_count + candidate_redactions,
            counter,
            output_format,
        )
        if proposed.total_tokens <= max_tokens:
            included.append(content_slice)
            redaction_count += candidate_redactions
            continue

        fallback = content
        if candidate.is_diff_target and mode is PackMode.DIFF:
            fallback = _diff_content(root, candidate.rel_path, base) or content
        fallback_findings = findings
        if redact_secrets and fallback != content:
            fallback, fallback_findings = redact(fallback, candidate.rel_path)
        fallback_slice = replace(
            content_slice,
            tokens=counter.count(fallback),
            content=fallback,
            redactions=fallback_findings,
        )
        fallback_redactions = sum(finding.match_count for finding in fallback_findings)
        proposed = _build_pack_result(
            root.name,
            mode,
            max_tokens,
            [*included, fallback_slice],
            skipped,
            redaction_count + fallback_redactions,
            counter,
            output_format,
        )
        if proposed.total_tokens <= max_tokens:
            included.append(fallback_slice)
            redaction_count += fallback_redactions
            continue

        low, high = 0, len(fallback)
        best: ContextSlice | None = None
        while low <= high:
            middle = (low + high) // 2
            truncated_content = fallback[:middle] + _TRUNCATION_NOTICE
            truncated_slice = replace(
                fallback_slice,
                tokens=counter.count(truncated_content),
                truncated=True,
                content=truncated_content,
            )
            proposed = _build_pack_result(
                root.name,
                mode,
                max_tokens,
                [*included, truncated_slice],
                skipped,
                redaction_count + fallback_redactions,
                counter,
                output_format,
            )
            if proposed.total_tokens <= max_tokens:
                best = truncated_slice
                low = middle + 1
            else:
                high = middle - 1
        if best is None:
            skipped.append(candidate.rel_path)
            continue
        prefix = best.content[: -len(_TRUNCATION_NOTICE)]
        if "\n" in prefix and not prefix.endswith("\n"):
            line_prefix = prefix.rsplit("\n", 1)[0] + "\n"
            line_content = line_prefix + _TRUNCATION_NOTICE
            line_slice = replace(
                best,
                tokens=counter.count(line_content),
                content=line_content,
            )
            proposed = _build_pack_result(
                root.name,
                mode,
                max_tokens,
                [*included, line_slice],
                skipped,
                redaction_count + fallback_redactions,
                counter,
                output_format,
            )
            if proposed.total_tokens <= max_tokens:
                best = line_slice
        included.append(best)
        redaction_count += fallback_redactions

    result = _build_pack_result(
        root.name,
        mode,
        max_tokens,
        included,
        skipped,
        redaction_count,
        counter,
        output_format,
    )
    while result.total_tokens > max_tokens and included:
        removed = included.pop()
        skipped.append(removed.rel_path)
        redaction_count -= sum(finding.match_count for finding in removed.redactions)
        result = _build_pack_result(
            root.name,
            mode,
            max_tokens,
            included,
            skipped,
            redaction_count,
            counter,
            output_format,
        )
    if result.total_tokens > max_tokens:
        raise ValueError("Pack metadata exceeds the rendered output token budget")
    return result


def _jsonable(value: object) -> object:
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if hasattr(value, "value"):
        return value.value
    return value


def render_pack(result: PackResult, output_format: str = "markdown") -> str:
    data = _jsonable(asdict(result))
    if output_format == "json":
        return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if output_format == "xml":
        root = ET.Element("ctxguard-pack")
        ET.SubElement(root, "workspace").text = result.workspace
        ET.SubElement(root, "mode").text = result.mode.value
        ET.SubElement(root, "tokenizer").text = result.tokenizer_id
        ET.SubElement(root, "total-tokens").text = str(result.total_tokens)
        files = ET.SubElement(root, "files")
        for item in result.included_slices:
            node = ET.SubElement(
                files,
                "file",
                {"path": item.rel_path, "tier": str(item.tier), "tokens": str(item.tokens)},
            )
            node.text = item.content
        return ET.tostring(root, encoding="unicode") + "\n"
    if output_format != "markdown":
        raise ValueError(f"Unknown output format: {output_format}")
    lines = [
        f"# Context bundle: {result.workspace}",
        "",
        f"Mode: {result.mode.value} | Tokens: {result.total_tokens}/{result.max_tokens}",
        f"Tokenizer: {result.tokenizer_id}",
    ]
    for item in result.included_slices:
        lines.extend(
            [
                "",
                f"## {item.rel_path} (tier {item.tier}, {item.tokens} tokens)",
                "",
                "```",
                item.content.rstrip(),
                "```",
            ]
        )
    return "\n".join(lines) + "\n"

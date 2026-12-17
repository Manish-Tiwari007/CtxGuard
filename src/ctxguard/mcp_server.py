import json
from dataclasses import asdict
from importlib import import_module
from pathlib import Path, PurePosixPath
from typing import Any

from ctxguard.budgeter import budget_workspace, render_budget
from ctxguard.errors import ConfigurationError
from ctxguard.fs_guard import resolve_safe_path
from ctxguard.models import OutputFormat, PackMode
from ctxguard.packer import pack_workspace, render_pack
from ctxguard.pypi_checker import check_dependencies as check_dependencies_core


def _validate_paths(workspace: Path, rel_paths: list[str]) -> tuple[str, ...]:
    validated: list[str] = []
    for rel_path in rel_paths:
        normalized = rel_path.replace("\\", "/")
        pure_path = PurePosixPath(normalized)
        if pure_path.is_absolute() or ".." in pure_path.parts:
            raise ConfigurationError("MCP paths must stay inside the configured workspace")
        resolve_safe_path(workspace, normalized)
        validated.append(pure_path.as_posix())
    return tuple(validated)


def run_mcp(workspace: Path) -> None:
    root = workspace.resolve(strict=True)
    try:
        fastmcp = import_module("mcp.server.fastmcp")
    except ModuleNotFoundError as exc:
        raise ConfigurationError(
            "MCP support is optional; install ctxguard[mcp] to enable it"
        ) from exc
    server_type: Any = fastmcp.FastMCP
    server: Any = server_type("ctxguard")

    def pack_diff(
        base: str | None = None,
        max_tokens: int = 16000,
        mode: str = "diff",
        include: list[str] | None = None,
    ) -> str:
        if max_tokens < 100:
            raise ValueError("max_tokens must be at least 100")
        if mode not in {"diff", "full"}:
            raise ValueError("mode must be diff or full")
        patterns = include or []
        _validate_paths(root, patterns)
        result = pack_workspace(
            root,
            mode=PackMode(mode),
            base=base,
            max_tokens=max_tokens,
            include=tuple(patterns),
            output_format=OutputFormat.JSON.value,
        )
        return render_pack(result, "json")

    def check_dependencies(
        rel_paths: list[str] | None = None,
        offline: bool = False,
    ) -> str:
        paths = _validate_paths(root, rel_paths or [])
        findings = check_dependencies_core(root, paths or None, offline=offline)
        return json.dumps(
            [{**asdict(finding), "status": finding.status.value} for finding in findings],
            ensure_ascii=False,
            sort_keys=True,
        )

    def estimate_budget(
        rel_paths: list[str] | None = None,
        assumed_output_tokens: int = 1000,
    ) -> str:
        paths = _validate_paths(root, rel_paths or [])
        report = budget_workspace(
            root,
            rel_paths=paths or None,
            output_tokens=assumed_output_tokens,
        )
        return render_budget(report, as_json=True)

    server.tool()(pack_diff)
    server.tool()(check_dependencies)
    server.tool()(estimate_budget)
    server.run(transport="stdio")

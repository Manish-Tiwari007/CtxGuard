import json
import os
import sys
from dataclasses import asdict
from pathlib import Path
from typing import NoReturn

import typer

from ctxguard.budgeter import budget_text, budget_workspace, render_budget
from ctxguard.errors import CtxGuardError
from ctxguard.fs_guard import resolve_safe_path
from ctxguard.mcp_server import run_mcp
from ctxguard.models import DependencyStatus, OutputFormat, PackMode
from ctxguard.packer import pack_workspace, render_pack
from ctxguard.pypi_checker import check_dependencies

app = typer.Typer(
    name="ctxguard",
    help="Budget repository context and check Python dependencies safely.",
    no_args_is_help=True,
    add_completion=False,
)


def _report_error(error: Exception) -> NoReturn:
    typer.echo(f"ctxguard: {error}", err=True)
    raise typer.Exit(code=1) from error


@app.command()
def pack(
    path: Path = typer.Argument(Path(".")),
    mode: PackMode = typer.Option(PackMode.DIFF, "--mode"),
    base: str | None = typer.Option(None, "--base"),
    max_tokens: int = typer.Option(
        32000,
        "--max-tokens",
        min=100,
        help="Token limit for the complete rendered bundle, including wrappers and metadata.",
    ),
    output_format: OutputFormat = typer.Option(OutputFormat.MARKDOWN, "--format"),
    out: Path | None = typer.Option(None, "--out"),
    include: list[str] = typer.Option([], "--include"),
    exclude: list[str] = typer.Option([], "--exclude"),
    redact_secrets: bool = typer.Option(True, "--redact/--no-redact"),
    fail_on_secret: bool = typer.Option(False, "--fail-on-secret"),
    tokenizer: str = typer.Option("auto", "--tokenizer"),
) -> None:
    try:
        root = path.resolve(strict=True)
        result = pack_workspace(
            root,
            mode=mode,
            base=base,
            max_tokens=max_tokens,
            tokenizer=tokenizer,
            redact_secrets=redact_secrets,
            include=tuple(include),
            exclude=tuple(exclude),
            output_format=output_format.value,
        )
        rendered = render_pack(result, output_format.value)
        if out is None:
            typer.echo(rendered, nl=False)
        else:
            output_path = resolve_safe_path(root, out)
            output_path.write_text(rendered, encoding="utf-8")
        typer.echo(
            (
                f"ctxguard: {result.total_tokens}/{result.max_tokens} tokens; "
                f"{len(result.skipped_paths)} skipped; "
                f"{result.redaction_count} redactions"
            ),
            err=True,
        )
        if fail_on_secret and result.redaction_count:
            raise typer.Exit(code=2)
    except typer.Exit:
        raise
    except (CtxGuardError, OSError, ValueError) as exc:
        _report_error(exc)


@app.command()
def budget(
    paths: list[Path] | None = typer.Argument(None),
    stdin: bool = typer.Option(False, "--stdin"),
    output_tokens: int = typer.Option(1000, "--output-tokens", min=0),
    tokenizer: str = typer.Option("auto", "--tokenizer"),
    pricing: Path | None = typer.Option(None, "--pricing"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    try:
        if stdin and paths:
            raise ValueError("Use either --stdin or file paths, not both")
        if stdin:
            report = budget_text(
                sys.stdin.read(),
                tokenizer=tokenizer,
                output_tokens=output_tokens,
                pricing_file=pricing,
            )
        else:
            resolved = [path.resolve(strict=True) for path in (paths or [Path(".")])]
            anchors = [path if path.is_dir() else path.parent for path in resolved]
            root = Path(os.path.commonpath([str(path) for path in anchors])).resolve(strict=True)
            rel_paths = tuple(path.relative_to(root).as_posix() for path in resolved)
            report = budget_workspace(
                root,
                rel_paths=rel_paths,
                tokenizer=tokenizer,
                output_tokens=output_tokens,
                pricing_file=pricing,
            )
        typer.echo(render_budget(report, as_json=as_json))
    except (CtxGuardError, OSError, ValueError) as exc:
        _report_error(exc)


@app.command()
def check(
    path: Path = typer.Argument(Path(".")),
    base: str | None = typer.Option(None, "--base"),
    offline: bool = typer.Option(False, "--offline"),
    as_json: bool = typer.Option(False, "--json"),
    strict_errors: bool = typer.Option(False, "--strict-errors"),
) -> None:
    try:
        findings = check_dependencies(path.resolve(strict=True), offline=offline, base=base)
        if as_json:
            typer.echo(
                json.dumps(
                    [
                        {
                            **asdict(finding),
                            "status": finding.status.value,
                        }
                        for finding in findings
                    ],
                    ensure_ascii=False,
                    sort_keys=True,
                    indent=2,
                )
            )
        else:
            for finding in findings:
                typer.echo(
                    f"{finding.status.value}: {finding.package_name} "
                    f"({finding.source_file}) - {finding.detail}"
                )
        policy_failure = any(
            finding.status
            in {
                DependencyStatus.NOT_FOUND,
                DependencyStatus.SUSPECT_TYPOSQUAT,
            }
            or (strict_errors and finding.status is DependencyStatus.LOOKUP_ERROR)
            for finding in findings
        )
        if policy_failure:
            raise typer.Exit(code=2)
    except typer.Exit:
        raise
    except (CtxGuardError, OSError, ValueError) as exc:
        _report_error(exc)


@app.command()
def mcp(
    workspace: Path = typer.Option(Path("."), "--workspace"),
) -> None:
    try:
        run_mcp(workspace.resolve(strict=True))
    except (CtxGuardError, OSError) as exc:
        _report_error(exc)


def main() -> None:
    app()

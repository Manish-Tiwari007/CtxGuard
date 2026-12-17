import json
import os
from dataclasses import asdict
from pathlib import Path

from ctxguard.fs_guard import is_binary, resolve_safe_path, should_exclude
from ctxguard.models import BudgetReport, ModelCostEstimate
from ctxguard.tokenizer import get_counter, load_pricing


def _selected_files(root: Path, rel_paths: tuple[str, ...] | None) -> list[str]:
    if rel_paths is not None:
        selected: set[str] = set()
        for rel_path in rel_paths:
            path = resolve_safe_path(root, rel_path)
            if path.is_dir():
                for current, dirs, names in os.walk(path, followlinks=False):
                    current_path = Path(current)
                    dirs[:] = sorted(
                        name for name in dirs if not (current_path / name).is_symlink()
                    )
                    for name in sorted(names):
                        file_path = current_path / name
                        relative = file_path.relative_to(root).as_posix()
                        if not file_path.is_symlink() and not should_exclude(root, relative):
                            selected.add(relative)
            elif path.is_file() and not should_exclude(root, rel_path):
                selected.add(Path(rel_path).as_posix())
        return sorted(selected)

    selected_paths: list[str] = []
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
            and not should_exclude(
                root,
                (current_path / name).relative_to(root).as_posix(),
            )
        )
        for name in sorted(names):
            file_path = current_path / name
            rel_path = file_path.relative_to(root).as_posix()
            if not file_path.is_symlink() and not should_exclude(root, rel_path):
                selected_paths.append(rel_path)
    return selected_paths


def budget_workspace(
    workspace: Path,
    rel_paths: tuple[str, ...] | None = None,
    tokenizer: str = "auto",
    output_tokens: int = 1000,
    pricing_file: Path | None = None,
) -> BudgetReport:
    if output_tokens < 0:
        raise ValueError("output_tokens cannot be negative")
    root = workspace.resolve(strict=True)
    counter = get_counter(tokenizer)
    pricing = load_pricing(pricing_file)
    file_tokens: list[tuple[str, int]] = []
    for rel_path in _selected_files(root, rel_paths):
        path = resolve_safe_path(root, rel_path)
        if not path.is_file() or is_binary(path):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        file_tokens.append((rel_path, counter.count(text)))
    total_tokens = sum(tokens for _, tokens in file_tokens)
    estimates = tuple(
        ModelCostEstimate(
            model_id=model,
            input_cost_usd=total_tokens * input_rate / 1_000_000,
            assumed_output_tokens=output_tokens,
            output_cost_usd=output_tokens * output_rate / 1_000_000,
            total_cost_usd=(total_tokens * input_rate + output_tokens * output_rate) / 1_000_000,
        )
        for model, (input_rate, output_rate) in sorted(pricing.items())
    )
    return BudgetReport(
        tokenizer_id=counter.tokenizer_id,
        total_files=len(file_tokens),
        total_tokens=total_tokens,
        top_files=tuple(sorted(file_tokens, key=lambda item: (-item[1], item[0]))[:10]),
        estimates=estimates,
    )


def budget_text(
    text: str,
    tokenizer: str = "auto",
    output_tokens: int = 1000,
    pricing_file: Path | None = None,
) -> BudgetReport:
    if output_tokens < 0:
        raise ValueError("output_tokens cannot be negative")
    counter = get_counter(tokenizer)
    total_tokens = counter.count(text)
    estimates = tuple(
        ModelCostEstimate(
            model_id=model,
            input_cost_usd=total_tokens * input_rate / 1_000_000,
            assumed_output_tokens=output_tokens,
            output_cost_usd=output_tokens * output_rate / 1_000_000,
            total_cost_usd=(total_tokens * input_rate + output_tokens * output_rate) / 1_000_000,
        )
        for model, (input_rate, output_rate) in sorted(load_pricing(pricing_file).items())
    )
    return BudgetReport(
        tokenizer_id=counter.tokenizer_id,
        total_files=1,
        total_tokens=total_tokens,
        top_files=(("<stdin>", total_tokens),),
        estimates=estimates,
    )


def render_budget(report: BudgetReport, as_json: bool = False) -> str:
    if as_json:
        return json.dumps(asdict(report), ensure_ascii=False, sort_keys=True, indent=2)
    lines = [
        f"Files: {report.total_files}",
        f"Tokens: {report.total_tokens}",
        f"Tokenizer: {report.tokenizer_id}",
        "",
        "Largest files:",
    ]
    lines.extend(f"  {path}: {tokens}" for path, tokens in report.top_files)
    lines.extend(["", "Indicative model costs (USD):"])
    lines.extend(
        f"  {estimate.model_id}: ${estimate.total_cost_usd:.6f}" for estimate in report.estimates
    )
    return "\n".join(lines)

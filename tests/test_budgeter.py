import json
from pathlib import Path

from ctxguard.budgeter import budget_workspace, render_budget


def test_budget_workspace_counts_files_and_computes_costs(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("12345678", encoding="utf-8")
    (tmp_path / "b.py").write_text("abcd", encoding="utf-8")
    (tmp_path / "hidden.lock").write_text("ignored", encoding="utf-8")

    report = budget_workspace(tmp_path, tokenizer="heuristic", output_tokens=100)

    assert report.total_files == 2
    assert report.total_tokens == 3
    assert report.top_files == (("a.py", 2), ("b.py", 1))
    assert report.estimates
    assert json.loads(render_budget(report, as_json=True))["total_tokens"] == 3

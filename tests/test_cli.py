import json
from pathlib import Path

from typer.testing import CliRunner

from ctxguard.cli import app
from ctxguard.tokenizer import HeuristicCounter

runner = CliRunner()


def test_pack_full_json_command(tmp_path: Path) -> None:
    (tmp_path / "source.py").write_text("print('hello')\n", encoding="utf-8")

    result = runner.invoke(
        app,
        [
            "pack",
            str(tmp_path),
            "--mode",
            "full",
            "--tokenizer",
            "heuristic",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["included_slices"][0]["rel_path"] == "source.py"


def test_pack_json_cli_caps_the_serialized_output(tmp_path: Path) -> None:
    (tmp_path / "source.py").write_text(
        'value = "' + ("x" * 1000) + '"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "pack",
            str(tmp_path),
            "--mode",
            "full",
            "--max-tokens",
            "200",
            "--tokenizer",
            "heuristic",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 0, result.output
    bundle = json.loads(result.stdout)
    assert HeuristicCounter().count(result.stdout) == bundle["total_tokens"]
    assert bundle["total_tokens"] <= bundle["max_tokens"]


def test_offline_check_returns_policy_exit_code(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "sample-project"\ndependencies = ["requesst"]\n',
        encoding="utf-8",
    )

    result = runner.invoke(app, ["check", str(tmp_path), "--offline", "--json"])

    assert result.exit_code == 2
    assert json.loads(result.stdout)[0]["status"] == "suspect_typosquat"


def test_budget_reads_stdin_as_json() -> None:
    result = runner.invoke(
        app,
        ["budget", "--stdin", "--tokenizer", "heuristic", "--json"],
        input="12345678",
    )

    assert result.exit_code == 0
    assert json.loads(result.stdout)["total_tokens"] == 2

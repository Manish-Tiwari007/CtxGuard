import subprocess
import sys
from pathlib import Path

from ctxguard.git_safe import redact_url, run_git


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def test_run_git_uses_repository_and_suppresses_external_diff(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    marker = tmp_path / "executed"
    external_script = tmp_path / "external.py"
    external_script.write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('executed')\n",
        encoding="utf-8",
    )
    _git(
        repo,
        "config",
        "diff.evil.command",
        f'"{sys.executable}" "{external_script}"',
    )
    (repo / ".gitattributes").write_text("*.txt diff=evil\n", encoding="utf-8")
    (repo / "file.txt").write_text("content\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "init")
    (repo / "file.txt").write_text("changed\n", encoding="utf-8")

    run_git(repo, ["diff", "--", "file.txt"])

    assert not marker.exists()


def test_redact_url_removes_userinfo_and_query_credentials() -> None:
    assert redact_url(
        "https://user:password@example.com/repo?token=hidden&oauth_token=secret&key=value"
    ) == ("https://[REDACTED]@example.com/repo?token=***&oauth_token=***&key=***")

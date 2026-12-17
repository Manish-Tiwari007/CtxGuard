from pathlib import Path

import httpx

from ctxguard.models import DependencyStatus
from ctxguard.pypi_checker import check_dependencies, normalize_package_name


def _project(root: Path) -> None:
    (root / "pyproject.toml").write_text(
        '[project]\nname = "sample-project"\ndependencies = ["requests>=2", "requesst"]\n',
        encoding="utf-8",
    )
    source = root / "src" / "sample"
    source.mkdir(parents=True)
    (source / "main.py").write_text(
        "import os\nimport requests\nimport requesst\n",
        encoding="utf-8",
    )


def test_normalization_and_offline_typosquat_detection(tmp_path: Path) -> None:
    _project(tmp_path)

    findings = check_dependencies(tmp_path, offline=True)

    assert normalize_package_name("Requests_Pkg.v2") == "requests-pkg-v2"
    assert any(
        item.package_name == "requesst" and item.status is DependencyStatus.SUSPECT_TYPOSQUAT
        for item in findings
    )
    assert all(item.package_name != "os" for item in findings)


def test_online_lookup_uses_pypi_and_marks_missing_package(tmp_path: Path) -> None:
    _project(tmp_path)
    requested_hosts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_hosts.append(str(request.url))
        if request.url.path.endswith("/requesst/json"):
            return httpx.Response(404)
        name = request.url.path.split("/")[-2]
        return httpx.Response(200, json={"info": {"name": name}})

    findings = check_dependencies(
        tmp_path,
        transport=httpx.MockTransport(handler),
    )

    assert requested_hosts
    assert all(url.startswith("https://pypi.org/pypi/") for url in requested_hosts)
    assert any(item.status is DependencyStatus.NOT_FOUND for item in findings)

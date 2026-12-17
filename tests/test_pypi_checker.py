from pathlib import Path

import httpx
import pytest

from ctxguard.errors import ConfigurationError
from ctxguard.git_safe import run_git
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


def _init_git(root: Path) -> None:
    run_git(root, ["init", "-q"])
    run_git(root, ["config", "user.name", "CtxGuard Tests"])
    run_git(root, ["config", "user.email", "ctxguard-tests@example.invalid"])


def _commit_all(root: Path, message: str) -> None:
    run_git(root, ["add", "-A", "--"])
    run_git(root, ["commit", "-qm", message])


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


def test_requirements_and_imports_map_distributions_and_skip_local_stdlib(
    tmp_path: Path,
) -> None:
    (tmp_path / "requirements-dev.txt").write_text(
        "Requests>=2\nPyYAML==6\nrequests @ https://example.invalid/requests.whl\n"
        "-r requirements-extra.txt\n",
        encoding="utf-8",
    )
    source = tmp_path / "src" / "sample"
    source.mkdir(parents=True)
    (source / "__init__.py").write_text("", encoding="utf-8")
    (source / "main.py").write_text(
        "import os\nimport requests\nimport PIL\nimport yaml\nimport sample\n",
        encoding="utf-8",
    )
    (source / "broken.py").write_text("def invalid(:\n", encoding="utf-8")
    requested: set[str] = set()

    def handler(request: httpx.Request) -> httpx.Response:
        package = request.url.path.split("/")[-2]
        requested.add(package)
        return httpx.Response(200, json={"info": {"name": package}})

    findings = check_dependencies(
        tmp_path,
        transport=httpx.MockTransport(handler),
    )

    assert requested == {"requests", "pillow", "pyyaml"}
    assert all(item.status is DependencyStatus.OK for item in findings)
    assert all(item.package_name not in {"os", "sample"} for item in findings)


def test_bad_pyproject_fails_clearly(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project\n", encoding="utf-8")

    with pytest.raises(ConfigurationError, match=r"Invalid pyproject\.toml"):
        check_dependencies(tmp_path, offline=True)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(503),
        httpx.Response(302, headers={"Location": "https://example.invalid"}),
        httpx.Response(200, content=b"not json"),
        httpx.Response(200, json={"info": {"name": "different-package"}}),
    ],
)
def test_unexpected_pypi_responses_are_reported_as_lookup_errors(
    tmp_path: Path,
    response: httpx.Response,
) -> None:
    _project(tmp_path)

    def handler(_request: httpx.Request) -> httpx.Response:
        return response

    findings = check_dependencies(
        tmp_path,
        rel_paths=("pyproject.toml",),
        transport=httpx.MockTransport(handler),
    )

    assert len(findings) == 2
    assert all(item.status is DependencyStatus.LOOKUP_ERROR for item in findings)


def test_pypi_transport_errors_are_reported_without_leaking_details(
    tmp_path: Path,
) -> None:
    _project(tmp_path)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("private transport detail", request=request)

    findings = check_dependencies(
        tmp_path,
        rel_paths=("pyproject.toml",),
        transport=httpx.MockTransport(handler),
    )

    assert len(findings) == 2
    assert all(item.status is DependencyStatus.LOOKUP_ERROR for item in findings)
    assert all(item.detail == "PyPI lookup timed out" for item in findings)


def test_base_scans_only_changed_source_paths(tmp_path: Path) -> None:
    _init_git(tmp_path)
    source = tmp_path / "src" / "sample"
    source.mkdir(parents=True)
    (source / "main.py").write_text("import os\n", encoding="utf-8")
    (tmp_path / "unchanged.py").write_text("import requesst\n", encoding="utf-8")
    _commit_all(tmp_path, "base")
    (source / "main.py").write_text("import requesst\n", encoding="utf-8")

    findings = check_dependencies(tmp_path, offline=True, base="HEAD")

    assert len(findings) == 1
    assert findings[0].package_name == "requesst"
    assert findings[0].source_file == "src/sample/main.py"

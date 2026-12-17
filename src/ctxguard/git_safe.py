import os
import re
import subprocess
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlsplit, urlunsplit

from ctxguard.errors import GitExecutionError

_SENSITIVE_QUERY_KEYS = frozenset({"token", "access_token", "private_token", "oauth_token", "key"})


def redact_url(value: str) -> str:
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        return "[REDACTED_URL]"
    if not parts.scheme or not parts.netloc:
        return value
    hostname = parts.hostname or ""
    if ":" in hostname and not hostname.startswith("["):
        hostname = f"[{hostname}]"
    if port is not None:
        hostname = f"{hostname}:{port}"
    netloc = f"[REDACTED]@{hostname}" if parts.username or parts.password else hostname
    query = "&".join(
        f"{quote(key, safe='')}="
        f"{quote('***' if key.lower() in _SENSITIVE_QUERY_KEYS else item, safe='*')}"
        for key, item in parse_qsl(parts.query, keep_blank_values=True)
    )
    return urlunsplit((parts.scheme, netloc, parts.path, query, parts.fragment))


def run_git(
    workspace: Path,
    args: list[str],
    timeout: float = 5.0,
) -> str:
    root = workspace.resolve(strict=True)
    command_args = list(args)
    if command_args and command_args[0] in {"diff", "diff-tree", "show"}:
        command_args[1:1] = ["--no-ext-diff", "--no-textconv"]
    safe_args = [
        "-c",
        "protocol.file.allow=never",
        "-c",
        "core.fsmonitor=false",
        "-c",
        f"core.hooksPath={os.devnull}",
        "-c",
        "diff.external=",
        "-c",
        "gpg.program=false",
        "-c",
        "credential.helper=",
        "--no-optional-locks",
        *command_args,
    ]
    environment = os.environ.copy()
    environment.update(
        {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    try:
        result = subprocess.run(
            ["git", *safe_args],
            cwd=root,
            env=environment,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise GitExecutionError("Git command exceeded its time limit") from exc
    except OSError as exc:
        raise GitExecutionError("Git executable could not be started") from exc
    if result.returncode != 0:
        safe_stderr = re.sub(
            r"https?://\S+",
            lambda match: redact_url(match.group(0)),
            result.stderr,
        )
        raise GitExecutionError(safe_stderr.strip() or "Git command failed")
    return result.stdout

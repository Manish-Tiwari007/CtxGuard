import math
import re

from ctxguard.models import RedactionFinding

_PRIVATE_KEY = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----.*?"
    r"-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    re.DOTALL,
)
_KNOWN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("OPENAI_KEY", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("GITHUB_PAT", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")),
    ("AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
)
_ASSIGNMENT = re.compile(
    r"(?i)\b(?:api[_-]?key|access[_-]?token|secret|password|token)"
    r"\b\s*[:=]\s*(['\"]?)([A-Za-z0-9_+/=-]{16,})\1"
)


def _entropy(value: str) -> float:
    counts = {character: value.count(character) for character in set(value)}
    return -sum((count / len(value)) * math.log2(count / len(value)) for count in counts.values())


def redact(
    text: str,
    rel_path: str = "<memory>",
) -> tuple[str, tuple[RedactionFinding, ...]]:
    findings: list[RedactionFinding] = []
    private_matches = tuple(_PRIVATE_KEY.finditer(text))
    for match in reversed(private_matches):
        start_line = text.count("\n", 0, match.start()) + 1
        line_breaks = "\n" * match.group(0).count("\n")
        findings.append(
            RedactionFinding(
                rel_path=rel_path,
                rule_id="PRIVATE_KEY_HEADER",
                line_number=start_line,
                match_count=1,
            )
        )
        text = (
            text[: match.start()]
            + "[REDACTED:PRIVATE_KEY_HEADER]"
            + line_breaks
            + text[match.end() :]
        )

    lines = text.splitlines(keepends=True)
    output: list[str] = []
    for line_number, line in enumerate(lines, start=1):
        for rule_id, pattern in _KNOWN_PATTERNS:
            matches = tuple(pattern.finditer(line))
            if matches:
                findings.append(
                    RedactionFinding(
                        rel_path=rel_path,
                        rule_id=rule_id,
                        line_number=line_number,
                        match_count=len(matches),
                    )
                )
                for match in reversed(matches):
                    line = line[: match.start()] + f"[REDACTED:{rule_id}]" + line[match.end() :]
        assignments = tuple(_ASSIGNMENT.finditer(line))
        selected = tuple(
            match
            for match in assignments
            if len(match.group(2)) >= 24 and _entropy(match.group(2)) >= 3.5
        )
        if selected:
            findings.append(
                RedactionFinding(
                    rel_path=rel_path,
                    rule_id="HIGH_ENTROPY_ASSIGNMENT",
                    line_number=line_number,
                    match_count=len(selected),
                )
            )
            for match in reversed(selected):
                line = (
                    line[: match.start(2)]
                    + "[REDACTED:HIGH_ENTROPY_ASSIGNMENT]"
                    + line[match.end(2) :]
                )
        output.append(line)
    return "".join(output), tuple(findings)

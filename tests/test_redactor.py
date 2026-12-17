from ctxguard.redactor import redact


def test_redacts_sensitive_values_without_returning_them_in_findings() -> None:
    secret = "sk-" + "test" + "0" * 32
    output, findings = redact(f"api_key = {secret}\n")

    assert secret not in output
    assert "[REDACTED:" in output
    assert findings
    assert all(not hasattr(finding, "match") for finding in findings)


def test_redacts_private_key_headers() -> None:
    output, findings = redact("-----BEGIN PRIVATE KEY-----\nmaterial\n-----END PRIVATE KEY-----")

    assert "material" not in output
    assert findings


def test_entropy_redaction_preserves_following_line_numbers() -> None:
    secret = "A1b2C3d4E5f6G7h8J9k0M1n2P3q4R5s6"
    output, findings = redact(
        f"-----BEGIN PRIVATE KEY-----\nmaterial\n-----END PRIVATE KEY-----\nsecret = {secret}\n"
    )

    assert secret not in output
    assert any(
        finding.rule_id == "HIGH_ENTROPY_ASSIGNMENT" and finding.line_number == 4
        for finding in findings
    )

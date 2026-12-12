import pytest

from app.redact import redact


@pytest.mark.parametrize(
    "raw,secret",
    [
        ("charge failed api_key=sk_live_ABCDEF123456", "ABCDEF123456"),
        ("Authorization: Bearer abcdef1234567890", "abcdef1234567890"),
        ("password: hunter2hunter2", "hunter2hunter2"),
        ("db postgresql://admin:s3cr3t@db:5432/x", "s3cr3t"),
        ("key AKIAABCDEFGHIJKLMNOP leaked", "AKIAABCDEFGHIJKLMNOP"),
    ],
)
def test_secrets_are_removed(raw: str, secret: str) -> None:
    assert secret not in redact(raw)


def test_ordinary_text_is_untouched() -> None:
    msg = "payments call failed: 503 Service Unavailable after 3 retries"
    assert redact(msg) == msg


def test_redaction_is_idempotent() -> None:
    once = redact("token=abc123456789")
    assert redact(once) == once

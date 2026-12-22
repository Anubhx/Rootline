import pytest

from app.agent.prompts import build_prompt
from app.redact import redact, redact_value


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


@pytest.mark.parametrize(
    "raw,secret",
    [
        ("GEMINI_API_KEY=abc123def456", "abc123def456"),
        ('config {"password": "correct horse"} loaded', "correct horse"),
        ("using AIza" + "B" * 35, "B" * 35),
        ("cloned with ghp_" + "c" * 36, "c" * 36),
        ("cookie " + ".".join(["eyJ" + "a" * 17, "eyJ" + "b" * 12, "c" * 12]), "c" * 12),
        ("-----BEGIN PRIVATE KEY-----\nMIIabc\n-----END PRIVATE KEY-----", "MIIabc"),
    ],
)
def test_more_secret_shapes_are_removed(raw: str, secret: str) -> None:
    assert secret not in redact(raw)


def test_structured_values_are_redacted_without_breaking_their_shape() -> None:
    value = {"reason": "password=abc", "list": ["token: xyz"], "api_key": "plainvalue", "tokens_used": 3}
    assert redact_value(value) == {
        "reason": "password=[REDACTED]",
        "list": ["token: [REDACTED]"],
        "api_key": "[REDACTED]",
        "tokens_used": 3,
    }


def test_secrets_never_reach_a_model() -> None:
    assert "hunter2" not in build_prompt("summarise", {"commit": "set password=hunter2"})

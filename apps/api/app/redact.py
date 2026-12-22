"""Secret redaction. Applied before storage and before any text can reach a model."""

from __future__ import annotations

import re
from typing import Any

# A secret's name, also as the end of a longer one such as GEMINI_API_KEY.
_NAME = r"(?:api[_-]?key|token|secret|password|passwd)"
_LABEL = rf"(?i)(?<![A-Za-z0-9])({_NAME})([\"']?\s*[=:]\s*)"
_SECRET_FIELD = re.compile(rf"(?i)(?:^|[_-]){_NAME}$")

_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S), "[REDACTED]"),
    (re.compile(r"\bsk_(?:live|test)_[A-Za-z0-9]{6,}"), "[REDACTED]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{35}"), "[REDACTED]"),
    (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})"), "[REDACTED]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), "[REDACTED]"),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}"), "Bearer [REDACTED]"),
    (re.compile(_LABEL + r"([\"'])(?:(?!\3).)+\3"), r"\1\2\3[REDACTED]\3"),
    (re.compile(_LABEL + r"(?![\"'])\S+"), r"\1\2[REDACTED]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED]"),
    (re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:[^\s@]+@"), "[REDACTED-URL]@"),
)


def redact(text: str) -> str:
    for pattern, repl in _PATTERNS:
        text = pattern.sub(repl, text)
    return text


def redact_value(value: Any) -> Any:
    """Redacts every string inside a JSON-like value. Never edit serialised JSON: it can break it."""
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {
            k: "[REDACTED]" if isinstance(v, str) and _SECRET_FIELD.search(str(k)) else redact_value(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact_value(v) for v in value]
    return value

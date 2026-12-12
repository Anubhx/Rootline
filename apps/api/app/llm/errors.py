from __future__ import annotations

from typing import Literal

Kind = Literal["rate_limit_minute", "rate_limit_day", "auth", "server", "other"]


class LLMError(Exception):
    def __init__(self, kind: Kind, message: str = "", retry_after: float | None = None) -> None:
        super().__init__(f"{kind}: {message}" if message else kind)
        self.kind = kind
        self.retry_after = retry_after


class BadOutput(Exception):
    """The model answered, but not with something that fits the schema."""


class BudgetExceeded(Exception):
    """The run has used all of its LLM calls (hard rule 6: at most 8)."""


class ReplayMiss(Exception):
    """Replay mode was asked for an answer that was never recorded."""


class ConfigError(Exception):
    pass

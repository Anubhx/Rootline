"""Gemini router: cache, budget, backoff, per-(project, model) quota, key failover.

Quota belongs to the Google *project*, not the key. A spare key from the same project adds
nothing, so keys are used only to survive a revoked or broken key. A daily limit on the
reasoning model drops the call to the fast model and labels the result as degraded.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ValidationError

from app.llm.cache import Cache, cache_key
from app.llm.client import LLMClient
from app.llm.errors import BadOutput, BudgetExceeded, ConfigError, LLMError, ReplayMiss

T = TypeVar("T", bound=BaseModel)
Role = Literal["fast", "reason"]
DAY = 24 * 3600.0
MAX_CALLS = 8


@dataclass(frozen=True)
class ModelNames:
    fast: str
    reason: str
    embed: str

    @staticmethod
    def from_env() -> ModelNames:
        names = {
            k: os.environ.get(v, "")
            for k, v in (
                ("fast", "GEMINI_MODEL_FAST"),
                ("reason", "GEMINI_MODEL_REASON"),
                ("embed", "GEMINI_EMBED_MODEL"),
            )
        }
        missing = [k for k, v in names.items() if not v]
        if missing:
            raise ConfigError(f"set GEMINI_MODEL_FAST, GEMINI_MODEL_REASON and GEMINI_EMBED_MODEL ({missing} missing)")
        return ModelNames(**names)


@dataclass(frozen=True)
class KeyConfig:
    project: str
    key: str = field(repr=False)


class AuditCall(BaseModel):
    seq: int
    role: str
    model: str
    cached: bool
    degraded: bool
    outcome: str


@dataclass
class LLMResult(Generic[T]):
    parsed: T
    model: str
    cached: bool
    degraded: bool = False
    fallback_from: str | None = None


class LLMRouter:
    def __init__(
        self,
        client: LLMClient,
        models: ModelNames,
        keys: list[KeyConfig],
        *,
        cache: Cache,
        mode: Literal["live", "replay"] = "live",
        budget: int = MAX_CALLS,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], float] = time.time,
    ) -> None:
        self.client = client
        self.models = models
        self.keys = keys
        self.cache = cache
        self.mode = mode
        self.budget = budget
        self._sleep = sleep
        self._now = now
        self.calls_used = 0
        self.audit: list[AuditCall] = []
        self._exhausted: dict[tuple[str, str], float] = {}
        self._revoked: set[str] = set()

    def __repr__(self) -> str:
        return f"LLMRouter(mode={self.mode!r}, calls_used={self.calls_used}, budget={self.budget})"

    # ---- public ---------------------------------------------------------------------
    def generate(self, role: Role, prompt: str, schema_model: type[T]) -> LLMResult[T]:
        self._spend()
        schema = schema_model.model_json_schema()
        primary = self.models.reason if role == "reason" else self.models.fast
        candidates = [primary] + ([self.models.fast] if role == "reason" and self.models.fast != primary else [])

        for model in candidates:
            hit = self.cache.get(cache_key(model, prompt, schema))
            if hit is not None:
                return self._finish(role, model, primary, True, schema_model, hit)
        if self.mode == "replay":
            raise ReplayMiss(f"no recorded answer for this {role} call")

        for model in candidates:
            raw = self._call_model(model, prompt, schema)
            if raw is None:
                continue
            try:
                result = self._finish(role, model, primary, False, schema_model, raw)
            except BadOutput:
                self._spend()  # the repair attempt is a real call and is counted
                repair = (
                    prompt
                    + "\n\nYour previous reply was not valid JSON for the required schema. Reply with valid JSON only."
                )
                raw = self._call_model(model, repair, schema)
                if raw is None:
                    raise
                result = self._finish(role, model, primary, False, schema_model, raw)
            self.cache.set(cache_key(model, prompt, schema), model, raw)
            return result
        raise LLMError("rate_limit_day", "every model is out of quota for today")

    # ---- internals ------------------------------------------------------------------
    def _spend(self) -> None:
        if self.calls_used >= self.budget:
            raise BudgetExceeded(f"run budget of {self.budget} LLM calls is used up")
        self.calls_used += 1

    def _finish(
        self, role: str, model: str, primary: str, cached: bool, schema_model: type[T], raw: str
    ) -> LLMResult[T]:
        degraded = model != primary
        try:
            parsed = schema_model.model_validate_json(raw)
        except ValidationError as exc:
            self._log(role, model, cached, degraded, "bad_output")
            raise BadOutput(str(exc)[:200]) from None
        self._log(role, model, cached, degraded, "cache_hit" if cached else "ok")
        return LLMResult(parsed, model, cached, degraded, primary if degraded else None)

    def _log(self, role: str, model: str, cached: bool, degraded: bool, outcome: str) -> None:
        self.audit.append(
            AuditCall(
                seq=len(self.audit) + 1, role=role, model=model, cached=cached, degraded=degraded, outcome=outcome
            )
        )

    def _pick_key(self, model: str) -> KeyConfig | None:
        for k in self.keys:
            if k.key in self._revoked:
                continue
            if self._exhausted.get((k.project, model), 0) > self._now():
                continue
            return k
        return None

    def _call_model(self, model: str, prompt: str, schema: dict) -> str | None:
        """One model, with backoff and key failover. None means 'quota gone, try the next model'."""
        slept_for_minute = False
        retried_server = False
        while True:
            key = self._pick_key(model)
            if key is None:
                if all(k.key in self._revoked for k in self.keys):
                    raise LLMError("auth", "no working API key")
                return None
            try:
                return self.client.generate(model=model, prompt=prompt, schema=schema, api_key=key.key)
            except LLMError as exc:
                if exc.kind == "rate_limit_day":
                    self._exhausted[(key.project, model)] = self._now() + DAY
                elif exc.kind == "rate_limit_minute" and not slept_for_minute:
                    slept_for_minute = True
                    self._sleep(exc.retry_after or 60.0)
                elif exc.kind == "auth":
                    self._revoked.add(key.key)
                elif exc.kind == "server" and not retried_server:
                    retried_server = True
                    self._sleep(2.0)
                else:
                    raise

"""Test doubles for the LLM layer. These are scripted stand-ins, not recordings of Gemini."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from app.llm.errors import LLMError


class ScriptedClient:
    """Returns whatever `handler(stage, prompt)` gives, where stage is the schema title."""

    def __init__(self, handler: Callable[[str, str], Any]) -> None:
        self.handler = handler
        self.calls: list[dict[str, str]] = []

    def generate(self, *, model: str, prompt: str, schema: dict[str, Any], api_key: str) -> str:
        stage = schema.get("title", "?")
        self.calls.append({"model": model, "stage": stage, "key": api_key, "prompt": prompt})
        out = self.handler(stage, prompt)
        if isinstance(out, Exception):
            raise out
        return out if isinstance(out, str) else json.dumps(out)


class Sequence:
    """Plays a fixed list of outcomes, one per call; exceptions are raised."""

    def __init__(self, *outcomes: Any) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []

    def generate(self, *, model: str, prompt: str, schema: dict[str, Any], api_key: str) -> str:
        self.calls.append({"model": model, "key": api_key})
        out = self.outcomes.pop(0)
        if isinstance(out, LLMError):
            raise out
        return out if isinstance(out, str) else json.dumps(out)


class Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0
        self.slept: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds

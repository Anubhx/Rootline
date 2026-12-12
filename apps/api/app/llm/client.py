"""The thin layer over the Gemini SDK. Everything else talks to the LLMClient protocol."""

from __future__ import annotations

import re
from typing import Any, Protocol

from app.llm.errors import LLMError


class LLMClient(Protocol):
    def generate(self, *, model: str, prompt: str, schema: dict[str, Any], api_key: str) -> str: ...


_DAILY = re.compile(r"per\s*day|perday|daily|requests_per_day", re.IGNORECASE)
_RETRY = re.compile(r"(?:retry in|retrydelay\D{0,4})\s*(\d+(?:\.\d+)?)\s*s", re.IGNORECASE)


def map_gemini_error(code: int | None, message: str) -> LLMError:
    if code == 429:
        if _DAILY.search(message):
            return LLMError("rate_limit_day", message)
        m = _RETRY.search(message)
        return LLMError("rate_limit_minute", message, float(m.group(1)) if m else 60.0)
    if code in (401, 403):
        return LLMError("auth", message)
    if code is not None and code >= 500:
        return LLMError("server", message)
    return LLMError("other", message)


class GeminiClient:
    """Calls Gemini with a JSON schema. Not exercised by the tests: they never touch the network."""

    def generate(self, *, model: str, prompt: str, schema: dict[str, Any], api_key: str) -> str:
        from google import genai
        from google.genai import errors, types

        try:
            client = genai.Client(api_key=api_key)
            resp = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_json_schema=schema,
                    temperature=0,
                ),
            )
        except errors.APIError as exc:
            raise map_gemini_error(getattr(exc, "code", None), str(exc)) from None
        text = resp.text
        if not text:
            raise LLMError("other", "empty response")
        return text

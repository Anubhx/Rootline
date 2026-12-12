"""Offline embedder: feature hashing of words into 768 dimensions.

This is lexical, not semantic: it captures shared vocabulary, not meaning. It exists so the
demo and the tests need no API and cost no quota. The Embedder protocol is where a Gemini
embedding model (GEMINI_EMBED_MODEL) plugs in; that path is not implemented or tested here.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

DIM = 768
_WORD = re.compile(r"[a-z0-9]+")
STOP = frozenset(
    "a an and are as at be by for from has have how in is it its of on or that the this to was we what when "
    "which with you your".split()
)


def tokens(text: str) -> list[str]:
    return [t for t in _WORD.findall(text.lower()) if t not in STOP and len(t) > 1]


class Embedder(Protocol):
    def embed(self, text: str) -> list[float]: ...


class HashEmbedder:
    def embed(self, text: str) -> list[float]:
        vec = [0.0] * DIM
        for t in tokens(text):
            h = hashlib.sha1(t.encode()).digest()
            idx = int.from_bytes(h[:4], "big") % DIM
            vec[idx] += 1.0 if h[4] % 2 == 0 else -1.0
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))

"""Change-point detection. Plain arithmetic: the model never does this."""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from app.domain import MetricPoint

# The first 12 minutes define "normal". A longer baseline gets contaminated by a slow
# change that starts early (a leak starting at minute 15 pushed the onset 4 minutes late
# with 30). The cost: a problem that begins inside the first 12 minutes of the lookback
# is invisible, which is acceptable for a 60 minute window ending at the alert.
BASELINE_POINTS = 12
MAD_MULTIPLIER = 6.0
MIN_RELATIVE_SHIFT = 0.25


def detect_onset(points: Sequence[MetricPoint]) -> MetricPoint | None:
    """First point of a sustained upward shift from the opening baseline.

    A shift needs to clear both a robust noise band (6 x MAD) and a 25% relative
    floor, and it must hold for two consecutive points, so a single spike is ignored.
    """
    if len(points) <= BASELINE_POINTS + 1:
        return None
    base = [p.value for p in points[:BASELINE_POINTS]]
    med = median(base)
    mad = median(abs(v - med) for v in base)
    threshold = max(MAD_MULTIPLIER * mad, MIN_RELATIVE_SHIFT * abs(med))
    tail = points[BASELINE_POINTS:]
    for i, p in enumerate(tail):
        if p.value - med > threshold:
            nxt = tail[i + 1] if i + 1 < len(tail) else None
            if nxt is None or nxt.value - med > threshold:
                return p
    return None

"""A small monotonic clock helper for animation timelines."""

import math


class AnimationClock:
    """Measure frame delta and cap long gaps after pauses."""

    def __init__(self, max_delta: float = 0.25) -> None:
        if not math.isfinite(max_delta) or max_delta <= 0:
            raise ValueError("max_delta must be finite and positive")
        self.max_delta = max_delta
        self.last_now: float | None = None

    def delta(self, now: float) -> float:
        """Return a bounded non-negative delta since the previous call."""
        if not math.isfinite(now):
            raise ValueError("now must be finite")
        if self.last_now is None:
            self.last_now = now
            return 0.0
        if now < self.last_now:
            raise ValueError("now must not move backwards")
        elapsed = now - self.last_now
        self.last_now = now
        return min(elapsed, self.max_delta)
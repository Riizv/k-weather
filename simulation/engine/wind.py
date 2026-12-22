"""Meteorological wind conversion helpers."""
import math
def wind_components(speed_ms: float, direction_deg: float) -> tuple[float, float]:
    """Return eastward u and northward v for meteorological direction."""
    if not math.isfinite(speed_ms) or speed_ms < 0:
        raise ValueError("speed_ms must be finite and non-negative")
    if not math.isfinite(direction_deg):
        raise ValueError("direction_deg must be finite")
    theta = math.radians(direction_deg)
    return -speed_ms * math.sin(theta), -speed_ms * math.cos(theta)
from __future__ import annotations

from dataclasses import dataclass

from .grid import Grid


@dataclass(frozen=True)
class MotionMatch:
    dx: int
    dy: int
    sad: float
    second_sad: float | None
    confidence: float | None


def _block_sad(
    previous: Grid,
    current: Grid,
    row: int,
    col: int,
    candidate_row: int,
    candidate_col: int,
    radius: int,
) -> float | None:
    total = 0.0
    count = 0

    for dr in range(-radius, radius + 1):
        for dc in range(-radius, radius + 1):
            old = previous.values[row + dr][col + dc]
            new = current.values[candidate_row + dr][candidate_col + dc]

            if old is None or new is None:
                return None

            total += abs(old - new)
            count += 1

    return total / count


def match_block(
    previous: Grid,
    current: Grid,
    row: int,
    col: int,
    *,
    block_radius: int = 1,
    search_radius: int = 2,
) -> MotionMatch | None:
    """Find (dx, dy) so previous(row, col) matches current(row+dy, col+dx)."""
    if previous.shape != current.shape:
        raise ValueError(
            "previous and current grids must have the same shape"
        )

    if block_radius < 0 or search_radius < 0:
        raise ValueError("radii must be non-negative")

    radius = block_radius
    if not (
        radius <= row < previous.nrows - radius
        and radius <= col < previous.ncols - radius
    ):
        return None

    candidates: list[tuple[float, int, int]] = []

    for dy in range(-search_radius, search_radius + 1):
        for dx in range(-search_radius, search_radius + 1):
            candidate_row = row + dy
            candidate_col = col + dx

            if not (
                radius <= candidate_row < current.nrows - radius
                and radius <= candidate_col < current.ncols - radius
            ):
                continue

            sad = _block_sad(
                previous,
                current,
                row,
                col,
                candidate_row,
                candidate_col,
                radius,
            )

            if sad is not None:
                candidates.append((sad, dx, dy))

    if not candidates:
        return None

    candidates.sort(key=lambda item: (item[0], item[2], item[1]))
    best_sad, best_dx, best_dy = candidates[0]
    second_sad = candidates[1][0] if len(candidates) > 1 else None

    if second_sad is None:
        confidence = None
    elif second_sad == best_sad:
        confidence = 0.0
    else:
        confidence = min(
            1.0,
            max(0.0, (second_sad - best_sad) / second_sad),
        )

    return MotionMatch(
        best_dx,
        best_dy,
        best_sad,
        second_sad,
        confidence,
    )
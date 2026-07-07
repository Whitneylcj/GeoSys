"""Interpolation algorithms for creating regular elevation grids."""

from __future__ import annotations

from math import atan2, pi

from .geometry import EPS
from .models import DataPoint


def idw_squared(points: list[DataPoint], x: float, y: float) -> float:
    """Distance-squared inverse weighting interpolation.

    If the query point coincides with an observed point, that observed z value
    is returned exactly.  Otherwise weights are w = 1 / d^2 and the interpolated
    value is sum(w*z) / sum(w).
    """

    numerator = 0.0
    denominator = 0.0
    for p in points:
        dx = x - p.x
        dy = y - p.y
        d2 = dx * dx + dy * dy
        if d2 < EPS * EPS:
            return p.z
        weight = 1.0 / d2
        numerator += weight * p.z
        denominator += weight
    if denominator == 0.0:
        raise ValueError("Cannot interpolate without input points")
    return numerator / denominator


def directional_weighted_average(
    points: list[DataPoint],
    x: float,
    y: float,
    num_sectors: int = 8,
) -> float:
    """Eight-sector directional weighted average interpolation.

    Points are grouped by atan2 angle around the query position.  Each non-empty
    sector first produces an IDW-squared estimate using only its own points; the
    final result is the arithmetic mean of all sector estimates.  This reduces
    directional bias when samples are unevenly distributed around the query.
    """

    if num_sectors <= 0:
        raise ValueError("num_sectors must be positive")
    for p in points:
        dx = x - p.x
        dy = y - p.y
        if dx * dx + dy * dy < EPS * EPS:
            return p.z

    sectors: list[list[DataPoint]] = [[] for _ in range(num_sectors)]
    for p in points:
        angle = atan2(p.y - y, p.x - x)
        normalized = (angle + pi) / (2.0 * pi)
        index = min(num_sectors - 1, int(normalized * num_sectors))
        sectors[index].append(p)

    estimates = [idw_squared(sector, x, y) for sector in sectors if sector]
    if not estimates:
        raise ValueError("Cannot interpolate without input points")
    return sum(estimates) / len(estimates)

"""Chaikin smoothing and conservative non-crossing fallback for contours."""

from __future__ import annotations

from .geometry import EPS, segments_intersect as _segments_intersect
from .models import ContourLine

Point = tuple[float, float]


def chaikin_smooth(polyline: list[Point], iterations: int = 2, closed: bool = False) -> list[Point]:
    """Smooth a polyline with Chaikin corner cutting.

    For open polylines the first and last points are preserved, preventing
    contour endpoints on the model boundary from shrinking inward.  For closed
    polylines, the algorithm wraps around and keeps the ring closed.
    """

    if iterations <= 0 or len(polyline) < 2:
        return list(polyline)
    pts = list(polyline)
    for _ in range(iterations):
        if len(pts) < 2:
            break
        new_pts: list[Point] = []
        pairs = len(pts) if closed else len(pts) - 1
        if not closed:
            new_pts.append(pts[0])
        for i in range(pairs):
            p = pts[i]
            q = pts[(i + 1) % len(pts)]
            q_point = (0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1])
            r_point = (0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1])
            new_pts.extend([q_point, r_point])
        if not closed:
            new_pts.append(pts[-1])
        pts = new_pts
    if closed and pts and pts[0] != pts[-1]:
        pts.append(pts[0])
    return pts


def segments_intersect(a: Point, b: Point, c: Point, d: Point, eps: float = EPS) -> bool:
    """Public wrapper for closed segment intersection."""

    return _segments_intersect(a, b, c, d, eps)


def _poly_segments(polyline: list[Point]) -> list[tuple[Point, Point]]:
    return [(polyline[i], polyline[i + 1]) for i in range(len(polyline) - 1)]


def _share_endpoint(a: Point, b: Point, c: Point, d: Point, eps: float = EPS) -> bool:
    for p in (a, b):
        for q in (c, d):
            if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 <= eps * eps:
                return True
    return False


def polyline_intersects_any(polyline: list[Point], other_polylines: list[list[Point]]) -> bool:
    """Return True when polyline crosses any other polyline.

    Shared endpoints are ignored because adjacent contour fragments or boundary
    touches should not force an unnecessary smoothing rollback.
    """

    for a, b in _poly_segments(polyline):
        for other in other_polylines:
            for c, d in _poly_segments(other):
                if _share_endpoint(a, b, c, d):
                    continue
                if segments_intersect(a, b, c, d):
                    return True
    return False


def _is_closed(polyline: list[Point]) -> bool:
    return len(polyline) > 2 and (polyline[0][0] - polyline[-1][0]) ** 2 + (polyline[0][1] - polyline[-1][1]) ** 2 <= EPS * EPS


def smooth_grid_contours_without_crossing(contours: list[ContourLine], iterations: int = 2) -> list[ContourLine]:
    """Smooth grid contours and roll back lines that would cause crossings.

    Each contour first attempts the requested number of Chaikin iterations.  If
    it intersects already accepted smoothed lines, it retries with one fewer
    iteration, then falls back to the original polyline.
    """

    accepted_points: list[list[Point]] = []
    result: list[ContourLine] = []
    for contour in contours:
        chosen = list(contour.points)
        for candidate_iterations in range(max(iterations, 0), -1, -1):
            candidate = chaikin_smooth(contour.points, candidate_iterations, _is_closed(contour.points))
            if not polyline_intersects_any(candidate, accepted_points):
                chosen = candidate
                break
        accepted_points.append(chosen)
        result.append(ContourLine(contour.id, contour.level, chosen, contour.source, smoothed=True))
    return result


def smooth_contours(contours: list[ContourLine], iterations: int = 2) -> list[ContourLine]:
    """Smooth contours without crossing checks, used for TIN contours."""

    return [
        ContourLine(c.id, c.level, chaikin_smooth(c.points, iterations, _is_closed(c.points)), c.source, smoothed=True)
        for c in contours
    ]

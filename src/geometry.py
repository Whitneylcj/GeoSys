"""Basic geometry utilities used by all core algorithms.

All functions operate in mathematical coordinates where y points upward.  The
renderer is the only layer that flips y for screen drawing.
"""

from __future__ import annotations

from math import hypot

EPS = 1e-7
SNAP_EPS = 1e-4

PointLike = tuple[float, float] | object


def as_xy(p: PointLike) -> tuple[float, float]:
    """Return (x, y) for tuples or objects that expose x and y attributes."""

    if isinstance(p, tuple) or isinstance(p, list):
        return float(p[0]), float(p[1])
    return float(getattr(p, "x")), float(getattr(p, "y"))


def distance(p: PointLike, q: PointLike) -> float:
    """Euclidean distance between two 2D points."""

    px, py = as_xy(p)
    qx, qy = as_xy(q)
    return hypot(px - qx, py - qy)


def cross(a: PointLike, b: PointLike, c: PointLike) -> float:
    """Signed area cross product of vectors AB and AC.

    Positive means c is to the left of directed segment a -> b, negative means
    to the right, and a value close to zero means collinear.
    """

    ax, ay = as_xy(a)
    bx, by = as_xy(b)
    cx, cy = as_xy(c)
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def orientation(a: PointLike, b: PointLike, c: PointLike, eps: float = EPS) -> int:
    """Return 1 for counter-clockwise, -1 for clockwise, and 0 for collinear."""

    val = cross(a, b, c)
    if val > eps:
        return 1
    if val < -eps:
        return -1
    return 0


def polygon_area(points: list[PointLike]) -> float:
    """Signed shoelace area of a polygon.

    Counter-clockwise rings have positive area.  Degenerate rings with fewer
    than three vertices have area 0.
    """

    if len(points) < 3:
        return 0.0
    total = 0.0
    for i, p in enumerate(points):
        x1, y1 = as_xy(p)
        x2, y2 = as_xy(points[(i + 1) % len(points)])
        total += x1 * y2 - x2 * y1
    return total / 2.0


def polyline_length(points: list[PointLike]) -> float:
    """Sum of Euclidean lengths of consecutive polyline segments."""

    return sum(distance(points[i], points[i + 1]) for i in range(len(points) - 1))


def point_on_segment(point: PointLike, a: PointLike, b: PointLike, eps: float = EPS) -> bool:
    """Return True if point lies on segment ab within a tolerance."""

    px, py = as_xy(point)
    ax, ay = as_xy(a)
    bx, by = as_xy(b)
    if abs(cross(a, b, point)) > eps:
        return False
    return min(ax, bx) - eps <= px <= max(ax, bx) + eps and min(ay, by) - eps <= py <= max(ay, by) + eps


def point_in_polygon(point: PointLike, polygon: list[PointLike]) -> bool:
    """Ray-casting point-in-polygon test.

    Boundary points are considered inside, which is convenient for GUI queries
    and topology validation.
    """

    if len(polygon) < 3:
        return False
    x, y = as_xy(point)
    inside = False
    j = len(polygon) - 1
    for i, p in enumerate(polygon):
        xi, yi = as_xy(p)
        xj, yj = as_xy(polygon[j])
        if point_on_segment((x, y), (xi, yi), (xj, yj)):
            return True
        if (yi > y) != (yj > y):
            x_intersect = (xj - xi) * (y - yi) / (yj - yi) + xi
            if x <= x_intersect + EPS:
                inside = not inside
        j = i
    return inside


def bbox_of_points(points: list[PointLike]) -> tuple[float, float, float, float]:
    """Return xmin, xmax, ymin, ymax for a non-empty point list."""

    xs = [as_xy(p)[0] for p in points]
    ys = [as_xy(p)[1] for p in points]
    return min(xs), max(xs), min(ys), max(ys)


def segments_intersect(a: PointLike, b: PointLike, c: PointLike, d: PointLike, eps: float = EPS) -> bool:
    """Return True if closed segments ab and cd intersect.

    The function handles proper crossings, endpoint touches, and collinear
    overlaps.  It is used both by tests and by smoothing fallback logic.
    """

    o1 = orientation(a, b, c, eps)
    o2 = orientation(a, b, d, eps)
    o3 = orientation(c, d, a, eps)
    o4 = orientation(c, d, b, eps)
    if o1 != o2 and o3 != o4:
        return True
    if o1 == 0 and point_on_segment(c, a, b, eps):
        return True
    if o2 == 0 and point_on_segment(d, a, b, eps):
        return True
    if o3 == 0 and point_on_segment(a, c, d, eps):
        return True
    if o4 == 0 and point_on_segment(b, c, d, eps):
        return True
    return False

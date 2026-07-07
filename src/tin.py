"""Convex hull and Bowyer-Watson Delaunay TIN construction."""

from __future__ import annotations

from math import isfinite

from .geometry import EPS, bbox_of_points, cross, distance, orientation
from .models import DataPoint, Triangle


def convex_hull(points: list[DataPoint]) -> list[DataPoint]:
    """Return the Andrew monotone-chain convex hull in counter-clockwise order.

    Duplicate local coordinates are ignored.  Collinear interior boundary points
    are removed, which gives the minimal hull polygon needed for area and TIN
    count checks.
    """

    unique = sorted({(p.x, p.y, p.id): p for p in points}.values(), key=lambda p: (p.x, p.y, p.id))
    if len(unique) <= 1:
        return unique

    lower: list[DataPoint] = []
    for p in unique:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= EPS:
            lower.pop()
        lower.append(p)

    upper: list[DataPoint] = []
    for p in reversed(unique):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= EPS:
            upper.pop()
        upper.append(p)

    return lower[:-1] + upper[:-1]


def _make_ccw(a: DataPoint, b: DataPoint, c: DataPoint, tri_id: int = 0) -> Triangle:
    if orientation(a, b, c) < 0:
        b, c = c, b
    return Triangle(tri_id, a, b, c)


def _super_triangle(points: list[DataPoint]) -> tuple[DataPoint, DataPoint, DataPoint]:
    xmin, xmax, ymin, ymax = bbox_of_points(points)
    width = xmax - xmin
    height = ymax - ymin
    delta = max(width, height) * 20.0 + 1.0
    cx = (xmin + xmax) / 2.0
    cy = (ymin + ymax) / 2.0
    return (
        DataPoint(-1, "__super_a__", 0.0, 0.0, 0.0, cx - 2 * delta, cy - delta),
        DataPoint(-2, "__super_b__", 0.0, 0.0, 0.0, cx, cy + 2 * delta),
        DataPoint(-3, "__super_c__", 0.0, 0.0, 0.0, cx + 2 * delta, cy - delta),
    )


def circumcircle_contains(triangle: Triangle, point: DataPoint, eps: float = EPS) -> bool:
    """Return True if point is inside or on a triangle circumcircle.

    The determinant formula assumes triangle vertices are counter-clockwise.  A
    non-positive determinant means the point is outside.  Nearly collinear
    triangles are treated as not containing the point to avoid unstable huge
    circumcircles.
    """

    ax = triangle.a.x - point.x
    ay = triangle.a.y - point.y
    bx = triangle.b.x - point.x
    by = triangle.b.y - point.y
    cx = triangle.c.x - point.x
    cy = triangle.c.y - point.y
    area2 = cross(triangle.a, triangle.b, triangle.c)
    if abs(area2) < eps:
        return False
    det = (
        (ax * ax + ay * ay) * (bx * cy - by * cx)
        - (bx * bx + by * by) * (ax * cy - ay * cx)
        + (cx * cx + cy * cy) * (ax * by - ay * bx)
    )
    if area2 < 0:
        det = -det
    return det > -eps


def _edge_key(a: DataPoint, b: DataPoint) -> tuple[int, int]:
    return tuple(sorted((a.id, b.id)))


def bowyer_watson(points: list[DataPoint]) -> list[Triangle]:
    """Build a Delaunay TIN with the Bowyer-Watson incremental algorithm.

    The algorithm inserts samples one at a time, removes triangles whose
    circumcircles contain the new point, and retriangulates the cavity boundary.
    Super-triangle vertices are deleted at the end.
    """

    if len(points) < 3:
        return []
    super_a, super_b, super_c = _super_triangle(points)
    triangles: list[Triangle] = [_make_ccw(super_a, super_b, super_c)]

    for p in sorted(points, key=lambda item: (item.x, item.y, item.id)):
        bad = [tri for tri in triangles if circumcircle_contains(tri, p)]
        edge_counts: dict[tuple[int, int], int] = {}
        edge_vertices: dict[tuple[int, int], tuple[DataPoint, DataPoint]] = {}
        for tri in bad:
            for a, b in tri.edges():
                key = _edge_key(a, b)
                edge_counts[key] = edge_counts.get(key, 0) + 1
                edge_vertices[key] = (a, b)
        bad_ids = {id(tri) for tri in bad}
        triangles = [tri for tri in triangles if id(tri) not in bad_ids]
        boundary_edges = [edge_vertices[key] for key, count in edge_counts.items() if count == 1]
        for a, b in boundary_edges:
            if abs(cross(a, b, p)) > EPS:
                triangles.append(_make_ccw(a, b, p))

    result = [
        tri
        for tri in triangles
        if tri.a.id >= 0 and tri.b.id >= 0 and tri.c.id >= 0 and abs(cross(tri.a, tri.b, tri.c)) > EPS
    ]
    for idx, tri in enumerate(result, start=1):
        tri.id = idx
    build_triangle_adjacency(result)
    return result


def build_triangle_adjacency(triangles: list[Triangle]) -> None:
    """Fill each triangle's neighbor list by matching shared undirected edges."""

    edge_to_tri: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for tri_index, tri in enumerate(triangles):
        for edge_index, (a, b) in enumerate(tri.edges()):
            edge_to_tri.setdefault(_edge_key(a, b), []).append((tri_index, edge_index))

    for tri in triangles:
        tri.neighbors = [None, None, None]
    for owners in edge_to_tri.values():
        if len(owners) == 2:
            (tri_a, edge_a), (tri_b, edge_b) = owners
            triangles[tri_a].neighbors[edge_a] = triangles[tri_b].id
            triangles[tri_b].neighbors[edge_b] = triangles[tri_a].id


def tin_quality_sample(triangles: list[Triangle], points: list[DataPoint], limit: int = 25) -> bool:
    """Return True if a sample of triangles has no strict circumcircle violation."""

    checked = 0
    for tri in triangles:
        for p in points:
            if p.id in {tri.a.id, tri.b.id, tri.c.id}:
                continue
            if circumcircle_contains(tri, p, eps=-EPS):
                return False
        checked += 1
        if checked >= limit:
            break
    return isfinite(sum(distance(tri.a, tri.b) for tri in triangles[:1]))

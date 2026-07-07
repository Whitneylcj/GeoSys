"""Contour generation for regular grids and TIN triangles."""

from __future__ import annotations

from math import ceil, floor, isfinite

from .geometry import EPS
from .models import ContourLine, GridModel, GridNode, Triangle

Point = tuple[float, float]
Segment = tuple[Point, Point]


def contour_levels(z_min: float, z_max: float, interval: float) -> list[float]:
    """Create contour levels inside the data z range for a positive interval."""

    if interval <= 0:
        raise ValueError("Contour interval must be positive")
    start = ceil(z_min / interval) * interval
    end = floor(z_max / interval) * interval
    levels: list[float] = []
    value = start
    while value <= end + EPS:
        if z_min - EPS <= value <= z_max + EPS:
            levels.append(float(value))
        value += interval
    return levels


def _interp_edge(n1: GridNode, n2: GridNode, level: float) -> Point:
    if abs(n2.z - n1.z) < EPS:
        return (n1.x, n1.y)
    t = (level - n1.z) / (n2.z - n1.z)
    t = max(0.0, min(1.0, t))
    return (n1.x + t * (n2.x - n1.x), n1.y + t * (n2.y - n1.y))


def _unique_points(points: list[Point]) -> list[Point]:
    unique: list[Point] = []
    for p in points:
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > EPS * EPS for q in unique):
            unique.append(p)
    return unique


def _cell_segments(nodes: tuple[GridNode, GridNode, GridNode, GridNode], level: float) -> list[Segment]:
    bl, br, tr, tl = nodes
    corners = [bl, br, tr, tl]
    above = [node.z >= level for node in corners]
    code = sum((1 << idx) for idx, flag in enumerate(above) if flag)
    if code == 0 or code == 15:
        return []
    edges = [
        (0, bl, br),
        (1, br, tr),
        (2, tr, tl),
        (3, tl, bl),
    ]
    edge_points: dict[int, Point] = {}
    for edge_id, n1, n2 in edges:
        if (n1.z >= level) != (n2.z >= level):
            edge_points[edge_id] = _interp_edge(n1, n2, level)
    if len(edge_points) == 2:
        pts = list(edge_points.values())
        return [(pts[0], pts[1])]
    if len(edge_points) == 4:
        zc = (bl.z + br.z + tr.z + tl.z) / 4.0
        if zc >= level:
            pairs = [(3, 0), (1, 2)]
        else:
            pairs = [(0, 1), (2, 3)]
        return [(edge_points[a], edge_points[b]) for a, b in pairs]
    pts = _unique_points(list(edge_points.values()))
    if len(pts) == 2:
        return [(pts[0], pts[1])]
    return []


def stitch_segments(segments: list[Segment], snap_eps: float = 1e-5) -> list[list[Point]]:
    """Connect small contour segments into longer open or closed polylines.

    Endpoints are quantized by snap_eps and treated as the same graph node when
    their quantized keys match.  The traversal starts from unvisited segments and
    greedily extends both ends until no unused neighbor remains.
    """

    if not segments:
        return []

    def key(p: Point) -> tuple[int, int]:
        return (round(p[0] / snap_eps), round(p[1] / snap_eps))

    adjacency: dict[tuple[int, int], list[int]] = {}
    for idx, (a, b) in enumerate(segments):
        adjacency.setdefault(key(a), []).append(idx)
        adjacency.setdefault(key(b), []).append(idx)

    visited: set[int] = set()
    polylines: list[list[Point]] = []

    def extend(poly: list[Point], forward: bool) -> None:
        while True:
            endpoint = poly[-1] if forward else poly[0]
            candidates = adjacency.get(key(endpoint), [])
            next_seg = next((seg_id for seg_id in candidates if seg_id not in visited), None)
            if next_seg is None:
                return
            visited.add(next_seg)
            a, b = segments[next_seg]
            if key(a) == key(endpoint):
                other = b
            else:
                other = a
            if forward:
                poly.append(other)
            else:
                poly.insert(0, other)

    for idx, segment in enumerate(segments):
        if idx in visited:
            continue
        visited.add(idx)
        polyline = [segment[0], segment[1]]
        extend(polyline, True)
        extend(polyline, False)
        if len(polyline) >= 2:
            polylines.append(polyline)
    return polylines


def generate_grid_contours(grid: GridModel, interval: float) -> list[ContourLine]:
    """Generate stitched contour polylines with Marching Squares."""

    z_min, z_max = grid.z_range()
    levels = contour_levels(z_min, z_max, interval)
    contours: list[ContourLine] = []
    contour_id = 1
    for level in levels:
        segments: list[Segment] = []
        for j in range(grid.ny):
            for i in range(grid.nx):
                bl = grid.nodes[j][i]
                br = grid.nodes[j][i + 1]
                tr = grid.nodes[j + 1][i + 1]
                tl = grid.nodes[j + 1][i]
                segments.extend(_cell_segments((bl, br, tr, tl), level))
        for polyline in stitch_segments(segments):
            if len(polyline) >= 2 and all(isfinite(x) and isfinite(y) for x, y in polyline):
                contours.append(ContourLine(contour_id, level, polyline, "grid"))
                contour_id += 1
    return contours


def _interp_triangle_edge(a, b, level: float) -> Point:
    if abs(b.z - a.z) < EPS:
        return (a.x, a.y)
    t = (level - a.z) / (b.z - a.z)
    t = max(0.0, min(1.0, t))
    return (a.x + t * (b.x - a.x), a.y + t * (b.y - a.y))


def generate_tin_contours(triangles: list[Triangle], interval: float) -> list[ContourLine]:
    """Generate stitched contour polylines by cutting every TIN triangle."""

    if not triangles:
        return []
    z_values = [p.z for tri in triangles for p in tri.vertices()]
    levels = contour_levels(min(z_values), max(z_values), interval)
    contours: list[ContourLine] = []
    contour_id = 1
    for level in levels:
        segments: list[Segment] = []
        for tri in triangles:
            points: list[Point] = []
            for a, b in tri.edges():
                if (a.z >= level) != (b.z >= level):
                    points.append(_interp_triangle_edge(a, b, level))
            points = _unique_points(points)
            if len(points) == 2:
                segments.append((points[0], points[1]))
        for polyline in stitch_segments(segments):
            if len(polyline) >= 2 and all(isfinite(x) and isfinite(y) for x, y in polyline):
                contours.append(ContourLine(contour_id, level, polyline, "tin"))
                contour_id += 1
    return contours

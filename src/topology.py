"""Topology construction from contour and auxiliary line segments.

The module explicitly implements segment intersection, splitting, snapping,
Arc creation, half-edge face tracing, and polygon attribute calculation.  It is
written to be easy to explain in a paper report rather than to hide the logic in
GIS library calls.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import atan2, hypot

from .geometry import EPS, SNAP_EPS, bbox_of_points, point_in_polygon, polygon_area, polyline_length
from .models import Arc, ContourLine, MidPoint, PolygonFace, TopoNode, TopologyModel

Point = tuple[float, float]


@dataclass
class SegmentRecord:
    """Original geometric segment with source metadata before topology split."""

    start: Point
    end: Point
    source_type: str
    level: float | None = None


def _cross_vec(a: Point, b: Point) -> float:
    return a[0] * b[1] - a[1] * b[0]


def _sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def _segment_intersection(a: Point, b: Point, c: Point, d: Point) -> tuple[Point, float, float] | None:
    """Return intersection point and parameters on ab and cd, if present.

    For collinear overlaps this function returns shared endpoints only.  That is
    sufficient for this assignment because the auxiliary lines are intentionally
    distinct, and contour overlaps are rare numerical coincidences.
    """

    r = _sub(b, a)
    s = _sub(d, c)
    denom = _cross_vec(r, s)
    qp = _sub(c, a)
    if abs(denom) < EPS:
        if abs(_cross_vec(qp, r)) > EPS:
            return None
        candidates: list[tuple[Point, float, float]] = []
        rr = r[0] * r[0] + r[1] * r[1]
        ss = s[0] * s[0] + s[1] * s[1]
        for p in (a, b):
            if _point_on_segment(p, c, d):
                t = 0.0 if p == a else 1.0
                u = 0.0 if ss < EPS else ((p[0] - c[0]) * s[0] + (p[1] - c[1]) * s[1]) / ss
                candidates.append((p, t, u))
        for p in (c, d):
            if _point_on_segment(p, a, b):
                t = 0.0 if rr < EPS else ((p[0] - a[0]) * r[0] + (p[1] - a[1]) * r[1]) / rr
                u = 0.0 if p == c else 1.0
                candidates.append((p, t, u))
        return candidates[0] if candidates else None

    t = _cross_vec(qp, s) / denom
    u = _cross_vec(qp, r) / denom
    if -EPS <= t <= 1.0 + EPS and -EPS <= u <= 1.0 + EPS:
        t = max(0.0, min(1.0, t))
        u = max(0.0, min(1.0, u))
        return ((a[0] + t * r[0], a[1] + t * r[1]), t, u)
    return None


def _point_on_segment(p: Point, a: Point, b: Point) -> bool:
    return (
        abs(_cross_vec(_sub(b, a), _sub(p, a))) <= EPS
        and min(a[0], b[0]) - EPS <= p[0] <= max(a[0], b[0]) + EPS
        and min(a[1], b[1]) - EPS <= p[1] <= max(a[1], b[1]) + EPS
    )


def snap_point(point: Point, snap_eps: float = SNAP_EPS) -> tuple[int, int]:
    """Return the hash key used to merge near-identical topology nodes."""

    return (round(point[0] / snap_eps), round(point[1] / snap_eps))


def contours_to_segments(contours: list[ContourLine]) -> list[SegmentRecord]:
    """Convert contour polylines to source-tagged segment records."""

    records: list[SegmentRecord] = []
    for contour in contours:
        for i in range(len(contour.points) - 1):
            a = contour.points[i]
            b = contour.points[i + 1]
            if hypot(a[0] - b[0], a[1] - b[1]) > EPS:
                records.append(SegmentRecord(a, b, "contour", contour.level))
    return records


def auxiliary_segments_for_bbox(bbox: tuple[float, float, float, float]) -> list[SegmentRecord]:
    """Create rectangle, center split lines, and two diagonals for topology."""

    xmin, xmax, ymin, ymax = bbox
    xmid = (xmin + xmax) / 2.0
    ymid = (ymin + ymax) / 2.0
    return [
        SegmentRecord((xmin, ymin), (xmax, ymin), "rectangle"),
        SegmentRecord((xmax, ymin), (xmax, ymax), "rectangle"),
        SegmentRecord((xmax, ymax), (xmin, ymax), "rectangle"),
        SegmentRecord((xmin, ymax), (xmin, ymin), "rectangle"),
        SegmentRecord((xmid, ymin), (xmid, ymax), "split_x"),
        SegmentRecord((xmin, ymid), (xmax, ymid), "split_y"),
        SegmentRecord((xmin, ymin), (xmax, ymax), "diagonal1"),
        SegmentRecord((xmin, ymax), (xmax, ymin), "diagonal2"),
    ]


def debug_segments_for_bbox(bbox: tuple[float, float, float, float]) -> list[SegmentRecord]:
    """Return only the auxiliary line set used by the required debug test."""

    return auxiliary_segments_for_bbox(bbox)


def build_topology_from_contours(
    contours: list[ContourLine],
    bbox: tuple[float, float, float, float],
    origin_X: float = 0.0,
    origin_Y: float = 0.0,
    snap_eps: float = SNAP_EPS,
) -> TopologyModel:
    """Build topology from grid contours plus the required auxiliary line set."""

    return build_topology(contours_to_segments(contours) + auxiliary_segments_for_bbox(bbox), bbox, origin_X, origin_Y, snap_eps)


def build_topology(
    segments: list[SegmentRecord],
    bbox: tuple[float, float, float, float],
    origin_X: float = 0.0,
    origin_Y: float = 0.0,
    snap_eps: float = SNAP_EPS,
) -> TopologyModel:
    """Build nodes, arcs, midpoints, polygons, and arc left/right references."""

    split_points: list[list[tuple[float, Point]]] = [[(0.0, seg.start), (1.0, seg.end)] for seg in segments]

    for i in range(len(segments)):
        for j in range(i + 1, len(segments)):
            hit = _segment_intersection(segments[i].start, segments[i].end, segments[j].start, segments[j].end)
            if hit is None:
                continue
            point, ti, tj = hit
            split_points[i].append((ti, point))
            split_points[j].append((tj, point))

    node_key_to_id: dict[tuple[int, int], int] = {}
    node_accum: dict[int, list[float]] = {}
    edge_candidates: list[tuple[int, int, str, float | None, Point, Point]] = []

    def get_node_id(point: Point) -> int:
        key = snap_point(point, snap_eps)
        node_id = node_key_to_id.get(key)
        if node_id is None:
            node_id = len(node_key_to_id) + 1
            node_key_to_id[key] = node_id
            node_accum[node_id] = [point[0], point[1], 1.0]
        else:
            node_accum[node_id][0] += point[0]
            node_accum[node_id][1] += point[1]
            node_accum[node_id][2] += 1.0
        return node_id

    for seg, points_on_seg in zip(segments, split_points):
        points_on_seg.sort(key=lambda item: item[0])
        cleaned: list[tuple[float, Point]] = []
        for t, point in points_on_seg:
            if not cleaned or hypot(point[0] - cleaned[-1][1][0], point[1] - cleaned[-1][1][1]) > snap_eps:
                cleaned.append((t, point))
        for (_, a), (_, b) in zip(cleaned, cleaned[1:]):
            if hypot(a[0] - b[0], a[1] - b[1]) <= EPS:
                continue
            start_id = get_node_id(a)
            end_id = get_node_id(b)
            if start_id != end_id:
                edge_candidates.append((start_id, end_id, seg.source_type, seg.level, a, b))

    nodes = [
        TopoNode(node_id=node_id, x=values[0] / values[2], y=values[1] / values[2])
        for node_id, values in sorted(node_accum.items())
    ]
    node_lookup = {node.node_id: node for node in nodes}

    arcs: list[Arc] = []
    midpoints: list[MidPoint] = []
    seen_edges: set[tuple[int, int]] = set()
    for start_id, end_id, source_type, level, a, b in edge_candidates:
        key = tuple(sorted((start_id, end_id)))
        if key in seen_edges:
            continue
        seen_edges.add(key)
        arc_id = len(arcs) + 1
        start = node_lookup[start_id]
        end = node_lookup[end_id]
        length = hypot(start.x - end.x, start.y - end.y)
        midpoint = MidPoint(len(midpoints) + 1, (start.x + end.x) / 2.0, (start.y + end.y) / 2.0, arc_id, 1)
        midpoints.append(midpoint)
        arcs.append(Arc(arc_id, start_id, end_id, [midpoint.midpoint_id], length, source_type, level))
        start.incident_arc_ids.append(arc_id)
        end.incident_arc_ids.append(arc_id)

    polygons = _trace_polygons(nodes, arcs, bbox)
    _attach_nested_holes(polygons, nodes)
    _assign_arc_sides(arcs, polygons)
    _assign_colors(polygons)
    return TopologyModel(nodes, midpoints, arcs, polygons, bbox, origin_X, origin_Y)


def _trace_polygons(nodes: list[TopoNode], arcs: list[Arc], bbox: tuple[float, float, float, float]) -> list[PolygonFace]:
    node_lookup = {node.node_id: node for node in nodes}
    adjacency: dict[int, list[tuple[float, int, int, int]]] = {node.node_id: [] for node in nodes}
    for arc in arcs:
        start = node_lookup[arc.start_node_id]
        end = node_lookup[arc.end_node_id]
        angle_forward = atan2(end.y - start.y, end.x - start.x)
        angle_backward = atan2(start.y - end.y, start.x - end.x)
        adjacency[arc.start_node_id].append((angle_forward, arc.end_node_id, arc.arc_id, 1))
        adjacency[arc.end_node_id].append((angle_backward, arc.start_node_id, arc.arc_id, -1))
    for edges in adjacency.values():
        edges.sort(key=lambda item: item[0])

    visited: set[tuple[int, int, int]] = set()
    directed_to_polygon: dict[tuple[int, int], int] = {}
    polygons: list[PolygonFace] = []
    bbox_polygon = [(bbox[0], bbox[2]), (bbox[1], bbox[2]), (bbox[1], bbox[3]), (bbox[0], bbox[3])]
    seen_node_cycles: set[tuple[int, ...]] = set()

    for arc in arcs:
        starts = [(arc.start_node_id, arc.end_node_id, arc.arc_id, 1), (arc.end_node_id, arc.start_node_id, arc.arc_id, -1)]
        for start_u, start_v, start_arc_id, start_sign in starts:
            state = (start_u, start_v, start_arc_id)
            if state in visited:
                continue
            ring_nodes: list[int] = []
            ring_dirs: list[int] = []
            u, v, arc_id, sign = start_u, start_v, start_arc_id, start_sign
            closed = False
            for _ in range(max(8, len(arcs) * 4)):
                state = (u, v, arc_id)
                if state in visited:
                    break
                visited.add(state)
                ring_nodes.append(u)
                ring_dirs.append(sign * arc_id)
                edges = adjacency.get(v, [])
                reverse_index = next(
                    (idx for idx, (_, neighbor, candidate_arc_id, _) in enumerate(edges) if neighbor == u and candidate_arc_id == arc_id),
                    None,
                )
                if reverse_index is None or not edges:
                    break
                next_edge = edges[(reverse_index - 1) % len(edges)]
                _, next_v, next_arc_id, next_sign = next_edge
                u, v, arc_id, sign = v, next_v, next_arc_id, next_sign
                if u == start_u and v == start_v and arc_id == start_arc_id:
                    closed = True
                    break
            if not closed or len(ring_nodes) < 3:
                continue
            ring_points = [(node_lookup[node_id].x, node_lookup[node_id].y) for node_id in ring_nodes]
            area = polygon_area(ring_points)
            if area <= EPS:
                continue
            centroid = _centroid(ring_points)
            if not point_in_polygon(centroid, bbox_polygon):
                continue
            cycle_key = _canonical_cycle(ring_nodes)
            if cycle_key in seen_node_cycles:
                continue
            seen_node_cycles.add(cycle_key)
            arc_lookup = {arc.arc_id: arc for arc in arcs}
            perimeter = sum(arc_lookup[abs(arc_dir)].length for arc_dir in ring_dirs)
            polygon_id = len(polygons) + 1
            polygon = PolygonFace(polygon_id, ring_dirs, ring_nodes, area, perimeter)
            polygons.append(polygon)
            for arc_dir in ring_dirs:
                directed_to_polygon[(abs(arc_dir), 1 if arc_dir > 0 else -1)] = polygon_id

    for polygon in polygons:
        setattr(polygon, "_directed_to_polygon", directed_to_polygon)
    return polygons


def _assign_arc_sides(arcs: list[Arc], polygons: list[PolygonFace]) -> None:
    directed_map: dict[tuple[int, int], int] = {}
    for polygon in polygons:
        for arc_dir in polygon.boundary_arc_ids_with_direction:
            directed_map[(abs(arc_dir), 1 if arc_dir > 0 else -1)] = polygon.polygon_id
    for arc in arcs:
        arc.left_polygon_id = directed_map.get((arc.arc_id, 1))
        arc.right_polygon_id = directed_map.get((arc.arc_id, -1))


def _attach_nested_holes(polygons: list[PolygonFace], nodes: list[TopoNode]) -> None:
    """Attach disconnected inner rings as holes of their smallest container.

    Closed contour loops can form components that are not connected to the
    rectangle/split-line graph.  A simple half-edge ring trace then produces the
    inner loop as its own positive polygon, while the containing polygon still
    carries its full outer-ring area.  To avoid double-counting, the smallest
    containing polygon receives the inner loop as a clockwise hole: its area is
    reduced, its perimeter is increased, and the reversed child arc sequence is
    appended so arc left/right references can still be filled.
    """

    if len(polygons) < 2:
        return
    node_lookup = {node.node_id: node for node in nodes}
    raw_areas = {polygon.polygon_id: polygon.area for polygon in polygons}
    point_cache = {
        polygon.polygon_id: [(node_lookup[node_id].x, node_lookup[node_id].y) for node_id in polygon.nodes]
        for polygon in polygons
    }
    arc_sets = {
        polygon.polygon_id: {abs(arc_id) for arc_id in polygon.boundary_arc_ids_with_direction}
        for polygon in polygons
    }
    parent_of: dict[int, int] = {}
    for child in polygons:
        child_points = point_cache[child.polygon_id]
        representative = _centroid(child_points)
        candidates: list[PolygonFace] = []
        for parent in polygons:
            if parent.polygon_id == child.polygon_id:
                continue
            if raw_areas[parent.polygon_id] <= raw_areas[child.polygon_id] + EPS:
                continue
            if arc_sets[parent.polygon_id] & arc_sets[child.polygon_id]:
                continue
            if point_in_polygon(representative, point_cache[parent.polygon_id]):
                candidates.append(parent)
        if candidates:
            parent = min(candidates, key=lambda polygon: raw_areas[polygon.polygon_id])
            parent_of[child.polygon_id] = parent.polygon_id

    polygon_by_id = {polygon.polygon_id: polygon for polygon in polygons}
    for child_id, parent_id in parent_of.items():
        child = polygon_by_id[child_id]
        parent = polygon_by_id[parent_id]
        parent.area = max(0.0, parent.area - raw_areas[child_id])
        parent.perimeter += child.perimeter
        parent.boundary_arc_ids_with_direction.extend(
            -arc_id for arc_id in reversed(child.boundary_arc_ids_with_direction)
        )


def _centroid(points: list[Point]) -> Point:
    area = polygon_area(points)
    if abs(area) < EPS:
        return (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))
    cx = 0.0
    cy = 0.0
    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        factor = p[0] * q[1] - q[0] * p[1]
        cx += (p[0] + q[0]) * factor
        cy += (p[1] + q[1]) * factor
    return (cx / (6.0 * area), cy / (6.0 * area))


def _canonical_cycle(nodes: list[int]) -> tuple[int, ...]:
    if not nodes:
        return ()
    min_pos = min(range(len(nodes)), key=lambda idx: nodes[idx])
    rotated = nodes[min_pos:] + nodes[:min_pos]
    reversed_nodes = list(reversed(nodes))
    min_pos_rev = min(range(len(reversed_nodes)), key=lambda idx: reversed_nodes[idx])
    rotated_rev = reversed_nodes[min_pos_rev:] + reversed_nodes[:min_pos_rev]
    return tuple(min(rotated, rotated_rev))


def _assign_colors(polygons: list[PolygonFace]) -> None:
    palette = ["#d7ecff", "#ffe2ca", "#dff3d8", "#f2ddff", "#fff2b8", "#d9f4ef", "#fbd7df", "#e7e2d7"]
    for idx, polygon in enumerate(polygons):
        polygon.fill_color = palette[idx % len(palette)]


def polygon_points(topology: TopologyModel, polygon: PolygonFace) -> list[Point]:
    """Return polygon boundary coordinates from topology node ids."""

    lookup = {node.node_id: node for node in topology.nodes}
    return [(lookup[node_id].x, lookup[node_id].y) for node_id in polygon.nodes]


def find_polygon_at(topology: TopologyModel, point: Point) -> PolygonFace | None:
    """Return the smallest polygon that contains a query point."""

    matches = [
        polygon
        for polygon in topology.polygons
        if point_in_polygon(point, polygon_points(topology, polygon))
    ]
    if not matches:
        return None
    return min(matches, key=lambda polygon: polygon.area)


def topology_area_sum(topology: TopologyModel) -> float:
    """Convenience helper for tests and smoke output."""

    return sum(polygon.area for polygon in topology.polygons)

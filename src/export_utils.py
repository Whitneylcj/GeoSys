"""Text exports for topology tables."""

from __future__ import annotations

from pathlib import Path

from .models import TopologyModel


def export_topology_tables(topology: TopologyModel, output_dir: str | Path = "outputs/tables") -> dict[str, Path]:
    """Write nodes, midpoints, arcs, and polygons text tables.

    Original coordinates are recovered by adding the topology model's coordinate
    origin to local x and y values.
    """

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "nodes": output_dir / "nodes.txt",
        "midpoints": output_dir / "midpoints.txt",
        "arcs": output_dir / "arcs.txt",
        "polygons": output_dir / "polygons.txt",
    }

    with paths["nodes"].open("w", encoding="utf-8") as f:
        f.write("NodeID, X_local, Y_local, X_original, Y_original, IncidentArcIDs\n")
        for node in topology.nodes:
            f.write(
                f"{node.node_id}, {node.x:.6f}, {node.y:.6f}, "
                f"{topology.origin_X + node.x:.6f}, {topology.origin_Y + node.y:.6f}, "
                f"{'|'.join(map(str, sorted(node.incident_arc_ids)))}\n"
            )

    with paths["midpoints"].open("w", encoding="utf-8") as f:
        f.write("MidPointID, X_local, Y_local, X_original, Y_original, ArcID, Order\n")
        for midpoint in topology.midpoints:
            f.write(
                f"{midpoint.midpoint_id}, {midpoint.x:.6f}, {midpoint.y:.6f}, "
                f"{topology.origin_X + midpoint.x:.6f}, {topology.origin_Y + midpoint.y:.6f}, "
                f"{midpoint.arc_id}, {midpoint.order}\n"
            )

    with paths["arcs"].open("w", encoding="utf-8") as f:
        f.write("ArcID, StartNode, EndNode, LeftPolygon, RightPolygon, Length, SourceType, Level, MidPointIDs\n")
        for arc in topology.arcs:
            level = "" if arc.level is None else f"{arc.level:g}"
            f.write(
                f"{arc.arc_id}, {arc.start_node_id}, {arc.end_node_id}, "
                f"{arc.left_polygon_id or ''}, {arc.right_polygon_id or ''}, "
                f"{arc.length:.6f}, {arc.source_type}, {level}, "
                f"{'|'.join(map(str, arc.intermediate_points))}\n"
            )

    with paths["polygons"].open("w", encoding="utf-8") as f:
        f.write("PolygonID, Area, Perimeter, ArcSequence\n")
        for polygon in topology.polygons:
            sequence = "|".join(f"{arc_id:+d}" for arc_id in polygon.boundary_arc_ids_with_direction)
            f.write(f"{polygon.polygon_id}, {polygon.area:.6f}, {polygon.perimeter:.6f}, {sequence}\n")

    return paths

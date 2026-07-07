"""Export a reproducible polygon query schematic figure.

The real GUI shows polygon attributes through a tkinter messagebox after a
canvas click.  This script renders the same idea as a static PNG for reports.
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import ImageDraw, ImageFont

from src.contours import generate_grid_contours
from src.geometry import bbox_of_points
from src.grid import densify_grid, generate_grid
from src.models import load_points, point_origin
from src.renderer import ImageRenderer, draw_bbox, draw_points, draw_polygons, draw_topology_arcs, scene_bbox
from src.topology import build_topology_from_contours, polygon_points


def _centroid(points: list[tuple[float, float]]) -> tuple[float, float]:
    area2 = 0.0
    cx = 0.0
    cy = 0.0
    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        cross = p[0] * q[1] - q[0] * p[1]
        area2 += cross
        cx += (p[0] + q[0]) * cross
        cy += (p[1] + q[1]) * cross
    if abs(area2) < 1e-9:
        return (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))
    return (cx / (3.0 * area2), cy / (3.0 * area2))


def _wrap_arc_sequence(sequence: list[int], max_chars: int = 58) -> list[str]:
    text = "|".join(f"{arc_id:+d}" for arc_id in sequence)
    if len(text) <= max_chars:
        return [text]
    lines: list[str] = []
    current = ""
    for token in text.split("|"):
        candidate = token if not current else f"{current}|{token}"
        if len(candidate) > max_chars:
            lines.append(current)
            current = token
        else:
            current = candidate
        if len(lines) == 2:
            break
    if current and len(lines) < 3:
        lines.append(current)
    if len(lines) == 3 or len("|".join(lines)) < len(text):
        lines[-1] = f"{lines[-1]}|..."
    return lines


def main() -> None:
    points = load_points(ROOT / "data" / "raw_points.csv")
    origin_X, origin_Y = point_origin(points)
    bbox = bbox_of_points(points)
    grid = densify_grid(generate_grid(points, 30, 30, "idw"), 2, 2)
    contours = generate_grid_contours(grid, 50)
    topology = build_topology_from_contours(contours, bbox, origin_X, origin_Y)

    # Pick a readable interior face: not tiny, but with a boundary sequence that
    # still fits in a report-style query dialog.
    candidates = sorted(topology.polygons, key=lambda item: (len(item.boundary_arc_ids_with_direction), -item.area))
    polygon = next((p for p in candidates if p.area > 10000 and len(p.boundary_arc_ids_with_direction) <= 14), candidates[0])
    query_point = _centroid(polygon_points(topology, polygon))

    renderer = ImageRenderer(scene_bbox(points, bbox=bbox), width=1200, height=900)
    draw_polygons(renderer, topology, highlight=polygon.polygon_id)
    draw_topology_arcs(renderer, topology)
    draw_bbox(renderer, bbox)
    draw_points(renderer, points, names=False)
    renderer.circle(query_point, 8, "#6a1b9a", "#ffffff")

    draw = ImageDraw.Draw(renderer.image, "RGBA")
    try:
        font_title = ImageFont.truetype("Arial Unicode.ttf", 24)
        font_body = ImageFont.truetype("Arial Unicode.ttf", 19)
    except OSError:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()

    x0, y0, x1, y1 = 650, 230, 1135, 535
    draw.rounded_rectangle([x0 + 5, y0 + 5, x1 + 5, y1 + 5], radius=10, fill=(0, 0, 0, 55))
    draw.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=(255, 255, 255, 246), outline=(70, 70, 70, 255), width=2)
    draw.text((x0 + 22, y0 + 18), "Polygon Query", fill=(25, 25, 25), font=font_title)

    lines = [
        f"Polygon ID: {polygon.polygon_id}",
        f"Area: {polygon.area:.3f}",
        f"Perimeter: {polygon.perimeter:.3f}",
        "Boundary arcs:",
    ] + [f"  {line}" for line in _wrap_arc_sequence(polygon.boundary_arc_ids_with_direction)]

    for offset, line in enumerate(lines):
        draw.text((x0 + 22, y0 + 64 + offset * 32), line, fill=(20, 20, 20), font=font_body)

    output = ROOT / "outputs" / "figures" / "paper_fig_15_polygon_query_schematic.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    renderer.image.save(output)
    print(output)


if __name__ == "__main__":
    main()

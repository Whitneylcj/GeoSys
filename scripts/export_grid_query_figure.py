"""Export a reproducible grid-intersection query dialog figure.

The real GUI shows this information through a tkinter messagebox after the user
clicks one vertical and one horizontal grid line.  This script renders the same
state as a static PNG for paper reports.
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import ImageDraw, ImageFont

from src.geometry import bbox_of_points
from src.grid import generate_grid
from src.models import load_points
from src.renderer import ImageRenderer, draw_bbox, draw_grid, draw_points, scene_bbox


def main() -> None:
    points = load_points(ROOT / "data" / "raw_points.csv")
    bbox = bbox_of_points(points)
    grid = generate_grid(points, 20, 20, "idw")
    i = grid.nx // 2
    j = grid.ny // 2
    node = grid.node_at(i, j)

    renderer = ImageRenderer(scene_bbox(points, grid, bbox), width=1200, height=900)
    draw_grid(renderer, grid, nodes=True)
    draw_bbox(renderer, bbox)
    draw_points(renderer, points, names=False)

    vertical = [(grid.nodes[row][i].x, grid.nodes[row][i].y) for row in range(grid.ny + 1)]
    horizontal = [(grid.nodes[j][col].x, grid.nodes[j][col].y) for col in range(grid.nx + 1)]
    renderer.polyline(vertical, "#f57c00", 4)
    renderer.polyline(horizontal, "#2e7d32", 4)
    renderer.circle((node.x, node.y), 7, "#7b1fa2", "#ffffff")

    draw = ImageDraw.Draw(renderer.image, "RGBA")
    try:
        font_title = ImageFont.truetype("Arial Unicode.ttf", 24)
        font_body = ImageFont.truetype("Arial Unicode.ttf", 20)
    except OSError:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()

    x0, y0, x1, y1 = 650, 210, 1130, 470
    draw.rounded_rectangle([x0 + 5, y0 + 5, x1 + 5, y1 + 5], radius=10, fill=(0, 0, 0, 55))
    draw.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=(255, 255, 255, 245), outline=(70, 70, 70, 255), width=2)
    draw.text((x0 + 22, y0 + 18), "Grid Intersection Query", fill=(30, 30, 30), font=font_title)
    lines = [
        f"Grid index: ({node.i}, {node.j})",
        f"Local coordinate: ({node.x:.3f}, {node.y:.3f})",
        f"Original coordinate: ({node.X:.3f}, {node.Y:.3f})",
        f"Interpolated z: {node.z:.6f}",
        "Interpolation method: distance-squared IDW",
    ]
    for offset, line in enumerate(lines):
        draw.text((x0 + 22, y0 + 64 + offset * 34), line, fill=(20, 20, 20), font=font_body)

    output = ROOT / "outputs" / "figures" / "06_grid_query_dialog.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    renderer.image.save(output)
    print(output)


if __name__ == "__main__":
    main()

"""Run the default GIS workflow and export required figures and topology tables."""

from __future__ import annotations

from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.contours import generate_grid_contours, generate_tin_contours
from src.export_utils import export_topology_tables
from src.geometry import bbox_of_points, polygon_area
from src.grid import densify_grid, generate_grid
from src.models import load_points, point_origin
from src.renderer import render_scene
from src.smoothing import smooth_contours, smooth_grid_contours_without_crossing
from src.tin import bowyer_watson, convex_hull
from src.topology import build_topology_from_contours, topology_area_sum


def main() -> None:
    figures = ROOT / "outputs" / "figures"
    tables = ROOT / "outputs" / "tables"
    figures.mkdir(parents=True, exist_ok=True)
    tables.mkdir(parents=True, exist_ok=True)

    points = load_points(ROOT / "data" / "raw_points.csv")
    origin_X, origin_Y = point_origin(points)
    bbox = bbox_of_points(points)
    bbox_area = (bbox[1] - bbox[0]) * (bbox[3] - bbox[2])

    print("1. Loading data and rendering base point map")
    render_scene(figures / "01_points_bbox.png", points=points, bbox=bbox, names=True)

    print("2. Generating 30 x 30 IDW grid")
    grid_idw = generate_grid(points, 30, 30, "idw")
    render_scene(
        figures / "02_grid_idw.png",
        points=points,
        bbox=bbox,
        grid=grid_idw,
        grid_surface=True,
        grid_nodes=True,
        title="IDW grid model",
    )

    print("3. Generating directional grid screenshot")
    grid_directional = generate_grid(points, 30, 30, "directional")
    render_scene(
        figures / "03_grid_directional.png",
        points=points,
        bbox=bbox,
        grid=grid_directional,
        grid_surface=True,
        grid_nodes=True,
        title="Directional weighted grid model",
    )

    print("4. Densifying IDW grid to 60 x 60")
    dense_grid = densify_grid(grid_idw, 2, 2)
    render_scene(
        figures / "04_densified_grid.png",
        points=points,
        bbox=bbox,
        grid=dense_grid,
        grid_surface=True,
        title="Bilinear densified grid model",
    )

    print("5. Building convex hull and TIN")
    hull = convex_hull(points)
    triangles = bowyer_watson(points)
    render_scene(figures / "05_convex_hull.png", points=points, bbox=bbox, hull=hull, names=True)
    render_scene(figures / "06_tin.png", points=points, bbox=bbox, triangles=triangles)

    print("6. Generating polyline contours")
    grid_contours = generate_grid_contours(dense_grid, 50)
    tin_contours = generate_tin_contours(triangles, 50)
    render_scene(figures / "07_grid_contours_polyline.png", points=points, bbox=bbox, grid=dense_grid, contours=grid_contours)
    render_scene(figures / "08_tin_contours_polyline.png", points=points, bbox=bbox, triangles=triangles, contours=tin_contours)

    print("7. Smoothing contours")
    smooth_grid = smooth_grid_contours_without_crossing(grid_contours, 2)
    smooth_tin = smooth_contours(tin_contours, 2)
    render_scene(figures / "09_grid_contours_smooth.png", points=points, bbox=bbox, contours=smooth_grid)
    render_scene(figures / "10_tin_contours_smooth.png", points=points, bbox=bbox, triangles=triangles, contours=smooth_tin)

    print("8. Building topology and exporting tables")
    topology = build_topology_from_contours(grid_contours, bbox, origin_X, origin_Y)
    export_topology_tables(topology, tables)
    render_scene(figures / "11_topology_arcs.png", points=points, bbox=bbox, topology=topology)
    render_scene(figures / "12_polygon_fill.png", points=points, bbox=bbox, topology=topology, polygons=True)
    highlight = topology.polygons[0].polygon_id if topology.polygons else None
    render_scene(figures / "13_polygon_query.png", points=points, bbox=bbox, topology=topology, polygons=True, highlight_polygon=highlight)

    hull_area = polygon_area([(p.x, p.y) for p in hull])
    print(f"Loaded points: {len(points)}")
    print(f"Hull vertices: {len(hull)}, hull area: {hull_area:.2f}")
    print(f"TIN triangles: {len(triangles)}")
    print(f"Grid contours: {len(grid_contours)}, TIN contours: {len(tin_contours)}")
    print(f"Topology nodes/arcs/polygons: {len(topology.nodes)}/{len(topology.arcs)}/{len(topology.polygons)}")
    print(f"Topology area sum: {topology_area_sum(topology):.2f}; bbox area: {bbox_area:.2f}")
    shutil.copyfile(figures / "02_grid_idw.png", figures / "paper_fig_03_grid_idw.png")
    shutil.copyfile(figures / "03_grid_directional.png", figures / "paper_fig_04_grid_directional.png")
    shutil.copyfile(figures / "04_densified_grid.png", figures / "paper_fig_05_densified_grid.png")
    query_figure = figures / "06_grid_query_dialog.png"
    if query_figure.exists():
        shutil.copyfile(query_figure, figures / "paper_fig_06_grid_query_dialog.png")
    print(f"Figures saved to {figures}")
    print(f"Tables saved to {tables}")


if __name__ == "__main__":
    main()

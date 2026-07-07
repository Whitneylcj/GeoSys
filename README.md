# 北京大学《高级地理信息系统》课程作业

本仓库是北京大学《高级地理信息系统》课程的第一次作业源程序与成果材料。
程序用 Python 实现一个小型 GIS/空间数据结构制图系统：读取离散高程点，
将大数原始坐标转换为局部坐标，生成规则格网模型、TIN 模型、折线/光滑等值线、
拓扑结构、多边形填充结果，并输出拓扑关系表。

This repository contains the source code and generated result artifacts for a
Peking University Advanced Geographic Information Systems course assignment.
The implementation intentionally keeps the core spatial algorithms in readable
Python source so the relevant code can be cited in the printed homework report.

## GitHub Pages Result Site

成果页已整理为静态网页，可直接在线查看：

https://whitneylcj.github.io/GeoSys/

## Run Environment

- Python 3.10+
- `tkinter` for the GUI
- `Pillow` for PNG export
- `pytest` for tests

Install optional dependencies:

```bash
pip install -r requirements.txt
```

## Start the GUI

```bash
python main.py
```

The left panel contains grouped controls for data display, grid generation,
TIN generation, contours, topology, and output.  The right side is a
`tkinter.Canvas` drawing area.  All algorithms use local mathematical
coordinates; y is flipped only when drawing to the screen.

## One-Command Demo Export

```bash
python scripts/export_demo_outputs.py
```

This runs the default workflow:

1. Load the 43 teacher-provided elevation points.
2. Generate a 30 x 30 IDW grid.
3. Densify it to 60 x 60.
4. Generate convex hull and TIN.
5. Generate interval-50 grid and TIN contours.
6. Generate smoothed contours.
7. Build topology from grid contour polylines plus rectangle, split lines, and diagonals.
8. Export figures and topology tables.

## Smoke Test

```bash
python scripts/smoke_test.py
```

Expected key output:

```text
Loaded 43 points
BBox width ≈ 3850.55
BBox height ≈ 3268.65
z_min ≈ -542.920
z_max ≈ -10.696
```

The smoke test also saves:

```text
outputs/figures/01_points_bbox.png
```

## GUI Button Summary

- Data and display: load data, toggle original points, toggle point names, save image, clear layers.
- Grid model: set `nx`, `ny`, choose IDW or directional interpolation, generate grid, toggle grid and z labels, densify, restore original grid.
- TIN model: generate convex hull, generate TIN, toggle hull/TIN/triangle ids.
- Contours: set interval and smoothing iterations, generate grid/TIN contours, generate smoothed grid/TIN contours, toggle labels and smoothed display.
- Topology and output: build topology, toggle arcs and polygon fill, export topology tables.

Click near a vertical and horizontal grid line to query the grid intersection.
When polygon fill is visible, click inside a polygon to query polygon id, area,
perimeter, and boundary arcs.

## Output Files

Figures are written under:

```text
outputs/figures/
```

The demo script generates:

```text
01_points_bbox.png
02_grid_idw.png
03_grid_directional.png
04_densified_grid.png
05_convex_hull.png
06_tin.png
06_grid_query_dialog.png
07_grid_contours_polyline.png
08_tin_contours_polyline.png
09_grid_contours_smooth.png
10_tin_contours_smooth.png
11_topology_arcs.png
12_polygon_fill.png
13_polygon_query.png
paper_fig_03_grid_idw.png
paper_fig_04_grid_directional.png
paper_fig_05_densified_grid.png
paper_fig_06_grid_query_dialog.png
paper_fig_15_polygon_query_schematic.png
```

Topology tables are written under:

```text
outputs/tables/
```

Files:

- `nodes.txt`: node id, local/original coordinates, incident arcs.
- `midpoints.txt`: one geometric midpoint for each arc.
- `arcs.txt`: start/end nodes, left/right polygons, length, source type, level, midpoint ids.
- `polygons.txt`: polygon area, perimeter, and signed arc sequence.

## Core Algorithms Implemented in Source

- Local coordinate conversion: `x = X - X_min`, `y = Y - Y_min`.
- Distance-squared inverse weighting interpolation.
- Eight-sector directional weighted interpolation.
- Bilinear grid densification.
- Andrew monotone-chain convex hull.
- Bowyer-Watson incremental Delaunay TIN.
- Marching Squares grid contours with center-value ambiguous-case handling.
- TIN edge-crossing contour generation.
- Segment stitching by snapped endpoints.
- Chaikin contour smoothing.
- Conservative grid-contour smoothing rollback when crossings are detected.
- Segment intersection, splitting, coordinate snapping, Arc construction.
- Half-edge face tracing for polygon generation.
- Shoelace area and polyline perimeter calculation.

The implementation intentionally avoids replacing these algorithms with
`matplotlib.contour`, `scipy.spatial.Delaunay`, `shapely.polygonize`, or similar
high-level GIS/geometry wrappers.

## Tests

If `pytest` is installed:

```bash
pytest
```

Without `pytest`, the same test files can be run with the standard library:

```bash
python -m unittest discover tests
```

The topology test first validates the required debug case: rectangle + x/y
midlines + two diagonals produces 8 internal triangular faces and area sum equal
to the bounding rectangle area.

## Packaging

Install PyInstaller and build:

```bash
pip install pyinstaller
pyinstaller --onefile --windowed main.py
```

If platform-specific `tkinter` resource issues appear, run from source with
`python main.py`; the source workflow is the primary supported path.

"""World-to-screen rendering helpers for tkinter Canvas and PNG export."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .geometry import bbox_of_points
from .models import ContourLine, DataPoint, GridModel, PolygonFace, TopologyModel, Triangle
from .topology import polygon_points


class ViewTransform:
    """Convert mathematical world coordinates to screen coordinates."""

    def __init__(self, bbox: tuple[float, float, float, float], width: int, height: int, margin: int = 40):
        self.xmin, self.xmax, self.ymin, self.ymax = bbox
        self.width = width
        self.height = height
        self.margin = margin
        world_w = max(self.xmax - self.xmin, 1e-9)
        world_h = max(self.ymax - self.ymin, 1e-9)
        self.scale = min((width - 2 * margin) / world_w, (height - 2 * margin) / world_h)
        extra_w = width - 2 * margin - world_w * self.scale
        extra_h = height - 2 * margin - world_h * self.scale
        self.offset_x = margin + extra_w / 2.0
        self.offset_y = margin + extra_h / 2.0

    def world_to_screen(self, x: float, y: float) -> tuple[float, float]:
        sx = self.offset_x + (x - self.xmin) * self.scale
        sy = self.height - self.offset_y - (y - self.ymin) * self.scale
        return sx, sy

    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        x = (sx - self.offset_x) / self.scale + self.xmin
        y = (self.height - self.offset_y - sy) / self.scale + self.ymin
        return x, y


def padded_bbox(bbox: tuple[float, float, float, float], ratio: float = 0.04) -> tuple[float, float, float, float]:
    """Add a small padding around a world bounding box."""

    xmin, xmax, ymin, ymax = bbox
    dx = (xmax - xmin) * ratio or 1.0
    dy = (ymax - ymin) * ratio or 1.0
    return xmin - dx, xmax + dx, ymin - dy, ymax + dy


def scene_bbox(points: list[DataPoint] | None = None, grid: GridModel | None = None, bbox: tuple[float, float, float, float] | None = None):
    """Choose a world bbox from explicit bbox, grid, or points."""

    if bbox is not None:
        return padded_bbox(bbox)
    if grid is not None:
        return padded_bbox((grid.xmin, grid.xmax, grid.ymin, grid.ymax))
    if points:
        return padded_bbox(bbox_of_points(points))
    return (-1.0, 1.0, -1.0, 1.0)


class ImageRenderer:
    """Pillow-backed renderer used by smoke tests and demo export."""

    def __init__(self, bbox: tuple[float, float, float, float], width: int = 1200, height: int = 900):
        from PIL import Image, ImageDraw

        self.image = Image.new("RGB", (width, height), "white")
        self.draw = ImageDraw.Draw(self.image, "RGBA")
        self.transform = ViewTransform(bbox, width, height)

    def _xy(self, point: tuple[float, float]) -> tuple[float, float]:
        return self.transform.world_to_screen(point[0], point[1])

    def line(self, a: tuple[float, float], b: tuple[float, float], fill: str = "#333333", width: int = 1):
        self.draw.line([self._xy(a), self._xy(b)], fill=fill, width=width)

    def polyline(self, points: list[tuple[float, float]], fill: str = "#333333", width: int = 1):
        if len(points) < 2:
            return
        self.draw.line([self._xy(p) for p in points], fill=fill, width=width, joint="curve")

    def polygon(self, points: list[tuple[float, float]], fill: str, outline: str = "#666666"):
        if len(points) < 3:
            return
        self.draw.polygon([self._xy(p) for p in points], fill=fill, outline=outline)

    def circle(self, point: tuple[float, float], radius: int, fill: str, outline: str | None = None):
        x, y = self._xy(point)
        self.draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=fill, outline=outline or fill)

    def text(self, point: tuple[float, float], text: str, fill: str = "#222222"):
        x, y = self._xy(point)
        self.draw.text((x + 4, y - 10), text, fill=fill)

    def save(self, path: str | Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.image.save(path)


def draw_points(renderer: ImageRenderer, points: list[DataPoint], names: bool = True):
    for p in points:
        renderer.circle((p.x, p.y), 4, "#d7191c")
        if names:
            renderer.text((p.x, p.y), p.name, "#222222")


def draw_bbox(renderer: ImageRenderer, bbox: tuple[float, float, float, float], color: str = "#222222"):
    xmin, xmax, ymin, ymax = bbox
    corners = [(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax), (xmin, ymin)]
    renderer.polyline(corners, color, 2)


def draw_grid(renderer: ImageRenderer, grid: GridModel, nodes: bool = False, labels: bool = False):
    for i in range(grid.nx + 1):
        renderer.polyline([(grid.nodes[j][i].x, grid.nodes[j][i].y) for j in range(grid.ny + 1)], "#cfd8dc", 1)
    for j in range(grid.ny + 1):
        renderer.polyline([(grid.nodes[j][i].x, grid.nodes[j][i].y) for i in range(grid.nx + 1)], "#cfd8dc", 1)
    if nodes:
        for node in grid.iter_nodes():
            renderer.circle((node.x, node.y), 1, "#607d8b")
            if labels and (node.i % max(1, grid.nx // 6) == 0 and node.j % max(1, grid.ny // 6) == 0):
                renderer.text((node.x, node.y), f"{node.z:.0f}", "#455a64")


def _interpolate_color(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def _z_to_color(z: float, z_min: float, z_max: float) -> tuple[int, int, int, int]:
    """Map an elevation value to a blue-yellow-red color ramp."""

    ramp = [
        (44, 123, 182),
        (171, 217, 233),
        (255, 255, 191),
        (253, 174, 97),
        (215, 25, 28),
    ]
    if z_max <= z_min:
        return (*ramp[2], 185)
    position = max(0.0, min(1.0, (z - z_min) / (z_max - z_min)))
    scaled = position * (len(ramp) - 1)
    idx = min(len(ramp) - 2, int(scaled))
    local_t = scaled - idx
    return (*_interpolate_color(ramp[idx], ramp[idx + 1], local_t), 185)


def draw_grid_surface(renderer: ImageRenderer, grid: GridModel, z_min: float | None = None, z_max: float | None = None):
    """Draw grid cells as a colored interpolated z surface.

    The cell color uses the average z value of the four corner nodes.  This is
    not another interpolation algorithm; it is only a visualization layer that
    makes differences between grid-generation methods visible in report figures.
    """

    if z_min is None or z_max is None:
        z_min, z_max = grid.z_range()
    for j in range(grid.ny):
        for i in range(grid.nx):
            n00 = grid.nodes[j][i]
            n10 = grid.nodes[j][i + 1]
            n11 = grid.nodes[j + 1][i + 1]
            n01 = grid.nodes[j + 1][i]
            avg_z = (n00.z + n10.z + n11.z + n01.z) / 4.0
            renderer.polygon(
                [(n00.x, n00.y), (n10.x, n10.y), (n11.x, n11.y), (n01.x, n01.y)],
                fill=_z_to_color(avg_z, z_min, z_max),
                outline=(255, 255, 255, 25),
            )


def draw_figure_title(renderer: ImageRenderer, title: str):
    """Draw a small title label in screen coordinates."""

    renderer.draw.rectangle([36, 24, 36 + max(300, len(title) * 8), 58], fill=(255, 255, 255, 225), outline=(80, 80, 80, 255))
    renderer.draw.text((48, 33), title, fill=(20, 20, 20, 255))


def draw_z_legend(renderer: ImageRenderer, z_min: float, z_max: float):
    """Draw a compact horizontal z-value color legend."""

    x0, y0 = 42, renderer.image.height - 58
    width, height = 260, 16
    for k in range(width):
        z = z_min + (z_max - z_min) * (k / max(1, width - 1))
        renderer.draw.line([(x0 + k, y0), (x0 + k, y0 + height)], fill=_z_to_color(z, z_min, z_max))
    renderer.draw.rectangle([x0, y0, x0 + width, y0 + height], outline=(60, 60, 60, 255), width=1)
    renderer.draw.text((x0, y0 - 18), f"z: {z_min:.1f}", fill=(20, 20, 20, 255))
    renderer.draw.text((x0 + width - 70, y0 - 18), f"{z_max:.1f}", fill=(20, 20, 20, 255))


def draw_hull(renderer: ImageRenderer, hull: list[DataPoint]):
    if hull:
        renderer.polyline([(p.x, p.y) for p in hull] + [(hull[0].x, hull[0].y)], "#009688", 3)


def draw_triangles(renderer: ImageRenderer, triangles: list[Triangle], labels: bool = False):
    for tri in triangles:
        pts = [(tri.a.x, tri.a.y), (tri.b.x, tri.b.y), (tri.c.x, tri.c.y), (tri.a.x, tri.a.y)]
        renderer.polyline(pts, "#5d6d7e", 1)
        if labels:
            cx = (tri.a.x + tri.b.x + tri.c.x) / 3.0
            cy = (tri.a.y + tri.b.y + tri.c.y) / 3.0
            renderer.text((cx, cy), str(tri.id), "#34495e")


def _level_color(level: float) -> str:
    palette = ["#2166ac", "#4393c3", "#92c5de", "#f4a582", "#d6604d", "#b2182b"]
    return palette[int(abs(level) // 50) % len(palette)]


def draw_contours(renderer: ImageRenderer, contours: list[ContourLine], labels: bool = True, width: int = 2):
    for contour in contours:
        color = _level_color(contour.level)
        renderer.polyline(contour.points, color, width)
        if labels and contour.points:
            mid = contour.points[len(contour.points) // 2]
            renderer.text(mid, f"{contour.level:g}", color)


def draw_topology_arcs(renderer: ImageRenderer, topology: TopologyModel):
    node_lookup = {node.node_id: node for node in topology.nodes}
    for arc in topology.arcs:
        a = node_lookup[arc.start_node_id]
        b = node_lookup[arc.end_node_id]
        color = "#444444" if arc.source_type != "contour" else "#1f78b4"
        renderer.line((a.x, a.y), (b.x, b.y), color, 1)
    for node in topology.nodes:
        renderer.circle((node.x, node.y), 2, "#e31a1c")


def draw_polygons(renderer: ImageRenderer, topology: TopologyModel, highlight: int | None = None):
    for polygon in topology.polygons:
        fill = "#ffcc80" if polygon.polygon_id == highlight else polygon.fill_color
        renderer.polygon(polygon_points(topology, polygon), fill, "#666666")


def render_scene(
    path: str | Path,
    points: list[DataPoint] | None = None,
    bbox: tuple[float, float, float, float] | None = None,
    grid: GridModel | None = None,
    grid_surface: bool = False,
    title: str | None = None,
    hull: list[DataPoint] | None = None,
    triangles: list[Triangle] | None = None,
    contours: list[ContourLine] | None = None,
    topology: TopologyModel | None = None,
    polygons: bool = False,
    highlight_polygon: int | None = None,
    names: bool = False,
    grid_nodes: bool = False,
):
    """Render a reusable GIS scene to a PNG file."""

    renderer = ImageRenderer(scene_bbox(points, grid, bbox))
    if polygons and topology:
        draw_polygons(renderer, topology, highlight_polygon)
    if grid and grid_surface:
        draw_grid_surface(renderer, grid)
    if grid:
        draw_grid(renderer, grid, nodes=grid_nodes)
    if bbox:
        draw_bbox(renderer, bbox)
    if hull:
        draw_hull(renderer, hull)
    if triangles:
        draw_triangles(renderer, triangles)
    if contours:
        draw_contours(renderer, contours)
    if topology and not polygons:
        draw_topology_arcs(renderer, topology)
    if points:
        draw_points(renderer, points, names=names)
    if grid and grid_surface:
        z_min, z_max = grid.z_range()
        draw_z_legend(renderer, z_min, z_max)
    if title:
        draw_figure_title(renderer, title)
    renderer.save(path)

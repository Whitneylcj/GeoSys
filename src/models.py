"""Data classes shared by the GIS homework modules.

The project keeps original coordinates (X, Y) for display and output, but all
geometry algorithms work in local coordinates (x, y).  Local coordinates are
computed by subtracting the minimum original X and Y in the loaded point set.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import csv


@dataclass
class DataPoint:
    """Original elevation sample with both original and local coordinates."""

    id: int
    name: str
    X: float
    Y: float
    z: float
    x: float = 0.0
    y: float = 0.0


@dataclass
class GridNode:
    """A grid intersection with interpolation result."""

    i: int
    j: int
    x: float
    y: float
    z: float
    X: float
    Y: float


@dataclass
class GridModel:
    """Rectangular grid model.

    nx and ny are the numbers of cells, so the node matrix has ny + 1 rows and
    nx + 1 columns.  The convention is nodes[j][i], where i is x index and j is
    y index in mathematical coordinates.
    """

    nx: int
    ny: int
    xmin: float
    xmax: float
    ymin: float
    ymax: float
    origin_X: float
    origin_Y: float
    nodes: list[list[GridNode]]
    method: str = "idw"
    parent_nx: int | None = None
    parent_ny: int | None = None

    @property
    def dx(self) -> float:
        return (self.xmax - self.xmin) / self.nx if self.nx else 0.0

    @property
    def dy(self) -> float:
        return (self.ymax - self.ymin) / self.ny if self.ny else 0.0

    def iter_nodes(self):
        for row in self.nodes:
            yield from row

    def node_at(self, i: int, j: int) -> GridNode:
        return self.nodes[j][i]

    def z_range(self) -> tuple[float, float]:
        values = [node.z for node in self.iter_nodes()]
        return min(values), max(values)


@dataclass
class Triangle:
    """TIN triangle with counter-clockwise vertices and optional neighbors."""

    id: int
    a: DataPoint
    b: DataPoint
    c: DataPoint
    neighbors: list[int | None] = field(default_factory=lambda: [None, None, None])

    def vertices(self) -> tuple[DataPoint, DataPoint, DataPoint]:
        return self.a, self.b, self.c

    def edges(self) -> tuple[tuple[DataPoint, DataPoint], tuple[DataPoint, DataPoint], tuple[DataPoint, DataPoint]]:
        return (self.a, self.b), (self.b, self.c), (self.c, self.a)


@dataclass
class ContourLine:
    """One stitched contour polyline for a single level."""

    id: int
    level: float
    points: list[tuple[float, float]]
    source: str
    smoothed: bool = False


@dataclass
class TopoNode:
    """Topology node after geometric intersections and coordinate snapping."""

    node_id: int
    x: float
    y: float
    incident_arc_ids: list[int] = field(default_factory=list)


@dataclass
class MidPoint:
    """Intermediate geometry point attached to an arc."""

    midpoint_id: int
    x: float
    y: float
    arc_id: int
    order: int


@dataclass
class Arc:
    """Directed storage record for an undirected topological arc."""

    arc_id: int
    start_node_id: int
    end_node_id: int
    intermediate_points: list[int]
    length: float
    source_type: str
    level: float | None
    left_polygon_id: int | None = None
    right_polygon_id: int | None = None


@dataclass
class PolygonFace:
    """Closed positive-area polygon traced from the half-edge graph."""

    polygon_id: int
    boundary_arc_ids_with_direction: list[int]
    nodes: list[int]
    area: float
    perimeter: float
    fill_color: str = "#d8e8ff"


@dataclass
class TopologyModel:
    """Complete topology output: nodes, midpoints, arcs, and polygon faces."""

    nodes: list[TopoNode]
    midpoints: list[MidPoint]
    arcs: list[Arc]
    polygons: list[PolygonFace]
    bbox: tuple[float, float, float, float]
    origin_X: float
    origin_Y: float


def load_points(path: str | Path) -> list[DataPoint]:
    """Load CSV points and compute local coordinates.

    The CSV must contain id, name, X, Y, and z columns.  After reading all rows,
    local coordinates are computed by subtracting the minimum original X and Y.
    """

    path = Path(path)
    points: list[DataPoint] = []
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            points.append(
                DataPoint(
                    id=int(row["id"]),
                    name=row["name"],
                    X=float(row["X"]),
                    Y=float(row["Y"]),
                    z=float(row["z"]),
                )
            )
    if not points:
        return []
    min_x = min(p.X for p in points)
    min_y = min(p.Y for p in points)
    for p in points:
        p.x = p.X - min_x
        p.y = p.Y - min_y
    return points


def point_origin(points: list[DataPoint]) -> tuple[float, float]:
    """Return the original-coordinate origin used for local conversion."""

    if not points:
        return 0.0, 0.0
    return min(p.X for p in points), min(p.Y for p in points)

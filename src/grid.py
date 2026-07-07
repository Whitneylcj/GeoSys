"""Regular grid generation and grid densification."""

from __future__ import annotations

from .geometry import bbox_of_points
from .interpolation import directional_weighted_average, idw_squared
from .models import DataPoint, GridModel, GridNode, point_origin


def _interpolate(points: list[DataPoint], x: float, y: float, method: str) -> float:
    if method in {"idw", "距离平方倒数法"}:
        return idw_squared(points, x, y)
    if method in {"directional", "按方位加权平均法"}:
        return directional_weighted_average(points, x, y)
    raise ValueError(f"Unknown interpolation method: {method}")


def generate_grid(points: list[DataPoint], nx: int, ny: int, method: str = "idw") -> GridModel:
    """Generate an (nx by ny cell) grid over the point bounding box.

    nx and ny are cell counts, therefore the grid has (nx + 1) * (ny + 1)
    interpolation nodes.  The resulting node matrix is addressed as nodes[j][i].
    """

    if nx <= 0 or ny <= 0:
        raise ValueError("nx and ny must be positive")
    if not points:
        raise ValueError("At least one point is required to generate a grid")
    xmin, xmax, ymin, ymax = bbox_of_points(points)
    origin_X, origin_Y = point_origin(points)
    dx = (xmax - xmin) / nx
    dy = (ymax - ymin) / ny
    nodes: list[list[GridNode]] = []
    for j in range(ny + 1):
        row: list[GridNode] = []
        y = ymin + j * dy
        for i in range(nx + 1):
            x = xmin + i * dx
            z = _interpolate(points, x, y, method)
            row.append(GridNode(i=i, j=j, x=x, y=y, z=z, X=origin_X + x, Y=origin_Y + y))
        nodes.append(row)
    return GridModel(nx=nx, ny=ny, xmin=xmin, xmax=xmax, ymin=ymin, ymax=ymax, origin_X=origin_X, origin_Y=origin_Y, nodes=nodes, method=method)


def densify_grid(grid: GridModel, sx: int, sy: int) -> GridModel:
    """Densify a grid by bilinear interpolation inside existing cells.

    sx and sy are subdivision counts per original cell.  The original grid
    values are not recomputed from raw points; every new value is interpolated
    only from the four corners of the corresponding original grid cell.
    """

    if sx <= 0 or sy <= 0:
        raise ValueError("sx and sy must be positive")
    new_nx = grid.nx * sx
    new_ny = grid.ny * sy
    dx = (grid.xmax - grid.xmin) / new_nx
    dy = (grid.ymax - grid.ymin) / new_ny
    nodes: list[list[GridNode]] = []
    for j in range(new_ny + 1):
        base_j = min(grid.ny - 1, j // sy)
        v = 1.0 if j == new_ny else (j - base_j * sy) / sy
        y = grid.ymin + j * dy
        row: list[GridNode] = []
        for i in range(new_nx + 1):
            base_i = min(grid.nx - 1, i // sx)
            u = 1.0 if i == new_nx else (i - base_i * sx) / sx
            x = grid.xmin + i * dx
            z00 = grid.node_at(base_i, base_j).z
            z10 = grid.node_at(base_i + 1, base_j).z
            z01 = grid.node_at(base_i, base_j + 1).z
            z11 = grid.node_at(base_i + 1, base_j + 1).z
            z = (1 - u) * (1 - v) * z00 + u * (1 - v) * z10 + (1 - u) * v * z01 + u * v * z11
            row.append(GridNode(i=i, j=j, x=x, y=y, z=z, X=grid.origin_X + x, Y=grid.origin_Y + y))
        nodes.append(row)
    return GridModel(
        nx=new_nx,
        ny=new_ny,
        xmin=grid.xmin,
        xmax=grid.xmax,
        ymin=grid.ymin,
        ymax=grid.ymax,
        origin_X=grid.origin_X,
        origin_Y=grid.origin_Y,
        nodes=nodes,
        method=f"{grid.method}+densified",
        parent_nx=grid.nx,
        parent_ny=grid.ny,
    )

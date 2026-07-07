from pathlib import Path
import math
import unittest

from src.grid import densify_grid, generate_grid
from src.models import load_points


ROOT = Path(__file__).resolve().parents[1]


class GridTest(unittest.TestCase):
    def test_grid_dimensions_and_finite_idw(self):
        points = load_points(ROOT / "data" / "raw_points.csv")
        grid = generate_grid(points, 20, 20, "idw")
        self.assertEqual(grid.nx, 20)
        self.assertEqual(grid.ny, 20)
        self.assertEqual(len(grid.nodes), 21)
        self.assertEqual(len(grid.nodes[0]), 21)
        values = [node.z for node in grid.iter_nodes()]
        self.assertTrue(all(math.isfinite(value) for value in values))
        self.assertLessEqual(min(p.z for p in points) - 1e-6, min(values))
        self.assertLessEqual(max(values), max(p.z for p in points) + 1e-6)


    def test_densify_dimensions_and_original_nodes_match(self):
        points = load_points(ROOT / "data" / "raw_points.csv")
        grid = generate_grid(points, 10, 10, "idw")
        dense = densify_grid(grid, 3, 2)
        self.assertEqual(dense.nx, 30)
        self.assertEqual(dense.ny, 20)
        self.assertEqual(len(dense.nodes), 21)
        self.assertEqual(len(dense.nodes[0]), 31)
        same = densify_grid(grid, 1, 1)
        for j in range(grid.ny + 1):
            for i in range(grid.nx + 1):
                self.assertLess(abs(grid.node_at(i, j).z - same.node_at(i, j).z), 1e-9)
                self.assertLess(abs(grid.node_at(i, j).z - dense.node_at(i * 3, j * 2).z), 1e-6)

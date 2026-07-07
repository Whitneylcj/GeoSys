from pathlib import Path
import math
import unittest

from src.contours import generate_grid_contours, generate_tin_contours
from src.grid import generate_grid
from src.models import load_points
from src.tin import bowyer_watson


ROOT = Path(__file__).resolve().parents[1]


class ContoursTest(unittest.TestCase):
    def test_grid_and_tin_contours_are_finite(self):
        points = load_points(ROOT / "data" / "raw_points.csv")
        grid = generate_grid(points, 20, 20, "idw")
        grid_contours = generate_grid_contours(grid, 50)
        tin_contours = generate_tin_contours(bowyer_watson(points), 50)
        self.assertGreaterEqual(len({c.level for c in grid_contours}), 3)
        self.assertGreaterEqual(len({c.level for c in tin_contours}), 3)
        for contour in grid_contours + tin_contours:
            for x, y in contour.points:
                self.assertTrue(math.isfinite(x))
                self.assertTrue(math.isfinite(y))

from pathlib import Path
import unittest

from src.geometry import polygon_area
from src.models import load_points
from src.tin import bowyer_watson, convex_hull


ROOT = Path(__file__).resolve().parents[1]


class TINTest(unittest.TestCase):
    def test_convex_hull_and_tin_count(self):
        points = load_points(ROOT / "data" / "raw_points.csv")
        hull = convex_hull(points)
        triangles = bowyer_watson(points)
        self.assertGreater(polygon_area([(p.x, p.y) for p in hull]), 0)
        self.assertTrue(all(vertex.id >= 0 for tri in triangles for vertex in tri.vertices()))
        expected = 2 * len(points) - 2 - len(hull)
        self.assertLessEqual(abs(len(triangles) - expected), 2)

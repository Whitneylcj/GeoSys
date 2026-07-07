import unittest

from src.geometry import point_in_polygon, polygon_area, segments_intersect, orientation


class GeometryTest(unittest.TestCase):
    def test_orientation_and_area(self):
        self.assertEqual(orientation((0, 0), (1, 0), (0, 1)), 1)
        self.assertEqual(orientation((0, 0), (0, 1), (1, 0)), -1)
        self.assertEqual(orientation((0, 0), (1, 1), (2, 2)), 0)
        self.assertEqual(polygon_area([(0, 0), (2, 0), (2, 2), (0, 2)]), 4)

    def test_point_in_polygon_and_segment_intersection(self):
        square = [(0, 0), (10, 0), (10, 10), (0, 10)]
        self.assertTrue(point_in_polygon((5, 5), square))
        self.assertTrue(point_in_polygon((0, 5), square))
        self.assertFalse(point_in_polygon((11, 5), square))
        self.assertTrue(segments_intersect((0, 0), (10, 10), (0, 10), (10, 0)))
        self.assertFalse(segments_intersect((0, 0), (1, 0), (0, 1), (1, 1)))

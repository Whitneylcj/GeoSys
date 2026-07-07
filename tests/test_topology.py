from pathlib import Path
import unittest

from src.geometry import bbox_of_points
from src.models import load_points, point_origin
from src.topology import build_topology, debug_segments_for_bbox, topology_area_sum


ROOT = Path(__file__).resolve().parents[1]


class TopologyTest(unittest.TestCase):
    def test_debug_topology_has_eight_faces_and_bbox_area(self):
        points = load_points(ROOT / "data" / "raw_points.csv")
        bbox = bbox_of_points(points)
        origin_X, origin_Y = point_origin(points)
        topology = build_topology(debug_segments_for_bbox(bbox), bbox, origin_X, origin_Y)
        bbox_area = (bbox[1] - bbox[0]) * (bbox[3] - bbox[2])
        self.assertEqual(len(topology.polygons), 8)
        self.assertTrue(all(polygon.area > 0 for polygon in topology.polygons))
        self.assertLess(abs(topology_area_sum(topology) - bbox_area) / bbox_area, 1e-6)

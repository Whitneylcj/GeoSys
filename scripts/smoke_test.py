"""Basic smoke test for data loading and point/bbox rendering."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.geometry import bbox_of_points
from src.models import load_points
from src.renderer import render_scene


def main() -> None:
    points = load_points(ROOT / "data" / "raw_points.csv")
    bbox = bbox_of_points(points)
    z_values = [p.z for p in points]
    width = bbox[1] - bbox[0]
    height = bbox[3] - bbox[2]
    print(f"Loaded {len(points)} points")
    print(f"BBox width ≈ {width:.2f}")
    print(f"BBox height ≈ {height:.2f}")
    print(f"z_min ≈ {min(z_values):.3f}")
    print(f"z_max ≈ {max(z_values):.3f}")
    if len(points) != 43:
        raise AssertionError("Expected 43 input points")
    if abs(width - 3850.55) > 0.01:
        raise AssertionError("Unexpected bbox width")
    if abs(height - 3268.65) > 0.01:
        raise AssertionError("Unexpected bbox height")
    render_scene(ROOT / "outputs" / "figures" / "01_points_bbox.png", points=points, bbox=bbox, names=True)
    print("Saved outputs/figures/01_points_bbox.png")


if __name__ == "__main__":
    main()

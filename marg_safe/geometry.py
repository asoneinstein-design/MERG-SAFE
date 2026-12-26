from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable
import cv2
import numpy as np


@dataclass
class GroundGrid:
    free: np.ndarray
    xmin: float
    ymin: float
    resolution_m: float

    @property
    def rows(self) -> int:
        return int(self.free.shape[0])

    @property
    def cols(self) -> int:
        return int(self.free.shape[1])

    def xy_to_rc(self, xy: Iterable[float]) -> tuple[int, int]:
        x, y = float(xy[0]), float(xy[1])
        col = int(round((x - self.xmin) / self.resolution_m))
        row = int(round((y - self.ymin) / self.resolution_m))
        return row, col

    def rc_to_xy(self, rc: Iterable[int]) -> tuple[float, float]:
        row, col = int(rc[0]), int(rc[1])
        return self.xmin + col * self.resolution_m, self.ymin + row * self.resolution_m


def compute_homography(image_points: list[list[float]], world_points: list[list[float]]) -> np.ndarray:
    if len(image_points) != 4 or len(world_points) != 4:
        raise ValueError("Exactly four paired control points are required.")
    src = np.asarray(image_points, dtype=np.float32)
    dst = np.asarray(world_points, dtype=np.float32)
    if abs(float(cv2.contourArea(src))) < 1.0 or abs(float(cv2.contourArea(dst))) < 1e-4:
        raise ValueError("Calibration points are degenerate or nearly collinear.")
    matrix, _ = cv2.findHomography(src, dst, method=0)
    if matrix is None or not np.isfinite(matrix).all():
        raise ValueError("Could not calculate a valid homography.")
    return matrix


def project_points(points_xy: list[list[float]] | np.ndarray, homography: np.ndarray) -> np.ndarray:
    pts = np.asarray(points_xy, dtype=np.float32).reshape(-1, 1, 2)
    projected = cv2.perspectiveTransform(pts, homography).reshape(-1, 2)
    if not np.isfinite(projected).all():
        raise ValueError("Projection returned invalid coordinates.")
    return projected


def point_in_polygon(point_xy: Iterable[float], polygon_xy: list[list[float]]) -> bool:
    poly = np.asarray(polygon_xy, dtype=np.float32).reshape(-1, 1, 2)
    return cv2.pointPolygonTest(poly, (float(point_xy[0]), float(point_xy[1])), False) >= 0


def _world_to_grid(points: list[list[float]] | np.ndarray, xmin: float, ymin: float, res: float) -> np.ndarray:
    pts = np.asarray(points, dtype=float)
    cols = np.rint((pts[:, 0] - xmin) / res).astype(np.int32)
    rows = np.rint((pts[:, 1] - ymin) / res).astype(np.int32)
    return np.column_stack([cols, rows]).reshape(-1, 1, 2)


def build_ground_grid(
    walking_polygon_xy: list[list[float]],
    obstruction_polygons_xy: list[list[list[float]]],
    resolution_m: float = 0.10,
    margin_m: float = 0.5,
) -> GroundGrid:
    if len(walking_polygon_xy) < 3:
        raise ValueError("Walking-zone polygon needs at least three points.")
    all_pts = np.asarray(walking_polygon_xy, dtype=float)
    xmin = float(np.min(all_pts[:, 0]) - margin_m)
    ymin = float(np.min(all_pts[:, 1]) - margin_m)
    xmax = float(np.max(all_pts[:, 0]) + margin_m)
    ymax = float(np.max(all_pts[:, 1]) + margin_m)
    cols = max(3, int(np.ceil((xmax - xmin) / resolution_m)) + 1)
    rows = max(3, int(np.ceil((ymax - ymin) / resolution_m)) + 1)
    if rows * cols > 5_000_000:
        raise ValueError("Ground grid is too large. Increase grid_resolution_m or reduce the mapped area.")

    free = np.zeros((rows, cols), dtype=np.uint8)
    walk_poly = _world_to_grid(walking_polygon_xy, xmin, ymin, resolution_m)
    cv2.fillPoly(free, [walk_poly], 1)

    for poly_xy in obstruction_polygons_xy:
        if len(poly_xy) >= 3:
            obs_poly = _world_to_grid(poly_xy, xmin, ymin, resolution_m)
            cv2.fillPoly(free, [obs_poly], 0)

    return GroundGrid(free=free.astype(bool), xmin=xmin, ymin=ymin, resolution_m=resolution_m)

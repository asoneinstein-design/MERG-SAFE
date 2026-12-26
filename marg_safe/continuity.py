from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import numpy as np
from scipy import ndimage

from .geometry import GroundGrid


@dataclass
class ContinuityResult:
    max_clear_width_m: float
    route_xy: list[list[float]]
    connected: bool
    grid_resolution_m: float
    note: str = ""


def _nearest_free_cell(mask: np.ndarray, target_rc: tuple[int, int], max_search_cells: int = 20) -> tuple[int, int] | None:
    rows, cols = mask.shape
    tr, tc = target_rc
    if 0 <= tr < rows and 0 <= tc < cols and mask[tr, tc]:
        return tr, tc
    best = None
    best_d2 = max_search_cells * max_search_cells + 1
    r0, r1 = max(0, tr - max_search_cells), min(rows, tr + max_search_cells + 1)
    c0, c1 = max(0, tc - max_search_cells), min(cols, tc + max_search_cells + 1)
    for r in range(r0, r1):
        for c in range(c0, c1):
            if mask[r, c]:
                d2 = (r - tr) ** 2 + (c - tc) ** 2
                if d2 < best_d2:
                    best, best_d2 = (r, c), d2
    return best


def _find_path(mask: np.ndarray, start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    rows, cols = mask.shape
    parent = np.full((rows, cols, 2), -1, dtype=np.int32)
    seen = np.zeros((rows, cols), dtype=bool)
    q = deque([start])
    seen[start] = True
    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # 4-connected: prevents diagonal corner cutting.
    while q:
        r, c = q.popleft()
        if (r, c) == end:
            break
        for dr, dc in dirs:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and mask[nr, nc] and not seen[nr, nc]:
                seen[nr, nc] = True
                parent[nr, nc] = [r, c]
                q.append((nr, nc))
    if not seen[end]:
        return []
    path = [end]
    cur = end
    while cur != start:
        pr, pc = parent[cur]
        cur = (int(pr), int(pc))
        path.append(cur)
    path.reverse()
    return path


def measure_max_continuous_width(
    grid: GroundGrid,
    start_xy: list[float],
    end_xy: list[float],
    search_tolerance_m: float = 0.75,
    binary_iterations: int = 14,
) -> ContinuityResult:
    if not grid.free.any():
        return ContinuityResult(0.0, [], False, grid.resolution_m, "No free walking-zone cells.")

    start_rc_raw = grid.xy_to_rc(start_xy)
    end_rc_raw = grid.xy_to_rc(end_xy)
    search_cells = max(1, int(round(search_tolerance_m / grid.resolution_m)))
    start = _nearest_free_cell(grid.free, start_rc_raw, search_cells)
    end = _nearest_free_cell(grid.free, end_rc_raw, search_cells)
    if start is None or end is None:
        return ContinuityResult(0.0, [], False, grid.resolution_m, "Portal could not be snapped to the walking zone.")

    # Distance in metres from each free-cell centre to the nearest blocked cell centre.
    # Rasterisation includes boundary-centre cells; subtract one cell to avoid
    # overstating the passage by the boundary-cell footprint.
    distance = ndimage.distance_transform_edt(grid.free, sampling=grid.resolution_m)
    clearance = np.maximum(0.0, distance - grid.resolution_m)

    low, high = 0.0, float(2.0 * np.max(clearance))
    best_mask = None
    for _ in range(binary_iterations):
        mid_width = (low + high) / 2.0
        allowed = grid.free & (clearance >= mid_width / 2.0)
        labels, _ = ndimage.label(allowed, structure=np.array([[0,1,0],[1,1,1],[0,1,0]], dtype=np.uint8))
        s_lab = labels[start]
        e_lab = labels[end]
        if s_lab != 0 and s_lab == e_lab:
            low = mid_width
            best_mask = allowed
        else:
            high = mid_width

    # Refine the final path at the lower, known-feasible bound.
    final_mask = grid.free & (clearance >= max(0.0, low / 2.0 - grid.resolution_m * 0.05))
    labels, _ = ndimage.label(final_mask, structure=np.array([[0,1,0],[1,1,1],[0,1,0]], dtype=np.uint8))
    if labels[start] == 0 or labels[start] != labels[end]:
        if best_mask is not None:
            final_mask = best_mask
        else:
            return ContinuityResult(0.0, [], False, grid.resolution_m, "No continuous route connects the two portals.")

    path_rc = _find_path(final_mask, start, end)
    path_xy = [list(grid.rc_to_xy(rc)) for rc in path_rc]
    return ContinuityResult(
        max_clear_width_m=float(max(0.0, low)),
        route_xy=path_xy,
        connected=bool(path_rc),
        grid_resolution_m=grid.resolution_m,
        note=f"Grid estimate; nominal discretisation scale {grid.resolution_m:.2f} m. Validate against tape measurements.",
    )

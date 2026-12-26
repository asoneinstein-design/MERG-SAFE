from marg_safe.geometry import build_ground_grid
from marg_safe.continuity import measure_max_continuous_width


def test_clear_rectangular_walkway_returns_approx_width():
    polygon = [[0, 0], [10, 0], [10, 2], [0, 2]]
    grid = build_ground_grid(polygon, [], resolution_m=0.05)
    result = measure_max_continuous_width(grid, [1.5, 1.0], [8.5, 1.0])
    assert result.connected
    assert 1.75 <= result.max_clear_width_m <= 2.05


def test_full_barrier_disconnects_portals():
    polygon = [[0, 0], [10, 0], [10, 2], [0, 2]]
    barrier = [[4.9, 0], [5.1, 0], [5.1, 2], [4.9, 2]]
    grid = build_ground_grid(polygon, [barrier], resolution_m=0.05)
    result = measure_max_continuous_width(grid, [1.5, 1.0], [8.5, 1.0])
    assert not result.connected
    assert result.max_clear_width_m == 0.0


def test_partial_obstruction_preserves_narrow_route():
    polygon = [[0, 0], [10, 0], [10, 2], [0, 2]]
    blocker = [[4, 0], [6, 0], [6, 1.4], [4, 1.4]]
    grid = build_ground_grid(polygon, [blocker], resolution_m=0.05)
    result = measure_max_continuous_width(grid, [1.5, 1.0], [8.5, 1.0])
    assert result.connected
    assert 0.45 <= result.max_clear_width_m <= 0.8

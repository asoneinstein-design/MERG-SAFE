from marg_safe.geometry import compute_homography, project_points, point_in_polygon


def test_homography_maps_rectangle_control_points():
    image = [[100, 100], [1100, 100], [1100, 300], [100, 300]]
    world = [[0, 0], [20, 0], [20, 2], [0, 2]]
    H = compute_homography(image, world)
    mapped = project_points([[600, 200]], H)[0]
    assert abs(mapped[0] - 10) < 1e-4
    assert abs(mapped[1] - 1) < 1e-4


def test_point_in_polygon():
    poly = [[0, 0], [4, 0], [4, 2], [0, 2]]
    assert point_in_polygon([2, 1], poly)
    assert not point_in_polygon([5, 1], poly)

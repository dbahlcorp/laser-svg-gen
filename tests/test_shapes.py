import math

import pytest

from lib import shapes


def test_circle_area_and_bounds():
    c = shapes.circle(0, 0, 2)
    assert c.area == pytest.approx(math.pi * 4, rel=1e-3)
    minx, miny, maxx, maxy = c.bounds
    assert minx == pytest.approx(-2, abs=1e-2)
    assert maxx == pytest.approx(2, abs=1e-2)


def test_circle_rejects_nonpositive_radius():
    with pytest.raises(ValueError):
        shapes.circle(0, 0, 0)
    with pytest.raises(ValueError):
        shapes.circle(0, 0, -1)


def test_ring_area_and_bounds_stay_within_outer_radius():
    r = shapes.ring(0, 0, inner_r=1, outer_r=2)
    expected_area = math.pi * (4 - 1)
    assert r.area == pytest.approx(expected_area, rel=1e-3)
    minx, miny, maxx, maxy = r.bounds
    assert max(abs(minx), abs(miny), abs(maxx), abs(maxy)) <= 2 + 1e-6


def test_ring_rejects_bad_radii():
    with pytest.raises(ValueError):
        shapes.ring(0, 0, inner_r=2, outer_r=1)
    with pytest.raises(ValueError):
        shapes.ring(0, 0, inner_r=0, outer_r=1)


def test_polygon_from_points_valid():
    p = shapes.polygon_from_points([(0, 0), (1, 0), (1, 1), (0, 1)])
    assert p.area == pytest.approx(1.0)


def test_polygon_from_points_rejects_self_intersecting():
    with pytest.raises(ValueError):
        shapes.polygon_from_points([(0, 0), (1, 1), (1, 0), (0, 1)])


def test_regular_polygon_square_matches_expected_bounds():
    # n_sides=4 at rotation 0 places vertices at 0/90/180/270deg -> a diamond
    # with axis-aligned tips exactly at +-r
    sq = shapes.regular_polygon(0, 0, r=1, n_sides=4, rotation_deg=0)
    minx, miny, maxx, maxy = sq.bounds
    assert minx == pytest.approx(-1, abs=1e-9)
    assert maxx == pytest.approx(1, abs=1e-9)
    assert miny == pytest.approx(-1, abs=1e-9)
    assert maxy == pytest.approx(1, abs=1e-9)


def test_regular_polygon_rejects_too_few_sides():
    with pytest.raises(ValueError):
        shapes.regular_polygon(0, 0, 1, n_sides=2)


def test_rounded_rect_area_between_plain_and_inscribed():
    plain_area = 4 * 2
    rr = shapes.rounded_rect(0, 0, 4, 2, radius=0.5)
    assert rr.area < plain_area
    # corners cut less than a full square-corner chamfer would remove
    assert rr.area > plain_area - 4 * (0.5 * 0.5)


def test_rounded_rect_zero_radius_equals_plain_box():
    rr = shapes.rounded_rect(0, 0, 3, 1, radius=0)
    assert rr.area == pytest.approx(3.0)


def test_rounded_rect_rejects_radius_too_large():
    with pytest.raises(ValueError):
        shapes.rounded_rect(0, 0, 1, 1, radius=1)


def test_arc_points_endpoints_and_radius():
    pts = shapes.arc_points(0, 0, r=1, start_deg=0, end_deg=90, segments=10)
    assert len(pts) == 11
    assert pts[0] == pytest.approx((1, 0), abs=1e-9)
    assert pts[-1] == pytest.approx((0, 1), abs=1e-9)
    for x, y in pts:
        assert math.hypot(x, y) == pytest.approx(1, abs=1e-9)


def test_radial_ray_at_zero_degrees_lies_along_x_axis():
    ray = shapes.radial_ray(0, 0, angle_deg=0, inner_r=1, outer_r=3, width=0.5)
    minx, miny, maxx, maxy = ray.bounds
    assert minx == pytest.approx(1)
    assert maxx == pytest.approx(3)
    assert miny == pytest.approx(-0.25)
    assert maxy == pytest.approx(0.25)


def test_radial_ray_rejects_bad_args():
    with pytest.raises(ValueError):
        shapes.radial_ray(0, 0, 0, inner_r=2, outer_r=1, width=1)
    with pytest.raises(ValueError):
        shapes.radial_ray(0, 0, 0, inner_r=0, outer_r=1, width=0)


def test_radial_array_count_and_validity():
    rays = shapes.radial_array(lambda a: shapes.radial_ray(0, 0, a, 1, 2, 0.2), count=8)
    assert len(rays) == 8
    assert all(r.is_valid and not r.is_empty for r in rays)


def test_radial_array_rejects_nonpositive_count():
    with pytest.raises(ValueError):
        shapes.radial_array(lambda a: shapes.circle(0, 0, 1), count=0)


def test_ellipse_area_and_bounds():
    e = shapes.ellipse(0, 0, rx=3, ry=1)
    assert e.area == pytest.approx(math.pi * 3 * 1, rel=1e-3)
    minx, miny, maxx, maxy = e.bounds
    assert minx == pytest.approx(-3, abs=1e-2)
    assert maxx == pytest.approx(3, abs=1e-2)
    assert miny == pytest.approx(-1, abs=1e-2)
    assert maxy == pytest.approx(1, abs=1e-2)


def test_ellipse_rotation_swaps_extent_axes():
    e = shapes.ellipse(0, 0, rx=3, ry=1, rotation_deg=90)
    minx, miny, maxx, maxy = e.bounds
    assert (maxx - minx) == pytest.approx(2, abs=1e-2)
    assert (maxy - miny) == pytest.approx(6, abs=1e-2)


def test_ellipse_centered_at_cx_cy():
    e = shapes.ellipse(5, 7, rx=1, ry=2)
    minx, miny, maxx, maxy = e.bounds
    assert (minx + maxx) / 2 == pytest.approx(5, abs=1e-6)
    assert (miny + maxy) / 2 == pytest.approx(7, abs=1e-6)


def test_ellipse_rejects_nonpositive_radii():
    with pytest.raises(ValueError):
        shapes.ellipse(0, 0, rx=0, ry=1)
    with pytest.raises(ValueError):
        shapes.ellipse(0, 0, rx=1, ry=-1)


def test_stadium_area_matches_rectangle_plus_circle():
    length, width = 4.0, 1.0
    s = shapes.stadium(0, 0, length, width)
    # a stadium's area = the straight rectangle (length-width) x width, plus
    # one full circle of radius width/2 (the two half-caps combined)
    straight_area = (length - width) * width
    caps_area = math.pi * (width / 2) ** 2
    assert s.area == pytest.approx(straight_area + caps_area, rel=1e-3)


def test_stadium_bounds_match_length_and_width():
    s = shapes.stadium(0, 0, length=4.0, width=1.0)
    minx, miny, maxx, maxy = s.bounds
    assert (maxx - minx) == pytest.approx(4.0, abs=1e-2)
    assert (maxy - miny) == pytest.approx(1.0, abs=1e-2)


def test_stadium_rotation_swaps_extent_axes():
    s = shapes.stadium(0, 0, length=4.0, width=1.0, rotation_deg=90)
    minx, miny, maxx, maxy = s.bounds
    assert (maxx - minx) == pytest.approx(1.0, abs=1e-2)
    assert (maxy - miny) == pytest.approx(4.0, abs=1e-2)


def test_stadium_centered_at_cx_cy():
    s = shapes.stadium(3, -2, length=4.0, width=1.0)
    minx, miny, maxx, maxy = s.bounds
    assert (minx + maxx) / 2 == pytest.approx(3, abs=1e-2)
    assert (miny + maxy) / 2 == pytest.approx(-2, abs=1e-2)


def test_stadium_rejects_nonpositive_dims():
    with pytest.raises(ValueError):
        shapes.stadium(0, 0, length=0, width=1)
    with pytest.raises(ValueError):
        shapes.stadium(0, 0, length=4, width=0)


def test_stadium_rejects_width_not_smaller_than_length():
    with pytest.raises(ValueError):
        shapes.stadium(0, 0, length=1, width=1)
    with pytest.raises(ValueError):
        shapes.stadium(0, 0, length=1, width=2)

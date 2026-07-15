import math

import pytest

from lib import kerf, shapes


def test_offset_outer_grows_area():
    c = shapes.circle(0, 0, 1)
    grown = kerf.offset_outer(c, kerf=0.02)
    assert grown.area > c.area
    expected_r = 1 + 0.01
    assert grown.area == pytest.approx(math.pi * expected_r**2, rel=1e-3)


def test_offset_hole_shrinks_area():
    c = shapes.circle(0, 0, 1)
    shrunk = kerf.offset_hole(c, kerf=0.02)
    assert shrunk.area < c.area
    expected_r = 1 - 0.01
    assert shrunk.area == pytest.approx(math.pi * expected_r**2, rel=1e-3)


def test_kerf_direction_is_opposite_between_outer_and_hole():
    c = shapes.circle(0, 0, 1)
    grown = kerf.offset_outer(c, kerf=0.1)
    shrunk = kerf.offset_hole(c, kerf=0.1)
    assert grown.area > c.area > shrunk.area


def test_zero_kerf_is_identity():
    c = shapes.circle(0, 0, 1)
    assert kerf.offset_outer(c, 0).area == pytest.approx(c.area)
    assert kerf.offset_hole(c, 0).area == pytest.approx(c.area)


def test_offset_hole_raises_when_kerf_collapses_hole():
    small = shapes.circle(0, 0, 0.05)
    with pytest.raises(ValueError):
        kerf.offset_hole(small, kerf=0.5)


def test_negative_kerf_rejected():
    c = shapes.circle(0, 0, 1)
    with pytest.raises(ValueError):
        kerf.offset_outer(c, -0.1)
    with pytest.raises(ValueError):
        kerf.offset_hole(c, -0.1)


def test_offset_outer_on_rectangle_keeps_square_corners_with_mitre_join():
    from shapely.geometry import box

    rect = box(0, 0, 1, 1)
    grown = kerf.offset_outer(rect, kerf=0.1, join_style="mitre")
    minx, miny, maxx, maxy = grown.bounds
    assert minx == pytest.approx(-0.05)
    assert maxx == pytest.approx(1.05)

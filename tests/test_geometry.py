import math

import pytest

from lib import geometry


def test_polar_to_xy_cardinal_directions():
    x, y = geometry.polar_to_xy(1, 0)
    assert x == pytest.approx(1.0)
    assert y == pytest.approx(0.0, abs=1e-9)

    x, y = geometry.polar_to_xy(1, 90)
    assert x == pytest.approx(0.0, abs=1e-9)
    assert y == pytest.approx(1.0)

    x, y = geometry.polar_to_xy(2, 180)
    assert x == pytest.approx(-2.0)
    assert y == pytest.approx(0.0, abs=1e-9)


def test_polar_to_xy_with_center_offset():
    x, y = geometry.polar_to_xy(1, 0, cx=5, cy=5)
    assert (x, y) == pytest.approx((6.0, 5.0))


def test_xy_to_polar_round_trip():
    for r, theta in [(1, 0), (2, 45), (3, 190), (0.5, 359)]:
        x, y = geometry.polar_to_xy(r, theta)
        r2, theta2 = geometry.xy_to_polar(x, y)
        assert r2 == pytest.approx(r)
        assert theta2 == pytest.approx(theta % 360, abs=1e-6)


def test_normalize_angle_deg():
    assert geometry.normalize_angle_deg(-30) == pytest.approx(330)
    assert geometry.normalize_angle_deg(370) == pytest.approx(10)
    assert geometry.normalize_angle_deg(0) == pytest.approx(0)
    assert geometry.normalize_angle_deg(360) == pytest.approx(0)


def test_angle_span_deg():
    assert geometry.angle_span_deg(10, 40) == pytest.approx(30)
    assert geometry.angle_span_deg(350, 10) == pytest.approx(20)


def test_evenly_spaced_angles_count_and_spacing():
    angles = geometry.evenly_spaced_angles(4, start_deg=0)
    assert angles == pytest.approx([0, 90, 180, 270])

    angles = geometry.evenly_spaced_angles(12, start_deg=0)
    assert len(angles) == 12
    diffs = [geometry.angle_span_deg(angles[i], angles[i + 1]) for i in range(len(angles) - 1)]
    assert all(d == pytest.approx(30) for d in diffs)


def test_evenly_spaced_angles_rejects_nonpositive_count():
    with pytest.raises(ValueError):
        geometry.evenly_spaced_angles(0)

import math

import pytest
from shapely.geometry import Polygon

from lib import joints


def test_finger_pattern_segment_count_is_odd():
    segs = joints.finger_pattern(length=6, finger_width=1, start_with_tab=True)
    assert len(segs) % 2 == 1


def test_finger_pattern_tiles_the_full_length_with_no_gaps_or_overlaps():
    segs = joints.finger_pattern(length=6.3, finger_width=1, start_with_tab=True)
    assert segs[0].start == pytest.approx(0)
    assert segs[-1].end == pytest.approx(6.3)
    for a, b in zip(segs, segs[1:]):
        assert a.end == pytest.approx(b.start)


def test_finger_pattern_both_ends_match_start_with_tab():
    segs = joints.finger_pattern(length=5, finger_width=1, start_with_tab=True)
    assert segs[0].is_tab is True
    assert segs[-1].is_tab is True

    segs = joints.finger_pattern(length=5, finger_width=1, start_with_tab=False)
    assert segs[0].is_tab is False
    assert segs[-1].is_tab is False


def test_finger_pattern_rejects_nonpositive_args():
    with pytest.raises(ValueError):
        joints.finger_pattern(length=0, finger_width=1, start_with_tab=True)
    with pytest.raises(ValueError):
        joints.finger_pattern(length=1, finger_width=0, start_with_tab=True)


def test_complementary_edges_have_matching_segment_boundaries_and_inverted_tabs():
    a = joints.finger_pattern(length=7, finger_width=1.2, start_with_tab=True)
    b = joints.finger_pattern(length=7, finger_width=1.2, start_with_tab=False)
    assert len(a) == len(b)
    for sa, sb in zip(a, b):
        assert sa.start == pytest.approx(sb.start)
        assert sa.end == pytest.approx(sb.end)
        assert sa.is_tab != sb.is_tab


def test_finger_edge_points_start_and_end_match_endpoints():
    pts = joints.finger_edge_points((0, 0), (5, 0), thickness=0.25, finger_width=1, start_with_tab=True)
    assert pts[0] == (0, 0)
    assert pts[-1] == (5, 0)


def test_finger_edge_points_depth_is_zero_or_thickness():
    p0, p1 = (0, 0), (5, 0)
    thickness = 0.25
    pts = joints.finger_edge_points(p0, p1, thickness=thickness, finger_width=1, start_with_tab=True)
    for x, y in pts:
        assert y == pytest.approx(0, abs=1e-9) or y == pytest.approx(thickness, abs=1e-9)


def test_finger_edge_points_tabs_outward_flips_sign():
    pts_out = joints.finger_edge_points((0, 0), (5, 0), 0.25, 1, True, tabs_outward=True)
    pts_in = joints.finger_edge_points((0, 0), (5, 0), 0.25, 1, True, tabs_outward=False)
    ys_out = [y for _, y in pts_out]
    ys_in = [y for _, y in pts_in]
    assert max(ys_out) > 0
    assert min(ys_in) < 0


def test_finger_edge_points_rejects_degenerate_edge():
    with pytest.raises(ValueError):
        joints.finger_edge_points((1, 1), (1, 1), 0.25, 1, True)


def test_finger_edge_forms_valid_simple_polygon_when_used_as_one_side_of_a_panel():
    # Build a rectangle counter-clockwise: bottom, right, then the top edge (a
    # finger edge) traversed in reverse (4,1)->(0,1), then close back to (0,0).
    top_edge = joints.finger_edge_points((0, 1), (4, 1), thickness=0.25, finger_width=1, start_with_tab=True)
    points = [(0, 0), (4, 0)] + list(reversed(top_edge))
    poly = Polygon(points)
    assert poly.is_valid
    assert poly.area > 4 * 1  # base rectangle area plus protruding tabs


def test_finger_edge_on_diagonal_edge_stays_perpendicular_distance_correct():
    p0, p1 = (0, 0), (3, 4)  # length 5, 3-4-5 triangle
    thickness = 0.5
    pts = joints.finger_edge_points(p0, p1, thickness=thickness, finger_width=1, start_with_tab=True)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    for x, y in pts:
        # perpendicular distance from the p0-p1 line
        vx, vy = x - p0[0], y - p0[1]
        perp = vx * nx + vy * ny
        assert perp == pytest.approx(0, abs=1e-6) or perp == pytest.approx(thickness, abs=1e-6)

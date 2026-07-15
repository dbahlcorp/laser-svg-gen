import pytest

from lib import living_hinge


def test_slits_stay_within_panel_bounds():
    slits = living_hinge.hinge_slits(4.0, 2.0, axis="x", slit_length=0.4, slit_gap=0.06, row_pitch=0.12, margin=0.15)
    assert slits
    for s in slits:
        for x, y in (s.p0, s.p1):
            assert -1e-9 <= x <= 4.0 + 1e-9
            assert -1e-9 <= y <= 2.0 + 1e-9


def test_axis_x_slits_are_vertical():
    slits = living_hinge.hinge_slits(4.0, 2.0, axis="x")
    for s in slits:
        assert s.p0[0] == pytest.approx(s.p1[0])
        assert s.p0[1] != s.p1[1]


def test_axis_y_slits_are_horizontal():
    slits = living_hinge.hinge_slits(4.0, 2.0, axis="y")
    for s in slits:
        assert s.p0[1] == pytest.approx(s.p1[1])
        assert s.p0[0] != s.p1[0]


def test_adjacent_rows_are_staggered():
    slits = living_hinge.hinge_slits(4.0, 2.0, axis="x", slit_length=0.4, slit_gap=0.06, row_pitch=0.5, margin=0.15)
    by_row_x = sorted({round(s.p0[0], 6) for s in slits})
    assert len(by_row_x) >= 2
    row0 = sorted(s.p0[1] for s in slits if round(s.p0[0], 6) == by_row_x[0])
    row1 = sorted(s.p0[1] for s in slits if round(s.p0[0], 6) == by_row_x[1])
    assert row0 != row1


def test_denser_spacing_produces_more_slits():
    sparse = living_hinge.hinge_slits(4.0, 2.0, slit_length=0.4, slit_gap=0.3, row_pitch=0.4)
    dense = living_hinge.hinge_slits(4.0, 2.0, slit_length=0.2, slit_gap=0.05, row_pitch=0.1)
    assert len(dense) > len(sparse)


def test_rejects_nonpositive_dimensions():
    with pytest.raises(ValueError):
        living_hinge.hinge_slits(0, 2.0)
    with pytest.raises(ValueError):
        living_hinge.hinge_slits(4.0, -1.0)


def test_rejects_margin_too_large():
    with pytest.raises(ValueError):
        living_hinge.hinge_slits(1.0, 1.0, margin=0.6)


def test_rejects_invalid_axis():
    with pytest.raises(ValueError):
        living_hinge.hinge_slits(4.0, 2.0, axis="z")


def test_rejects_nonpositive_slit_params():
    with pytest.raises(ValueError):
        living_hinge.hinge_slits(4.0, 2.0, slit_length=0)
    with pytest.raises(ValueError):
        living_hinge.hinge_slits(4.0, 2.0, slit_gap=0)
    with pytest.raises(ValueError):
        living_hinge.hinge_slits(4.0, 2.0, row_pitch=0)

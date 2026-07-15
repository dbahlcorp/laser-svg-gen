import pytest

from lib import registration, shapes


def test_registration_holes_count_and_placement():
    holes = registration.registration_holes(sheet_w=12, sheet_h=10, hole_d=0.125, margin=0.25)
    assert len(holes) == 4
    for h in holes:
        minx, miny, maxx, maxy = h.bounds
        assert minx >= 0 and miny >= 0
        assert maxx <= 12 and maxy <= 10


def test_registration_holes_rejects_margin_too_large():
    with pytest.raises(ValueError):
        registration.registration_holes(sheet_w=1, sheet_h=1, margin=1)


def test_registration_holes_rejects_bad_hole_diameter():
    with pytest.raises(ValueError):
        registration.registration_holes(sheet_w=10, sheet_h=10, hole_d=0)


def test_tally_marks_count_matches_layer_index_plus_one():
    assert len(registration.tally_marks(0, 10, 10)) == 1
    assert len(registration.tally_marks(2, 10, 10)) == 3


def test_tally_marks_rejects_negative_layer_index():
    with pytest.raises(ValueError):
        registration.tally_marks(-1, 10, 10)


def test_registration_holes_do_not_collide_with_unrelated_cut_geometry():
    holes = registration.registration_holes(sheet_w=12, sheet_h=10, hole_d=0.125, margin=0.25)
    # a design feature safely in the middle of the sheet, away from the corners
    center_feature = shapes.circle(6, 5, 2)
    assert not registration.collides_with_any(center_feature, holes)


def test_collides_with_any_detects_overlap():
    holes = registration.registration_holes(sheet_w=12, sheet_h=10, hole_d=0.125, margin=0.25)
    overlapping = shapes.circle(0.25, 0.25, 1)  # centered right on one reg hole
    assert registration.collides_with_any(overlapping, holes)


def test_collides_with_any_false_when_far_apart():
    holes = registration.registration_holes(sheet_w=12, sheet_h=10, hole_d=0.125, margin=0.25)
    far_away = shapes.circle(6, 5, 0.1)
    assert not registration.collides_with_any(far_away, holes)

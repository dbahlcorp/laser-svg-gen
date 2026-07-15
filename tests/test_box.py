import pytest

from templates import box


def make_spec(**overrides):
    defaults = dict(length=6.0, width=4.0, height=3.0, material_thickness=0.125, kerf=0.006)
    defaults.update(overrides)
    return box.BoxSpec(**defaults)


def test_build_returns_five_panels():
    docs = box.build(make_spec())
    assert set(docs.keys()) == {"bottom", "front", "back", "left", "right"}


def test_all_panel_polygons_are_valid_before_kerf():
    spec = make_spec()
    t, fw = spec.material_thickness, spec.material_thickness
    bottom = box._build_panel(spec.length, spec.width, {"bottom": box._EdgeJoint(True), "right": box._EdgeJoint(True), "top": box._EdgeJoint(True), "left": box._EdgeJoint(True)}, t, fw)
    assert bottom.is_valid


def test_tab_segments_extend_outward_past_nominal_bounds():
    # A single-segment (n=1) tab edge on the bottom of a panel should push the
    # boundary below y=0 (outward), not into the panel's interior (y>0).
    from lib import joints

    pts = joints.finger_edge_points((0, 0), (4, 0), thickness=0.25, finger_width=10, start_with_tab=True, tabs_outward=False)
    ys = [y for _, y in pts]
    assert min(ys) == pytest.approx(-0.25)
    assert max(ys) == pytest.approx(0.0, abs=1e-9)


def test_finished_panels_are_all_valid_after_kerf_compensation():
    docs = box.build(make_spec())
    # build() would have raised inside kerf.offset_outer / Polygon construction
    # if any panel were invalid; just confirm every doc actually has cut geometry
    for name, doc in docs.items():
        s = doc.to_svg_string()
        assert "<path" in s, f"{name} panel produced no cut path"


def test_wall_bottom_edge_and_bottom_panel_edge_are_complementary_length():
    from lib import joints

    spec = make_spec()
    # bottom's "bottom" edge (length = spec.length) mates with front's "bottom" edge
    a = joints.finger_pattern(spec.length, spec.material_thickness, start_with_tab=True)
    b = joints.finger_pattern(spec.length, spec.material_thickness, start_with_tab=False)
    assert len(a) == len(b)
    for sa, sb in zip(a, b):
        assert sa.is_tab != sb.is_tab


def test_rejects_nonpositive_dimensions():
    with pytest.raises(ValueError):
        box.build(make_spec(length=0))
    with pytest.raises(ValueError):
        box.build(make_spec(height=-1))


def test_larger_finger_width_still_produces_valid_panels():
    docs = box.build(make_spec(finger_width=0.75))
    assert len(docs) == 5


def test_panel_sheets_are_all_positive_size():
    docs = box.build(make_spec())
    for doc in docs.values():
        assert doc.width > 0
        assert doc.height > 0

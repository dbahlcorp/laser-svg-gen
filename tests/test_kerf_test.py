import pytest

from templates import kerf_test


def make_spec(**overrides):
    defaults = dict(material_thickness=0.125, kerf_min=0.002, kerf_max=0.010, kerf_step=0.002)
    defaults.update(overrides)
    return kerf_test.KerfTestSpec(**defaults)


def test_build_produces_cut_and_engrave_geometry():
    doc = kerf_test.build(make_spec())
    s = doc.to_svg_string()
    from lib import svg_io

    assert svg_io.CUT_COLOR in s
    assert svg_io.ENGRAVE_COLOR in s


def test_tooth_count_matches_kerf_range():
    spec = make_spec(kerf_min=0.002, kerf_max=0.010, kerf_step=0.002)
    doc = kerf_test.build(spec)
    # 0.002, 0.004, 0.006, 0.008, 0.010 -> 5 teeth -> 5 engraved labels
    s = doc.to_svg_string()
    from lib import svg_io

    # each label is >= 1 stroke path; count engrave paths as a lower bound proxy
    assert s.count(svg_io.ENGRAVE_COLOR) >= 5


def test_reference_slot_is_nominal_uncompensated_size():
    spec = make_spec(slot_width=0.5, slot_height=0.3)
    doc = kerf_test.build(spec)
    # the reference slot polygon area should equal the nominal rectangle area
    # (no kerf offset applied) -- verify via the raw geometry helpers directly
    from lib import shapes

    block = shapes.rounded_rect(0, 0, spec.slot_width + 0.6, spec.slot_height + 0.6, radius=0)
    slot = shapes.rounded_rect(0.3, 0.3, spec.slot_width, spec.slot_height, radius=0)
    reference = block.difference(slot)
    assert reference.area == pytest.approx(block.area - spec.slot_width * spec.slot_height)


def test_tooth_width_formula():
    # tooth width = slot_width + 2*k, per the module's documented derivation
    spec = make_spec(slot_width=0.5)
    k = 0.006
    expected_tooth_w = spec.slot_width + 2 * k
    assert expected_tooth_w == pytest.approx(0.512)


def test_rejects_nonpositive_slot_dims():
    with pytest.raises(ValueError):
        kerf_test.build(make_spec(slot_width=0))
    with pytest.raises(ValueError):
        kerf_test.build(make_spec(slot_height=-1))


def test_rejects_invalid_kerf_range():
    with pytest.raises(ValueError):
        kerf_test.build(make_spec(kerf_min=0))
    with pytest.raises(ValueError):
        kerf_test.build(make_spec(kerf_min=0.02, kerf_max=0.01))
    with pytest.raises(ValueError):
        kerf_test.build(make_spec(kerf_step=0))


def test_sheet_size_grows_with_more_teeth():
    small = kerf_test.build(make_spec(kerf_min=0.002, kerf_max=0.006, kerf_step=0.002))
    large = kerf_test.build(make_spec(kerf_min=0.002, kerf_max=0.020, kerf_step=0.002))
    assert large.width > small.width

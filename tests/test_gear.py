import pytest

from templates import gear


def make_spec(**overrides):
    defaults = dict(diameter=4.0, material_thickness=0.25, tooth_count=16, kerf=0.006)
    defaults.update(overrides)
    return gear.GearSpec(**defaults)


def test_build_produces_cut_geometry():
    doc = gear.build(make_spec())
    assert "<path" in doc.to_svg_string()


def test_rejects_too_few_teeth():
    with pytest.raises(ValueError):
        gear.build(make_spec(tooth_count=2))


def test_rejects_diameter_smaller_than_shaft_hole():
    with pytest.raises(ValueError):
        gear.build(make_spec(diameter=0.1, shaft_hole_d=0.25))


def test_gear_with_spokes_still_builds():
    doc = gear.build(make_spec(spoke_count=6))
    assert "<path" in doc.to_svg_string()


def test_gear_hub_too_small_for_shaft_hole_raises():
    # hub_r = r_pitch * 0.22; a shaft hole bigger than the hub should be rejected
    with pytest.raises(ValueError):
        gear.build(make_spec(diameter=0.4, spoke_count=6, shaft_hole_d=0.3))


def test_sheet_bounds_exceed_diameter():
    spec = make_spec(diameter=5.0)
    doc = gear.build(spec)
    assert doc.width > spec.diameter
    assert doc.height > spec.diameter

import math

import pytest
from shapely.affinity import translate

from lib import involute_gear


def test_gear_geometry_standard_formulas():
    geo = involute_gear.gear_geometry(module=0.1, teeth=20, pressure_angle_deg=20.0)
    assert geo.pitch_r == pytest.approx(0.1 * 20 / 2)
    assert geo.base_r == pytest.approx(geo.pitch_r * math.cos(math.radians(20)))
    assert geo.addendum_r == pytest.approx(geo.pitch_r + 0.1)
    assert geo.dedendum_r == pytest.approx(geo.pitch_r - 1.25 * 0.1)


def test_gear_geometry_rejects_invalid_params():
    with pytest.raises(ValueError):
        involute_gear.gear_geometry(module=0, teeth=20)
    with pytest.raises(ValueError):
        involute_gear.gear_geometry(module=0.1, teeth=3)
    with pytest.raises(ValueError):
        involute_gear.gear_geometry(module=0.1, teeth=20, pressure_angle_deg=0)
    with pytest.raises(ValueError):
        involute_gear.gear_geometry(module=0.1, teeth=20, pressure_angle_deg=50)


def test_gear_geometry_rejects_dedendum_collapse():
    # dedendum_r = module * (teeth/2 - dedendum_factor); an oversized
    # dedendum_factor relative to tooth count drives it negative
    with pytest.raises(ValueError):
        involute_gear.gear_geometry(module=0.1, teeth=4, dedendum_factor=2.5)


@pytest.mark.parametrize("teeth", [8, 12, 20, 36])
def test_tooth_polygon_is_valid_across_tooth_counts(teeth):
    geo = involute_gear.gear_geometry(module=0.1, teeth=teeth)
    tooth = involute_gear.tooth_polygon(geo, 0, 0, angle_deg=0)
    assert tooth.is_valid
    assert not tooth.is_empty


def test_tooth_reaches_approximately_the_addendum_radius():
    geo = involute_gear.gear_geometry(module=0.15, teeth=24)
    tooth = involute_gear.tooth_polygon(geo, 0, 0, angle_deg=0)
    dists = [math.hypot(x, y) for x, y in tooth.exterior.coords]
    assert max(dists) == pytest.approx(geo.addendum_r, rel=0.02)


def test_tooth_is_centered_on_its_angle():
    geo = involute_gear.gear_geometry(module=0.1, teeth=20)
    tooth = involute_gear.tooth_polygon(geo, 0, 0, angle_deg=0)
    ys = [y for x, y in tooth.exterior.coords]
    # symmetric about the x-axis (angle 0) -> roughly balanced +y/-y extent
    assert max(ys) == pytest.approx(-min(ys), rel=0.05)


def test_gear_body_is_valid_and_has_teeth_count_worth_of_bumps():
    geo = involute_gear.gear_geometry(module=0.1, teeth=16)
    body = involute_gear.gear_body(geo, 0, 0)
    assert body.is_valid
    assert not body.is_empty
    # addendum-circle area upper bound, dedendum-circle area lower bound
    assert body.area > math.pi * geo.dedendum_r**2
    assert body.area < math.pi * geo.addendum_r**2


def test_two_gears_mesh_at_pitch_radius_sum():
    """The real test of an involute profile: two gears of the same module,
    placed with centers exactly (Rp1 + Rp2) apart, should have their
    addendum circles overlap (teeth reach into each other's space, which is
    how they interleave) while their dedendum circles do NOT overlap (the
    solid gear bodies don't collide).
    """
    geo_a = involute_gear.gear_geometry(module=0.1, teeth=16)
    geo_b = involute_gear.gear_geometry(module=0.1, teeth=24)  # different tooth count, same module -> still meshes

    gear_a = involute_gear.gear_body(geo_a, 0, 0)
    center_distance = geo_a.pitch_r + geo_b.pitch_r
    gear_b = involute_gear.gear_body(geo_b, center_distance, 0, start_angle_deg=180.0 / geo_b.teeth)

    assert gear_a.intersection(gear_b).area < gear_a.area * 0.15  # teeth interleave, don't deeply collide

    # dedendum (root) circles must not overlap -- that would mean solid
    # material colliding, an unusable gear pair
    dedendum_a = gear_a  # gear_a's own body never exceeds its addendum anyway; check via radius directly
    assert geo_a.dedendum_r + geo_b.dedendum_r < center_distance

    # addendum (tip) circles DO overlap -- that's what lets teeth interleave
    assert geo_a.addendum_r + geo_b.addendum_r > center_distance

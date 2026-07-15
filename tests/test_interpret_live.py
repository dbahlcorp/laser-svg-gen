"""Live smoke tests against the real Claude API. Skipped unless ANTHROPIC_API_KEY
(or another credential source the SDK resolves) is available -- run manually
with `pytest tests/test_interpret_live.py -v` to validate real descriptions,
per the project plan's "validate against a handful of real descriptions"
milestone-3 step.
"""
import os

import pytest

from interpret.interpret import dispatch, interpret

pytestmark = pytest.mark.skipif(
    not os.environ.get("ANTHROPIC_API_KEY"),
    reason="requires a live Claude API credential (ANTHROPIC_API_KEY)",
)


def test_gear_clock_description_dispatches_to_clock_template():
    spec = interpret("11 inch gear clock, 5 layers, 1/4 inch acrylic")
    assert spec.template == "clock"
    assert spec.dimensions["diameter"] == pytest.approx(11.0, abs=0.5)
    assert spec.material_thickness == pytest.approx(0.25, abs=0.05)
    assert spec.layer_count == 5


def test_box_description_dispatches_to_box_template():
    spec = interpret("a jewelry box, 6x4x3 inches, 1/8 inch plywood")
    assert spec.template == "box"
    assert spec.dimensions["length"] == pytest.approx(6.0, abs=0.5)
    assert spec.dimensions["width"] == pytest.approx(4.0, abs=0.5)
    assert spec.dimensions["height"] == pytest.approx(3.0, abs=0.5)


def test_jewelry_box_with_hinged_lid_sets_lid_style_param():
    spec = interpret("a jewelry box with a hinged lid, 6x4x3 inches, 1/8 inch plywood")
    assert spec.template == "box"
    assert spec.style_params.get("lid") is True


def test_clock_with_roman_numerals_sets_numeral_style():
    spec = interpret("11 inch gear clock with roman numerals, 5 layers, 1/4 inch acrylic")
    assert spec.template == "clock"
    assert spec.style_params.get("numeral_style") == "roman"


def test_gear_description_dispatches_to_gear_template():
    spec = interpret("a 4 inch diameter gear with 16 teeth, 1/4 inch acrylic")
    assert spec.template == "gear"
    assert spec.dimensions["diameter"] == pytest.approx(4.0, abs=0.5)


def test_unmatched_request_falls_back_to_custom():
    spec = interpret("a wall-mounted hexagonal honeycomb shelf unit, 1/4 inch plywood")
    assert spec.template == "custom"
    assert spec.notes


def test_lake_ontario_relief_map_dispatches_to_bathymetry_template():
    spec = interpret("a layered relief map of Lake Ontario, 6 layers, 1/8 inch plywood")
    assert spec.template == "bathymetry"
    # loose bounds -- this is the LLM's own geographic recall, not a lookup
    assert 42.0 <= spec.dimensions["south"] <= 44.5
    assert 43.0 <= spec.dimensions["north"] <= 45.5
    assert -81.0 <= spec.dimensions["west"] <= -77.0
    assert -78.5 <= spec.dimensions["east"] <= -75.0


def test_small_pond_relief_map_flags_resolution_caveat_in_notes():
    spec = interpret("a layered relief map of a small farm pond behind my house, 1/8 inch plywood")
    assert spec.template == "bathymetry"
    assert spec.notes  # should flag the ~450m grid won't resolve a small pond


@pytest.mark.skipif(
    not os.environ.get("OPENTOPO_API_KEY"),
    reason="requires a live OpenTopography API credential (OPENTOPO_API_KEY)",
)
def test_lake_ontario_relief_map_builds_end_to_end():
    spec = interpret("a layered relief map of Lake Ontario, 6 layers, 1/8 inch plywood")
    assert spec.template == "bathymetry"
    docs = dispatch(spec)
    assert len(docs) >= 2
    sizes = [doc.width * doc.height for doc in docs]
    assert sizes == sorted(sizes)  # deepest layer smallest -> shoreline largest


def test_custom_composition_builds_a_valid_design_for_an_unmatched_request():
    spec = interpret("a wall-mounted hexagonal honeycomb shelf unit, 1/4 inch plywood")
    assert spec.template == "custom"
    doc = dispatch(
        spec,
        allow_custom=True,
        description="a wall-mounted hexagonal honeycomb shelf unit, 1/4 inch plywood",
    )
    assert "<path" in doc.to_svg_string()

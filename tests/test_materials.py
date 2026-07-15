import pytest

from lib import materials


def test_resolve_thickness_known_preset():
    assert materials.resolve_thickness("1/4in plywood") == pytest.approx(0.220)


def test_resolve_thickness_case_and_whitespace_insensitive():
    assert materials.resolve_thickness("  1/4IN Plywood  ") == pytest.approx(0.220)


def test_resolve_thickness_unknown_raises_with_available_list():
    with pytest.raises(KeyError, match="1/4in plywood"):
        materials.resolve_thickness("bogus material")


def test_caveat_for_nominal_value_flags_it():
    note = materials.caveat_for(0.25)
    assert note is not None
    assert "0.220" in note or "1/4in plywood" in note


def test_caveat_for_measured_value_returns_none():
    # a precise, non-round measured value shouldn't match any nominal label
    assert materials.caveat_for(0.2183) is None


def test_caveat_for_actual_preset_value_returns_none():
    # already using the typical *actual* thickness -- no caveat needed
    assert materials.caveat_for(0.220) is None


def test_all_presets_have_actual_thickness_close_to_nominal():
    # sanity check on the table itself: actual should never be wildly off nominal
    for name, (nominal, actual) in materials.PRESETS.items():
        assert nominal > 0
        assert actual > 0
        assert abs(nominal - actual) < nominal * 0.25, name

import pytest

from templates import clock


def make_spec(**overrides):
    defaults = dict(diameter=11.0, material_thickness=0.25, layer_count=5, kerf=0.006)
    defaults.update(overrides)
    return clock.ClockSpec(**defaults)


def test_build_returns_one_doc_per_layer():
    docs = clock.build(make_spec(layer_count=5))
    assert len(docs) == 5


def test_every_layer_has_cut_geometry():
    docs = clock.build(make_spec())
    for doc in docs:
        assert "<path" in doc.to_svg_string()


def test_face_layer_has_engraved_hour_ticks():
    docs = clock.build(make_spec(num_hour_marks=12))
    face = docs[-1]
    s = face.to_svg_string()
    from lib import svg_io

    assert s.count(svg_io.ENGRAVE_COLOR) >= 12


def test_rejects_too_few_layers():
    with pytest.raises(ValueError):
        clock.build(make_spec(layer_count=1))


def test_rejects_diameter_smaller_than_center_hole():
    with pytest.raises(ValueError):
        clock.build(make_spec(diameter=0.1, center_hole_d=0.315))


def test_minimum_two_layer_clock_still_builds():
    docs = clock.build(make_spec(layer_count=2))
    assert len(docs) == 2


def test_sheet_bounds_contain_the_whole_disc():
    spec = make_spec(diameter=8.0)
    docs = clock.build(spec)
    for doc in docs:
        assert doc.width >= spec.diameter
        assert doc.height >= spec.diameter


def test_to_roman_known_values():
    assert clock._to_roman(1) == "I"
    assert clock._to_roman(4) == "IV"
    assert clock._to_roman(9) == "IX"
    assert clock._to_roman(12) == "XII"
    assert clock._to_roman(40) == "XL"


def test_to_roman_rejects_nonpositive():
    with pytest.raises(ValueError):
        clock._to_roman(0)


def test_arabic_numeral_style_engraves_more_paths_than_ticks():
    ticks_face = clock.build(make_spec(numeral_style="ticks"))[-1]
    arabic_face = clock.build(make_spec(numeral_style="arabic"))[-1]
    ticks_paths = ticks_face.to_svg_string().count("<path")
    arabic_paths = arabic_face.to_svg_string().count("<path")
    # multi-stroke digits (e.g. "10", "11", "12") produce more stroke paths
    # than a single straight tick line per hour
    assert arabic_paths > ticks_paths


def test_roman_numeral_style_builds_without_error():
    docs = clock.build(make_spec(numeral_style="roman"))
    face = docs[-1]
    assert "<path" in face.to_svg_string()

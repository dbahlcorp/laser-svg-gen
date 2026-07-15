import pytest

from lib import shapes, svg_io


def test_svg_document_rejects_invalid_unit():
    with pytest.raises(ValueError):
        svg_io.SVGDocument(10, 10, unit="px")


def test_svg_document_rejects_nonpositive_dimensions():
    with pytest.raises(ValueError):
        svg_io.SVGDocument(0, 10)
    with pytest.raises(ValueError):
        svg_io.SVGDocument(10, -1)


def test_cut_geometry_empty_when_nothing_added():
    doc = svg_io.SVGDocument(5, 5)
    assert doc.cut_geometry.is_empty


def test_cut_geometry_tracks_add_cut_calls():
    doc = svg_io.SVGDocument(5, 5)
    doc.add_cut(shapes.circle(2, 2, 1))
    assert not doc.cut_geometry.is_empty
    assert doc.cut_geometry.area == pytest.approx(shapes.circle(2, 2, 1).area)


def test_cut_geometry_unions_multiple_add_cut_calls():
    doc = svg_io.SVGDocument(5, 5)
    doc.add_cut(shapes.circle(1, 1, 0.5))
    doc.add_cut(shapes.circle(3, 3, 0.5))
    combined = doc.cut_geometry
    assert combined.area == pytest.approx(shapes.circle(1, 1, 0.5).area + shapes.circle(3, 3, 0.5).area)


def test_cut_geometry_ignores_engrave_and_stroke_calls():
    doc = svg_io.SVGDocument(5, 5)
    doc.add_engrave(shapes.circle(1, 1, 0.5))
    doc.add_engrave_stroke([(0, 0), (1, 1)])
    doc.add_cut_stroke([(0, 0), (1, 1)])
    assert doc.cut_geometry.is_empty


def test_to_svg_string_has_matching_units_and_viewbox():
    doc = svg_io.SVGDocument(11, 8.5, unit="in")
    s = doc.to_svg_string()
    assert 'width="11in"' in s
    assert 'height="8.5in"' in s
    assert 'viewBox="0 0 11 8.5"' in s


def test_add_cut_uses_red_and_add_engrave_uses_blue():
    doc = svg_io.SVGDocument(5, 5)
    doc.add_cut(shapes.circle(2, 2, 1))
    doc.add_engrave(shapes.circle(2, 2, 0.5))
    s = doc.to_svg_string()
    assert svg_io.CUT_COLOR in s
    assert svg_io.ENGRAVE_COLOR in s
    assert 'fill="none"' in s


def test_add_cut_skips_empty_geometry():
    from shapely.geometry import Polygon

    doc = svg_io.SVGDocument(5, 5)
    doc.add_cut(Polygon())
    assert doc.to_svg_string().count("<path") == 0


def test_geometry_to_path_d_ring_has_two_subpaths_for_the_hole():
    ring = shapes.ring(0, 0, inner_r=1, outer_r=2)
    d = svg_io.geometry_to_path_d(ring)
    assert d.count("M ") == 2


def test_geometry_to_path_d_rejects_empty_geometry():
    from shapely.geometry import Polygon

    with pytest.raises(ValueError):
        svg_io.geometry_to_path_d(Polygon())


def test_add_engrave_stroke_requires_at_least_two_points():
    doc = svg_io.SVGDocument(5, 5)
    with pytest.raises(ValueError):
        doc.add_engrave_stroke([(0, 0)])


def test_add_engrave_stroke_renders_polyline():
    doc = svg_io.SVGDocument(5, 5)
    doc.add_engrave_stroke([(0, 0), (1, 1), (2, 0)])
    s = doc.to_svg_string()
    assert svg_io.ENGRAVE_COLOR in s
    assert "M 0.000000,0.000000" in s


def test_add_cut_stroke_requires_at_least_two_points():
    doc = svg_io.SVGDocument(5, 5)
    with pytest.raises(ValueError):
        doc.add_cut_stroke([(0, 0)])


def test_add_cut_stroke_renders_polyline_in_cut_color():
    doc = svg_io.SVGDocument(5, 5)
    doc.add_cut_stroke([(0, 0), (1, 1)])
    s = doc.to_svg_string()
    assert svg_io.CUT_COLOR in s
    assert svg_io.ENGRAVE_COLOR not in s
    assert "M 0.000000,0.000000" in s


def test_save_layers_writes_expected_filenames(tmp_path):
    docs = [svg_io.SVGDocument(5, 5) for _ in range(3)]
    for d in docs:
        d.add_cut(shapes.circle(2.5, 2.5, 1))
    base = str(tmp_path / "clock.svg")
    paths = svg_io.save_layers(docs, base)
    assert len(paths) == 3
    assert paths[0].endswith("clock_layer1.svg")
    assert paths[2].endswith("clock_layer3.svg")
    for p in paths:
        assert (tmp_path / p.split("\\")[-1].split("/")[-1]).exists()

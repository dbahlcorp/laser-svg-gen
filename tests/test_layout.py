import pytest
from shapely.geometry import Point, box

from lib import layout


def test_single_part_fits_on_one_sheet():
    parts = [("a", box(0, 0, 2, 1))]
    nested = layout.nest_parts(parts, sheet_w=12, sheet_h=12)
    assert len(nested) == 1
    assert nested[0].sheet_index == 0
    assert not nested[0].rotated


def test_parts_stay_within_sheet_bounds():
    parts = [(f"p{i}", box(0, 0, 2, 1.5)) for i in range(6)]
    nested = layout.nest_parts(parts, sheet_w=12, sheet_h=12, spacing=0.25)
    for part in nested:
        minx, miny, maxx, maxy = part.geometry.bounds
        assert minx >= 0
        assert miny >= 0
        assert maxx <= 12
        assert maxy <= 12


def test_parts_do_not_overlap():
    parts = [(f"p{i}", box(0, 0, 3, 2)) for i in range(8)]
    nested = layout.nest_parts(parts, sheet_w=12, sheet_h=12, spacing=0.25)
    by_sheet: dict[int, list] = {}
    for part in nested:
        by_sheet.setdefault(part.sheet_index, []).append(part.geometry)
    for geoms in by_sheet.values():
        for i, a in enumerate(geoms):
            for b in geoms[i + 1:]:
                assert a.intersection(b).area == pytest.approx(0, abs=1e-9)


def test_overflow_spills_onto_a_second_sheet():
    # 12x12 sheet; parts sized so only ~4 fit per sheet with 0.25 spacing
    parts = [(f"p{i}", box(0, 0, 5, 5)) for i in range(6)]
    nested = layout.nest_parts(parts, sheet_w=12, sheet_h=12, spacing=0.25)
    sheet_indices = {p.sheet_index for p in nested}
    assert len(sheet_indices) > 1


def test_part_wider_than_sheet_is_rotated_to_fit():
    # 10 wide x 2 tall doesn't fit a 6x12 sheet naturally, but does rotated
    parts = [("wide", box(0, 0, 10, 2))]
    nested = layout.nest_parts(parts, sheet_w=6, sheet_h=12, spacing=0.25, allow_rotation=True)
    assert nested[0].rotated
    minx, miny, maxx, maxy = nested[0].geometry.bounds
    assert (maxx - minx) <= 6
    assert (maxy - miny) <= 12


def test_part_that_cannot_fit_even_rotated_raises():
    parts = [("huge", box(0, 0, 20, 20))]
    with pytest.raises(ValueError):
        layout.nest_parts(parts, sheet_w=12, sheet_h=12)


def test_rotation_disabled_raises_instead_of_rotating():
    parts = [("wide", box(0, 0, 10, 2))]
    with pytest.raises(ValueError):
        layout.nest_parts(parts, sheet_w=6, sheet_h=12, allow_rotation=False)


def test_rejects_nonpositive_sheet_dims():
    with pytest.raises(ValueError):
        layout.nest_parts([("a", box(0, 0, 1, 1))], sheet_w=0, sheet_h=12)


def test_rejects_spacing_too_large_for_sheet():
    with pytest.raises(ValueError):
        layout.nest_parts([("a", box(0, 0, 1, 1))], sheet_w=1, sheet_h=1, spacing=1)


def test_build_nested_sheets_produces_expected_doc_count():
    parts = [(f"p{i}", box(0, 0, 5, 5)) for i in range(6)]
    nested = layout.nest_parts(parts, sheet_w=12, sheet_h=12, spacing=0.25)
    docs = layout.build_nested_sheets(nested, sheet_w=12, sheet_h=12)
    n_sheets = max(p.sheet_index for p in nested) + 1
    assert len(docs) == n_sheets
    for doc in docs:
        assert doc.width == 12
        assert doc.height == 12
        assert "<path" in doc.to_svg_string()


def test_build_nested_sheets_empty_input_returns_empty_list():
    assert layout.build_nested_sheets([], sheet_w=12, sheet_h=12) == []


# -- nest_parts_shape_aware -------------------------------------------------

def _ring(cx, cy, inner_r, outer_r):
    return Point(cx, cy).buffer(outer_r).difference(Point(cx, cy).buffer(inner_r))


def test_shape_aware_nests_small_part_inside_a_rings_hole():
    # a ring whose hole is big enough to fully contain a small square --
    # bounding-box packing could NEVER place these on overlapping boxes,
    # since a ring's own bounding box covers its hole too.
    ring = _ring(6, 6, inner_r=4, outer_r=5)
    small = box(4.5, 4.5, 7.5, 7.5)  # 3x3, fits inside the inner_r=4 hole around (6,6)

    parts = [("ring", ring), ("small", small)]
    nested = layout.nest_parts_shape_aware(parts, sheet_w=12, sheet_h=12, spacing=0.1, grid_step=0.25)

    assert len(nested) == 2
    assert {p.sheet_index for p in nested} == {0}  # both fit on one sheet

    by_name = {p.name: p.geometry for p in nested}
    # the two nested (translated) shapes must not actually overlap
    assert by_name["ring"].intersection(by_name["small"]).area == pytest.approx(0, abs=1e-6)

    # and their *bounding boxes* DO overlap -- proving this used real shape
    # geometry, not a bounding-box check, to find a valid placement
    rminx, rminy, rmaxx, rmaxy = by_name["ring"].bounds
    sminx, sminy, smaxx, smaxy = by_name["small"].bounds
    bbox_overlap = not (smaxx < rminx or sminx > rmaxx or smaxy < rminy or sminy > rmaxy)
    assert bbox_overlap


def test_shape_aware_parts_do_not_overlap():
    parts = [(f"p{i}", box(0, 0, 2, 2)) for i in range(10)]
    nested = layout.nest_parts_shape_aware(parts, sheet_w=12, sheet_h=12, spacing=0.25, grid_step=0.5)
    by_sheet: dict[int, list] = {}
    for part in nested:
        by_sheet.setdefault(part.sheet_index, []).append(part.geometry)
    for geoms in by_sheet.values():
        for i, a in enumerate(geoms):
            for b in geoms[i + 1:]:
                assert a.intersection(b).area == pytest.approx(0, abs=1e-6)


def test_shape_aware_parts_stay_within_sheet_bounds():
    parts = [(f"p{i}", box(0, 0, 2, 1.5)) for i in range(5)]
    nested = layout.nest_parts_shape_aware(parts, sheet_w=10, sheet_h=10, spacing=0.25, grid_step=0.5)
    for part in nested:
        minx, miny, maxx, maxy = part.geometry.bounds
        assert minx >= 0
        assert miny >= 0
        assert maxx <= 10
        assert maxy <= 10


def test_shape_aware_overflow_spills_onto_a_second_sheet():
    parts = [(f"p{i}", box(0, 0, 5, 5)) for i in range(6)]
    nested = layout.nest_parts_shape_aware(parts, sheet_w=12, sheet_h=12, spacing=0.25, grid_step=0.5)
    assert len({p.sheet_index for p in nested}) > 1


def test_shape_aware_rotates_a_part_that_only_fits_that_way():
    parts = [("wide", box(0, 0, 10, 2))]
    nested = layout.nest_parts_shape_aware(parts, sheet_w=6, sheet_h=12, spacing=0.25, grid_step=0.5)
    assert nested[0].rotated
    minx, miny, maxx, maxy = nested[0].geometry.bounds
    assert (maxx - minx) <= 6
    assert (maxy - miny) <= 12


def test_shape_aware_rejects_part_that_cannot_fit_at_all():
    with pytest.raises(ValueError):
        layout.nest_parts_shape_aware([("huge", box(0, 0, 20, 20))], sheet_w=12, sheet_h=12)


def test_shape_aware_rejects_nonpositive_sheet_dims():
    with pytest.raises(ValueError):
        layout.nest_parts_shape_aware([("a", box(0, 0, 1, 1))], sheet_w=0, sheet_h=12)


def test_shape_aware_rejects_spacing_too_large():
    with pytest.raises(ValueError):
        layout.nest_parts_shape_aware([("a", box(0, 0, 1, 1))], sheet_w=1, sheet_h=1, spacing=1)


def test_shape_aware_rejects_nonpositive_grid_step():
    with pytest.raises(ValueError):
        layout.nest_parts_shape_aware([("a", box(0, 0, 1, 1))], sheet_w=12, sheet_h=12, grid_step=0)


def test_shape_aware_output_is_compatible_with_build_nested_sheets():
    parts = [(f"p{i}", box(0, 0, 3, 3)) for i in range(4)]
    nested = layout.nest_parts_shape_aware(parts, sheet_w=12, sheet_h=12, spacing=0.25, grid_step=0.5)
    docs = layout.build_nested_sheets(nested, sheet_w=12, sheet_h=12)
    assert len(docs) == max(p.sheet_index for p in nested) + 1
    for doc in docs:
        assert "<path" in doc.to_svg_string()

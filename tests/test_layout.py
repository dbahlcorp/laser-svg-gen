import pytest
from shapely.geometry import box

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

import pytest

from interpret.custom import CustomDesign, CustomOp, TextOp, build, validate


def simple_design(**overrides) -> CustomDesign:
    defaults = dict(
        width=4.0,
        height=4.0,
        material_thickness=0.125,
        cut_ops=[CustomOp(shape="circle", cx=2.0, cy=2.0, r=1.5)],
    )
    defaults.update(overrides)
    return CustomDesign(**defaults)


def test_valid_design_passes_validation():
    validate(simple_design())  # should not raise


def test_build_produces_cut_geometry():
    doc = build(simple_design())
    assert "<path" in doc.to_svg_string()


def test_ring_op_builds_correctly():
    design = simple_design(
        cut_ops=[CustomOp(shape="ring", cx=2.0, cy=2.0, inner_r=1.0, outer_r=1.8)],
    )
    doc = build(design)
    assert "<path" in doc.to_svg_string()


def test_subtract_op_cuts_a_hole():
    design = simple_design(
        cut_ops=[
            CustomOp(shape="circle", cx=2.0, cy=2.0, r=1.8, mode="add"),
            CustomOp(shape="circle", cx=2.0, cy=2.0, r=0.5, mode="subtract"),
        ],
    )
    doc = build(design)
    assert "<path" in doc.to_svg_string()


def test_first_op_cannot_be_subtract():
    design = simple_design(
        cut_ops=[CustomOp(shape="circle", cx=2.0, cy=2.0, r=1.0, mode="subtract")],
    )
    with pytest.raises(ValueError, match="first cut_op"):
        validate(design)


def test_rejects_negative_radius():
    design = simple_design(
        cut_ops=[CustomOp(shape="circle", cx=2.0, cy=2.0, r=-1.0)],
    )
    with pytest.raises(ValueError, match="negative"):
        validate(design)


def test_rejects_shape_exceeding_sheet_bounds():
    design = simple_design(
        width=4.0, height=4.0,
        cut_ops=[CustomOp(shape="circle", cx=2.0, cy=2.0, r=10.0)],
    )
    with pytest.raises(ValueError, match="outside"):
        validate(design)


def test_rejects_no_cut_ops():
    # has *some* ops (an engrave_op), just no cut_ops -- this is the
    # specific "nothing would be cut" case, distinct from a fully empty design
    design = simple_design(cut_ops=[], engrave_ops=[CustomOp(shape="circle", cx=2.0, cy=2.0, r=0.5)])
    with pytest.raises(ValueError, match="no cut_ops"):
        validate(design)


def test_rejects_fully_empty_design():
    design = simple_design(cut_ops=[])
    with pytest.raises(ValueError, match="no operations at all"):
        validate(design)


def test_rejects_dimensions_out_of_sane_range():
    with pytest.raises(ValueError, match="width"):
        validate(simple_design(width=0.01))
    with pytest.raises(ValueError, match="height"):
        validate(simple_design(height=1000.0))


def test_rejects_material_thickness_out_of_range():
    with pytest.raises(ValueError, match="material_thickness"):
        validate(simple_design(material_thickness=10.0))


def test_rejects_kerf_out_of_range():
    with pytest.raises(ValueError, match="kerf"):
        validate(simple_design(kerf=1.0))


def test_rejects_too_many_ops():
    ops = [CustomOp(shape="circle", cx=2.0, cy=2.0, r=0.05) for _ in range(101)]
    design = simple_design(cut_ops=ops)
    with pytest.raises(ValueError, match="too many operations"):
        validate(design)


def test_rejects_polygon_with_too_few_sides():
    design = simple_design(
        cut_ops=[CustomOp(shape="regular_polygon", cx=2.0, cy=2.0, r=1.0, n_sides=2)],
    )
    with pytest.raises(ValueError, match="n_sides"):
        validate(design)


def test_rejects_missing_required_field_for_shape():
    design = simple_design(
        cut_ops=[CustomOp(shape="ring", cx=2.0, cy=2.0)],  # missing inner_r/outer_r
    )
    with pytest.raises(ValueError, match="missing required field"):
        validate(design)


def test_rejects_empty_text_op():
    design = simple_design(text_ops=[TextOp(text="   ", x=1, y=1, height=0.2)])
    with pytest.raises(ValueError, match="empty text"):
        validate(design)


def test_rejects_nonpositive_text_height():
    design = simple_design(text_ops=[TextOp(text="hi", x=1, y=1, height=0)])
    with pytest.raises(ValueError, match="height"):
        validate(design)


def test_engrave_and_text_ops_render():
    design = simple_design(
        engrave_ops=[CustomOp(shape="circle", cx=2.0, cy=2.0, r=0.5)],
        text_ops=[TextOp(text="hi", x=2.0, y=3.5, height=0.2)],
    )
    doc = build(design)
    from lib import svg_io

    s = doc.to_svg_string()
    assert svg_io.CUT_COLOR in s
    assert svg_io.ENGRAVE_COLOR in s


def test_registration_holes_added_by_default():
    doc = build(simple_design())
    s = doc.to_svg_string()
    assert s.count("<path") >= 5  # 1 main shape + 4 registration holes


def test_registration_can_be_disabled():
    doc = build(simple_design(add_registration=False))
    s = doc.to_svg_string()
    assert s.count("<path") == 1  # just the main shape, no registration holes


def test_rounded_rect_op_uses_center_convention():
    design = simple_design(
        cut_ops=[CustomOp(shape="rounded_rect", cx=2.0, cy=2.0, w=2.0, h=2.0, radius=0.2)],
    )
    doc = build(design)
    assert "<path" in doc.to_svg_string()


def test_stadium_op_builds_correctly():
    design = simple_design(
        width=6.0,
        cut_ops=[CustomOp(shape="stadium", cx=3.0, cy=2.0, length=3.0, width=1.0)],
    )
    doc = build(design)
    assert "<path" in doc.to_svg_string()


def test_ellipse_op_builds_correctly():
    design = simple_design(
        cut_ops=[CustomOp(shape="ellipse", cx=2.0, cy=2.0, rx=1.5, ry=1.0)],
    )
    doc = build(design)
    assert "<path" in doc.to_svg_string()

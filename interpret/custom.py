"""Custom/free-form composition: when a description doesn't match any of the
four built templates, this composes raw primitives directly instead of just
describing what a human should build (interpret.py's default "custom"
behavior). This is the Milestone-4 stretch path from the original project
plan, and it's opt-in on purpose (--allow-custom in cli.py) -- Claude here
composes primitives through a constrained, validated structured output
(CustomDesign), never by writing or executing arbitrary code, and every
design passes through validate() (no negative radii, nothing exceeds sheet
bounds, an op-count cap, kerf always applied) before anything is built.
"""
from __future__ import annotations

from typing import Literal, Optional

import anthropic
from pydantic import BaseModel, Field
from shapely.geometry.base import BaseGeometry

from lib import kerf, registration, shapes, svg_io, text_engrave

MODEL = "claude-opus-4-8"

ShapeName = Literal["circle", "ring", "regular_polygon", "rounded_rect", "ellipse", "stadium"]

SYSTEM_PROMPT = """You compose a laser-cut design directly from available geometric primitives, \
for a request that doesn't match any of the standard templates (clock, box, gear, bathymetry).

You do not invent raw geometry math -- you only place instances of these primitive shapes, each \
centered at (cx, cy) in inches:
- "circle": needs r (radius)
- "ring": needs inner_r, outer_r (a circle with a concentric hole)
- "regular_polygon": needs r (circumradius), n_sides (>=3), optional rotation_deg
- "rounded_rect": needs w, h, optional radius (corner radius; 0 or omitted = sharp corners)
- "ellipse": needs rx, ry, optional rotation_deg
- "stadium": needs length, width (a slot shape: a rectangle with semicircular ends, width < length), \
optional rotation_deg

Build the design as a sequence of cut_ops (shapes that become the cut outline and holes) -- each \
op's `mode` is "add" (union into the cut body) or "subtract" (a hole/pocket cut OUT of what's been \
built so far). The FIRST cut_op must be mode="add" -- there's nothing to subtract from yet. \
engrave_ops use the same shape vocabulary but mark the surface without cutting through. text_ops \
engrave text via a single-stroke font -- give x, y (the anchor point), height (cap height in \
inches), and optionally halign/valign/rotation_deg.

Pick `width` and `height` (the sheet size, inches) generously enough to contain every shape with a \
comfortable margin -- shapes that touch or exceed the sheet edge are rejected before anything is cut.

`add_registration` defaults to true, adding alignment holes near the sheet corners (matching how \
every other template in this generator works) -- only set it false for a request describing a tiny \
piece where corner registration holes wouldn't fit or make sense.

Keep the total operation count well under 100 -- this composes one specific requested design, not \
an exhaustive pattern or a stress test.
"""


class CustomOp(BaseModel):
    shape: ShapeName
    mode: Literal["add", "subtract"] = "add"
    cx: float
    cy: float
    r: Optional[float] = None
    inner_r: Optional[float] = None
    outer_r: Optional[float] = None
    w: Optional[float] = None
    h: Optional[float] = None
    radius: Optional[float] = None
    n_sides: Optional[int] = None
    rx: Optional[float] = None
    ry: Optional[float] = None
    length: Optional[float] = None
    width: Optional[float] = None
    rotation_deg: float = 0.0


class TextOp(BaseModel):
    text: str
    x: float
    y: float
    height: float
    halign: Literal["left", "center", "right"] = "center"
    valign: Literal["baseline", "center"] = "baseline"
    rotation_deg: float = 0.0


class CustomDesign(BaseModel):
    width: float
    height: float
    material_thickness: float
    kerf: float = 0.006
    unit: str = "in"
    cut_ops: list[CustomOp] = Field(default_factory=list)
    engrave_ops: list[CustomOp] = Field(default_factory=list)
    text_ops: list[TextOp] = Field(default_factory=list)
    add_registration: bool = True
    notes: str = ""


def compose_custom(description: str, notes: str, client: "anthropic.Anthropic | None" = None) -> CustomDesign:
    client = client or anthropic.Anthropic()
    prompt = f"Original request: {description}\n\nWhat to compose (from the template-selection step): {notes}"
    response = client.messages.parse(
        model=MODEL,
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
        output_format=CustomDesign,
    )
    return response.parsed_output


_MAX_OPS = 100
_DIM_RANGE = (0.5, 48.0)
_THICKNESS_RANGE = (0.02, 1.0)
_KERF_RANGE = (0.001, 0.05)
_RADIUS_FIELDS = ("r", "inner_r", "outer_r", "w", "h", "radius", "rx", "ry", "length", "width")


def _require(op: CustomOp, *fields: str) -> None:
    for f in fields:
        if getattr(op, f) is None:
            raise ValueError(f"{op.shape} op is missing required field {f!r}")


def _build_shape(op: CustomOp) -> BaseGeometry:
    if op.shape == "circle":
        _require(op, "r")
        return shapes.circle(op.cx, op.cy, op.r)
    if op.shape == "ring":
        _require(op, "inner_r", "outer_r")
        return shapes.ring(op.cx, op.cy, op.inner_r, op.outer_r)
    if op.shape == "regular_polygon":
        _require(op, "r", "n_sides")
        return shapes.regular_polygon(op.cx, op.cy, op.r, op.n_sides, op.rotation_deg)
    if op.shape == "rounded_rect":
        _require(op, "w", "h")
        return shapes.rounded_rect(op.cx - op.w / 2.0, op.cy - op.h / 2.0, op.w, op.h, op.radius or 0.0)
    if op.shape == "ellipse":
        _require(op, "rx", "ry")
        return shapes.ellipse(op.cx, op.cy, op.rx, op.ry, op.rotation_deg)
    if op.shape == "stadium":
        _require(op, "length", "width")
        return shapes.stadium(op.cx, op.cy, op.length, op.width, op.rotation_deg)
    raise ValueError(f"unknown shape: {op.shape!r}")


def validate(design: CustomDesign) -> None:
    """The safety net the original project plan called for: no negative
    radii, nothing exceeds sheet bounds, plus sane overall size/op-count
    limits. Raises ValueError with a specific reason on the first problem
    found -- nothing gets built from a design that fails this.
    """
    if not (_DIM_RANGE[0] <= design.width <= _DIM_RANGE[1]):
        raise ValueError(f"width {design.width} outside sane range {_DIM_RANGE}")
    if not (_DIM_RANGE[0] <= design.height <= _DIM_RANGE[1]):
        raise ValueError(f"height {design.height} outside sane range {_DIM_RANGE}")
    if not (_THICKNESS_RANGE[0] <= design.material_thickness <= _THICKNESS_RANGE[1]):
        raise ValueError(f"material_thickness {design.material_thickness} outside sane range {_THICKNESS_RANGE}")
    if not (_KERF_RANGE[0] <= design.kerf <= _KERF_RANGE[1]):
        raise ValueError(f"kerf {design.kerf} outside sane range {_KERF_RANGE}")

    all_shape_ops = list(design.cut_ops) + list(design.engrave_ops)
    total_ops = len(all_shape_ops) + len(design.text_ops)
    if total_ops == 0:
        raise ValueError("design has no operations at all")
    if total_ops > _MAX_OPS:
        raise ValueError(f"too many operations ({total_ops}) -- max {_MAX_OPS}")
    if not design.cut_ops:
        raise ValueError("design has no cut_ops -- nothing would be cut")
    if design.cut_ops[0].mode != "add":
        raise ValueError("the first cut_op must be mode='add' -- nothing to subtract from yet")

    for op in all_shape_ops:
        for field_name in _RADIUS_FIELDS:
            value = getattr(op, field_name, None)
            if value is not None and value < 0:
                raise ValueError(f"{op.shape} op has negative {field_name}={value}")
        if op.n_sides is not None and op.n_sides < 3:
            raise ValueError(f"{op.shape} op has n_sides={op.n_sides}, must be >= 3")

        shape = _build_shape(op)
        minx, miny, maxx, maxy = shape.bounds
        pad = 1e-6
        if minx < -pad or miny < -pad or maxx > design.width + pad or maxy > design.height + pad:
            raise ValueError(
                f"{op.shape} op centered at ({op.cx}, {op.cy}) extends outside the "
                f"{design.width}x{design.height} sheet (its bounds: {shape.bounds})"
            )

    for top in design.text_ops:
        if not top.text.strip():
            raise ValueError("a text op has empty text")
        if top.height <= 0:
            raise ValueError(f"a text op has non-positive height={top.height}")


def build(design: CustomDesign) -> svg_io.SVGDocument:
    """Validate then build a Claude-composed design. Nothing is ever built
    from a design that fails validate().
    """
    validate(design)

    cut_body: BaseGeometry | None = None
    for op in design.cut_ops:
        shape = _build_shape(op)
        cut_body = cut_body.difference(shape) if op.mode == "subtract" else (
            shape if cut_body is None else cut_body.union(shape)
        )

    if cut_body is None or cut_body.is_empty:
        raise ValueError("design produced no cut geometry")

    reg_holes: list[BaseGeometry] = []
    if design.add_registration:
        reg_holes = registration.registration_holes(design.width, design.height)
        if registration.collides_with_any(cut_body, reg_holes):
            raise ValueError("registration holes collide with cut geometry -- adjust shapes or sheet size")

    doc = svg_io.SVGDocument(design.width, design.height, unit=design.unit)
    doc.add_cut(kerf.offset_outer(cut_body, design.kerf))
    for rh in reg_holes:
        doc.add_cut(kerf.offset_hole(rh, design.kerf))

    for op in design.engrave_ops:
        doc.add_engrave(_build_shape(op))

    for top in design.text_ops:
        for stroke in text_engrave.text_strokes(
            top.text, top.x, top.y, top.height,
            halign=top.halign, valign=top.valign, rotation_deg=top.rotation_deg,
        ):
            doc.add_engrave_stroke(stroke)

    return doc

"""Gear clock: a multi-layer laser-cut clock face built from stacked discs.
The back and middle layers are solid discs (the middle ones with a ring of
gear teeth pocketed near the rim, rotated a bit per layer so the stack reads
as meshed gears once assembled); the front layer is a ring showing the hour
ticks. Every layer shares a center shaft hole and a set of standoff holes so
they stack in registration.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from lib import geometry, kerf, registration, shapes, svg_io, text_engrave

NumeralStyle = Literal["ticks", "arabic", "roman"]

_ROMAN_TABLE = [
    (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
    (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
    (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
]


def _to_roman(n: int) -> str:
    if n <= 0:
        raise ValueError("roman numerals only support positive integers")
    parts = []
    for value, symbol in _ROMAN_TABLE:
        count, n = divmod(n, value)
        parts.append(symbol * count)
    return "".join(parts)


@dataclass
class ClockSpec:
    diameter: float  # overall clock diameter, in svg_io units
    material_thickness: float  # per-layer stock thickness (informational; not used in-plane)
    layer_count: int = 5
    kerf: float = 0.006
    unit: str = "in"
    center_hole_d: float = 0.315  # standard quartz movement shaft
    standoff_hole_d: float = 0.15
    standoff_count: int = 3
    tooth_count: int = 36
    num_hour_marks: int = 12
    numeral_style: NumeralStyle = "ticks"  # "ticks": plain lines; "arabic": 1,2,3...; "roman": I,II,III...


def build(spec: ClockSpec) -> list[svg_io.SVGDocument]:
    if spec.layer_count < 2:
        raise ValueError("a clock needs at least 2 layers (back + face)")
    if spec.diameter <= spec.center_hole_d:
        raise ValueError("diameter must be larger than the center shaft hole")

    r_outer = spec.diameter / 2.0
    margin = 0.5
    sheet = spec.diameter + margin * 2
    cx = cy = sheet / 2.0
    standoff_r = r_outer * 0.85

    docs = []
    for i in range(spec.layer_count):
        is_back = i == 0
        is_face = i == spec.layer_count - 1

        if is_face:
            base = shapes.ring(cx, cy, inner_r=r_outer * 0.55, outer_r=r_outer)
        else:
            base = shapes.circle(cx, cy, r_outer)

        base = base.difference(shapes.circle(cx, cy, spec.center_hole_d / 2.0))

        # offset from 0deg so standoff holes don't land on top of the 3/6/9/12
        # o'clock hour ticks on the face layer
        for angle in geometry.evenly_spaced_angles(spec.standoff_count, start_deg=15.0):
            hx, hy = geometry.polar_to_xy(standoff_r, angle, cx, cy)
            base = base.difference(shapes.circle(hx, hy, spec.standoff_hole_d / 2.0))

        if not is_back and not is_face:
            rotation = (360.0 / spec.tooth_count) * (i / 2.0)
            tooth_w = (2 * 3.141592653589793 * r_outer * 0.85) / spec.tooth_count * 0.5
            teeth = shapes.radial_array(
                lambda a: shapes.radial_ray(cx, cy, a, r_outer * 0.78, r_outer * 0.92, tooth_w),
                count=spec.tooth_count,
                start_angle_deg=rotation,
            )
            for tooth in teeth:
                base = base.difference(tooth)

        reg_holes = registration.registration_holes(sheet, sheet, hole_d=0.1, margin=0.25)
        if registration.collides_with_any(base, reg_holes):
            raise ValueError("registration holes collide with cut geometry -- increase sheet margin")

        doc = svg_io.SVGDocument(sheet, sheet, unit=spec.unit)
        doc.add_cut(kerf.offset_outer(base, spec.kerf))
        for rh in reg_holes:
            doc.add_cut(kerf.offset_hole(rh, spec.kerf))
        for mark in registration.tally_marks(i, sheet, sheet):
            doc.add_engrave(mark)

        if is_face:
            angles = geometry.evenly_spaced_angles(spec.num_hour_marks, start_deg=270)
            if spec.numeral_style == "ticks":
                for angle in angles:
                    x1, y1 = geometry.polar_to_xy(r_outer * 0.85, angle, cx, cy)
                    x2, y2 = geometry.polar_to_xy(r_outer * 0.95, angle, cx, cy)
                    doc.add_engrave_stroke([(x1, y1), (x2, y2)])
            else:
                numeral_height = r_outer * 0.12
                for hour, angle in enumerate(angles, start=1):
                    label = _to_roman(hour) if spec.numeral_style == "roman" else str(hour)
                    nx, ny = geometry.polar_to_xy(r_outer * 0.90, angle, cx, cy)
                    for stroke in text_engrave.text_strokes(
                        label, nx, ny, numeral_height, halign="center", valign="center"
                    ):
                        doc.add_engrave_stroke(stroke)

        docs.append(doc)

    return docs

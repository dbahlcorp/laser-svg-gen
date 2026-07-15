"""Single-piece spur-gear-style cog: a disc with rectangular teeth protruding
from its rim, a center shaft hole, and optional lightening pockets between
hub and rim.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from lib import geometry, kerf, shapes, svg_io


@dataclass
class GearSpec:
    diameter: float  # pitch diameter; tooth tips extend slightly beyond this
    material_thickness: float
    tooth_count: int = 12
    kerf: float = 0.006
    unit: str = "in"
    shaft_hole_d: float = 0.25
    spoke_count: int = 0  # 0 = solid disc between hub and rim


def build(spec: GearSpec) -> svg_io.SVGDocument:
    if spec.tooth_count < 4:
        raise ValueError("tooth_count must be >= 4 for a recognizable gear")
    if spec.diameter <= spec.shaft_hole_d:
        raise ValueError("diameter must be larger than the shaft hole")

    r_pitch = spec.diameter / 2.0
    tooth_depth = r_pitch * 0.12
    tooth_width = (2 * math.pi * r_pitch) / spec.tooth_count * 0.55

    margin = 0.5
    sheet = spec.diameter + tooth_depth * 2 + margin * 2
    cx = cy = sheet / 2.0

    body = shapes.circle(cx, cy, r_pitch - tooth_depth / 2)
    for angle in geometry.evenly_spaced_angles(spec.tooth_count):
        tooth = shapes.radial_ray(cx, cy, angle, r_pitch - tooth_depth / 2, r_pitch + tooth_depth / 2, tooth_width)
        body = body.union(tooth)

    body = body.difference(shapes.circle(cx, cy, spec.shaft_hole_d / 2.0))

    if spec.spoke_count > 0:
        hub_r = r_pitch * 0.22
        rim_r = r_pitch - tooth_depth * 1.6
        if hub_r <= spec.shaft_hole_d / 2.0:
            raise ValueError("hub too small to contain the shaft hole -- reduce shaft_hole_d or drop spoke_count")
        pocket_width = (2 * math.pi * ((hub_r + rim_r) / 2.0) / spec.spoke_count) * 0.6
        step = 360.0 / spec.spoke_count
        for i in range(spec.spoke_count):
            angle = i * step + step / 2.0  # offset so pockets fall between the remaining spokes
            pocket = shapes.radial_ray(cx, cy, angle, hub_r, rim_r, pocket_width)
            body = body.difference(pocket)

    doc = svg_io.SVGDocument(sheet, sheet, unit=spec.unit)
    doc.add_cut(kerf.offset_outer(body, spec.kerf))
    return doc

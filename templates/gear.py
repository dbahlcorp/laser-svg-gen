"""Single-piece involute spur gear: a disc with true involute-profile teeth
that mesh correctly with another standard gear of the same module and
pressure angle (see lib/involute_gear.py for the tooth-curve math), a center
shaft hole, and optional lightening pockets between hub and rim.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from lib import involute_gear, kerf, shapes, svg_io


@dataclass
class GearSpec:
    diameter: float  # pitch diameter -- teeth extend beyond this by about one module
    material_thickness: float
    tooth_count: int = 12
    pressure_angle_deg: float = 20.0
    kerf: float = 0.006
    unit: str = "in"
    shaft_hole_d: float = 0.25
    spoke_count: int = 0  # 0 = solid disc between hub and rim


def build(spec: GearSpec) -> svg_io.SVGDocument:
    if spec.tooth_count < 4:
        raise ValueError("tooth_count must be >= 4 for a recognizable gear")
    if spec.diameter <= spec.shaft_hole_d:
        raise ValueError("diameter must be larger than the shaft hole")

    module = spec.diameter / spec.tooth_count
    geo = involute_gear.gear_geometry(module, spec.tooth_count, spec.pressure_angle_deg)

    margin = 0.5
    sheet = geo.addendum_r * 2 + margin * 2
    cx = cy = sheet / 2.0

    body = involute_gear.gear_body(geo, cx, cy)
    body = body.difference(shapes.circle(cx, cy, spec.shaft_hole_d / 2.0))

    if spec.spoke_count > 0:
        hub_r = geo.pitch_r * 0.22
        rim_r = geo.dedendum_r * 0.9
        if hub_r <= spec.shaft_hole_d / 2.0:
            raise ValueError("hub too small to contain the shaft hole -- reduce shaft_hole_d or drop spoke_count")
        if rim_r <= hub_r:
            raise ValueError("gear too small for spoke pockets at this tooth count")
        pocket_width = (2 * math.pi * ((hub_r + rim_r) / 2.0) / spec.spoke_count) * 0.6
        step = 360.0 / spec.spoke_count
        for i in range(spec.spoke_count):
            angle = i * step + step / 2.0  # offset so pockets fall between the remaining spokes
            pocket = shapes.radial_ray(cx, cy, angle, hub_r, rim_r, pocket_width)
            body = body.difference(pocket)

    doc = svg_io.SVGDocument(sheet, sheet, unit=spec.unit)
    doc.add_cut(kerf.offset_outer(body, spec.kerf))
    return doc

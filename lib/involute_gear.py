"""Involute spur-gear tooth profiles.

Unlike shapes.radial_ray teeth (blocky, decorative), these use the actual
involute-of-a-circle curve real gear teeth are cut to, so a gear built from
them meshes correctly with another standard gear of the same module and
pressure angle -- center-to-center distance = sum of the two pitch radii.

Standard spur-gear proportions (20-degree full-depth system, the common
default):
    pitch radius      Rp = module * teeth / 2
    base radius       Rb = Rp * cos(pressure_angle)      (the involute's origin circle)
    addendum radius   Ra = Rp + module                    (tooth tip)
    dedendum radius   Rd = Rp - 1.25 * module              (tooth root)

Tooth spacing uses the simple 50/50 convention (tooth and gap each occupy
half the angular pitch at the pitch circle) rather than the industrial
backlash-adjusted formula (which additionally offsets by the involute
function inv(pressure_angle) = tan(pressure_angle) - pressure_angle) --
for a laser-cut part, kerf compensation already dominates the fit
tolerance, so that refinement isn't worth the extra complexity here.

This module builds one tooth at a time, meant to be unioned onto a plain
dedendum-radius disc -- see templates/gear.py for how a full gear is
assembled from these.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.affinity import rotate as _rotate
from shapely.affinity import translate as _translate
from shapely.geometry import Polygon


@dataclass(frozen=True)
class InvoluteGearGeometry:
    module: float
    teeth: int
    pressure_angle_deg: float
    pitch_r: float
    base_r: float
    addendum_r: float
    dedendum_r: float


def gear_geometry(
    module: float,
    teeth: int,
    pressure_angle_deg: float = 20.0,
    addendum_factor: float = 1.0,
    dedendum_factor: float = 1.25,
) -> InvoluteGearGeometry:
    if module <= 0:
        raise ValueError("module must be positive")
    if teeth < 4:
        raise ValueError("teeth must be >= 4 for a well-formed involute profile")
    if not (0 < pressure_angle_deg < 45):
        raise ValueError("pressure_angle_deg must be between 0 and 45")
    pitch_r = module * teeth / 2.0
    base_r = pitch_r * math.cos(math.radians(pressure_angle_deg))
    addendum_r = pitch_r + module * addendum_factor
    dedendum_r = pitch_r - module * dedendum_factor
    if dedendum_r <= 0:
        raise ValueError("dedendum radius is non-positive -- module too large for this tooth count")
    return InvoluteGearGeometry(module, teeth, pressure_angle_deg, pitch_r, base_r, addendum_r, dedendum_r)


def _involute_xy(base_r: float, t: float) -> tuple[float, float]:
    return (base_r * (math.cos(t) + t * math.sin(t)), base_r * (math.sin(t) - t * math.cos(t)))


def _flank_points(base_r: float, root_r: float, outer_r: float, segments: int) -> list[tuple[float, float]]:
    """One involute flank, from the root (or the base circle, whichever is
    larger -- the involute isn't defined inside the base circle) out to
    outer_r, as (radius, angle_rad) pairs ordered by increasing radius, in
    the flank's own natural frame (parameter t=0 sits at angle 0).
    """
    start_r = max(base_r, root_r)
    t_start = math.sqrt((start_r / base_r) ** 2 - 1.0) if start_r > base_r else 0.0
    t_end = math.sqrt((outer_r / base_r) ** 2 - 1.0)
    pts = []
    for i in range(segments + 1):
        t = t_start + (t_end - t_start) * i / segments
        x, y = _involute_xy(base_r, t)
        pts.append((math.hypot(x, y), math.atan2(y, x)))
    return pts


def _angle_at_radius(flank: list[tuple[float, float]], radius: float) -> float:
    """Linearly interpolate the flank's angle at `radius` (flank is ordered
    by increasing radius); clamps to the nearest end if radius is outside
    the flank's own range.
    """
    if radius <= flank[0][0]:
        return flank[0][1]
    if radius >= flank[-1][0]:
        return flank[-1][1]
    for (r0, a0), (r1, a1) in zip(flank, flank[1:]):
        if r0 <= radius <= r1:
            frac = (radius - r0) / (r1 - r0) if r1 != r0 else 0.0
            return a0 + frac * (a1 - a0)
    return flank[-1][1]  # unreachable given the bounds checks above


def tooth_polygon(geo: InvoluteGearGeometry, cx: float, cy: float, angle_deg: float, segments: int = 12) -> Polygon:
    """One tooth, positioned so its centerline points at angle_deg from
    (cx, cy). Meant to be unioned onto a dedendum-radius disc (see
    templates/gear.py) -- the tooth's own innermost edge cuts back through
    the disc's interior, so that synthetic closing edge is absorbed by the
    union rather than left as a visible seam.
    """
    half_pitch_angle = math.pi / geo.teeth  # 50/50 tooth/gap split at the pitch circle

    flank = _flank_points(geo.base_r, geo.dedendum_r, geo.addendum_r, segments)
    pitch_angle_local = _angle_at_radius(flank, geo.pitch_r)
    rot = half_pitch_angle - pitch_angle_local

    trailing = [(r, a + rot) for r, a in flank]  # rising flank, root -> tip
    leading = [(r, -a - rot) for r, a in flank]  # mirror image, also root -> tip

    inner_r = geo.dedendum_r * 0.9
    boundary = (
        [(inner_r, trailing[0][1])]
        + trailing
        + list(reversed(leading))
        + [(inner_r, leading[0][1])]
    )
    pts = [(r * math.cos(a), r * math.sin(a)) for r, a in boundary]
    poly = Polygon(pts)
    if not poly.is_valid:
        poly = poly.buffer(0)
    poly = _rotate(poly, angle_deg, origin=(0, 0))
    return _translate(poly, xoff=cx, yoff=cy)


def gear_body(geo: InvoluteGearGeometry, cx: float, cy: float, start_angle_deg: float = 0.0, segments: int = 12) -> Polygon:
    """The full gear silhouette: a dedendum-radius disc with `geo.teeth`
    involute teeth unioned on, evenly spaced starting at start_angle_deg.
    """
    from shapely.geometry import Point
    from shapely.ops import unary_union

    from . import geometry

    body = Point(cx, cy).buffer(geo.dedendum_r, quad_segs=64)
    angles = geometry.evenly_spaced_angles(geo.teeth, start_angle_deg)
    teeth = [tooth_polygon(geo, cx, cy, a, segments) for a in angles]
    return unary_union([body, *teeth])

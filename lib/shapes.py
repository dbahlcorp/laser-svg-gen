"""Reusable shape builders.

Every shape is returned as a shapely Polygon (or MultiPolygon), one canonical
representation, so kerf offsetting, collision checks, and SVG path emission
all share a single code path instead of each template inventing its own.

Circles are approximated as high-resolution polygons (quad_segs=64 -> a
256-gon) rather than emitted as true SVG arcs. That deviation is orders of
magnitude finer than any laser's positioning tolerance, and it means every
shape -- circle or not -- can go through the same shapely buffer/boolean
pipeline in kerf.py without a special case.
"""
from __future__ import annotations

from typing import Callable, Iterable, Union

from shapely.affinity import rotate as _rotate
from shapely.affinity import translate as _translate
from shapely.geometry import MultiPolygon, Polygon, box

from . import geometry

DEFAULT_QUAD_SEGS = 64


def circle(cx: float, cy: float, r: float, quad_segs: int = DEFAULT_QUAD_SEGS) -> Polygon:
    if r <= 0:
        raise ValueError("radius must be positive")
    from shapely.geometry import Point

    return Point(cx, cy).buffer(r, quad_segs=quad_segs)


def ring(cx: float, cy: float, inner_r: float, outer_r: float, quad_segs: int = DEFAULT_QUAD_SEGS) -> Polygon:
    if not (0 < inner_r < outer_r):
        raise ValueError("require 0 < inner_r < outer_r")
    outer = circle(cx, cy, outer_r, quad_segs)
    inner = circle(cx, cy, inner_r, quad_segs)
    return outer.difference(inner)


def polygon_from_points(points: Iterable[tuple[float, float]]) -> Polygon:
    poly = Polygon(list(points))
    if not poly.is_valid:
        raise ValueError("polygon_from_points produced an invalid polygon (self-intersecting?)")
    return poly


def regular_polygon(cx: float, cy: float, r: float, n_sides: int, rotation_deg: float = 0.0) -> Polygon:
    if n_sides < 3:
        raise ValueError("n_sides must be >= 3")
    pts = [geometry.polar_to_xy(r, a, cx, cy) for a in geometry.evenly_spaced_angles(n_sides, rotation_deg)]
    return Polygon(pts)


def rounded_rect(x: float, y: float, w: float, h: float, radius: float) -> Polygon:
    if w <= 0 or h <= 0:
        raise ValueError("w and h must be positive")
    if radius < 0:
        raise ValueError("radius must be >= 0")
    if radius == 0:
        return box(x, y, x + w, y + h)
    if radius * 2 > min(w, h):
        raise ValueError("corner radius too large for rectangle dimensions")
    inset = box(x + radius, y + radius, x + w - radius, y + h - radius)
    return inset.buffer(radius, quad_segs=DEFAULT_QUAD_SEGS, join_style="round")


def ellipse(cx: float, cy: float, rx: float, ry: float, rotation_deg: float = 0.0, quad_segs: int = DEFAULT_QUAD_SEGS) -> Polygon:
    if rx <= 0 or ry <= 0:
        raise ValueError("rx and ry must be positive")
    from shapely.affinity import scale as _scale

    poly = _scale(circle(0, 0, 1, quad_segs), xfact=rx, yfact=ry, origin=(0, 0))
    if rotation_deg:
        poly = _rotate(poly, rotation_deg, origin=(0, 0))
    return _translate(poly, xoff=cx, yoff=cy)


def stadium(cx: float, cy: float, length: float, width: float, rotation_deg: float = 0.0) -> Polygon:
    """A rectangle with fully-rounded (semicircular) ends -- a slot shape,
    common for elongated mounting holes. `length` is the total end-to-end
    span (including the rounded caps); `width` is the diameter across the
    straight section. Centered at (cx, cy), oriented along the local x-axis
    before rotation. Just a rounded_rect with radius = width/2 under the
    hood -- that radius makes the rounding a full semicircle.
    """
    if length <= 0 or width <= 0:
        raise ValueError("length and width must be positive")
    if width >= length:
        raise ValueError("width must be smaller than length -- for width == length, use circle() instead")
    poly = rounded_rect(-length / 2.0, -width / 2.0, length, width, radius=width / 2.0)
    if rotation_deg:
        poly = _rotate(poly, rotation_deg, origin=(0, 0))
    return _translate(poly, xoff=cx, yoff=cy)


def arc_points(cx: float, cy: float, r: float, start_deg: float, end_deg: float, segments: int = 64) -> list[tuple[float, float]]:
    if segments < 1:
        raise ValueError("segments must be >= 1")
    span = end_deg - start_deg
    return [geometry.polar_to_xy(r, start_deg + span * i / segments, cx, cy) for i in range(segments + 1)]


def radial_ray(cx: float, cy: float, angle_deg: float, inner_r: float, outer_r: float, width: float) -> Polygon:
    """A straight spoke/ray/gear-tooth blank running from inner_r to outer_r at
    angle_deg, `width` wide (perpendicular to the ray), centered on its centerline.
    """
    if not (0 <= inner_r < outer_r):
        raise ValueError("require 0 <= inner_r < outer_r")
    if width <= 0:
        raise ValueError("width must be positive")
    half_w = width / 2.0
    pts = [(inner_r, -half_w), (outer_r, -half_w), (outer_r, half_w), (inner_r, half_w)]
    poly = Polygon(pts)
    poly = _rotate(poly, angle_deg, origin=(0, 0))
    poly = _translate(poly, xoff=cx, yoff=cy)
    return poly


ShapeGeom = Union[Polygon, MultiPolygon]
ShapeFn = Callable[[float], ShapeGeom]


def radial_array(shape_fn: ShapeFn, count: int, start_angle_deg: float = 0.0) -> list[ShapeGeom]:
    """Call shape_fn(angle_deg) once per step around a full circle and collect the
    results -- used for spoke/ray/gear-tooth patterns. shape_fn owns placing its own
    geometry at that angle (typically via geometry.polar_to_xy or radial_ray), which
    keeps radial_array a thin dispatcher rather than something that has to know how
    to rotate arbitrary shapes.
    """
    if count <= 0:
        raise ValueError("count must be positive")
    angles = geometry.evenly_spaced_angles(count, start_angle_deg)
    return [shape_fn(a) for a in angles]

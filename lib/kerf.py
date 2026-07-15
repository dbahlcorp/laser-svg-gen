"""Kerf (laser beam width) compensation, via polygon buffering.

Convention:
  - Outer perimeters (a part's own outline) buffer OUTWARD by kerf/2. The laser
    removes kerf/2 of material on the inside of the cut line, so offsetting the
    path outward first brings the finished edge back to the nominal dimension.
  - Holes / pockets / notches buffer INWARD by kerf/2, for the mirror-image reason:
    removing material there grows the opening, so the path must start smaller.

Buffering a whole panel polygon outward by kerf/2 also correctly compensates
finger joints in a single pass: tabs (already part of that outer boundary) grow,
and the gaps between them (concave notches in that same boundary) shrink,
symmetrically -- see lib.joints, which only builds nominal (uncompensated)
geometry and leaves this step to offset_outer.
"""
from __future__ import annotations

from shapely.geometry.base import BaseGeometry

DEFAULT_JOIN_STYLE = "mitre"


def offset_outer(geom: BaseGeometry, kerf: float, join_style: str = DEFAULT_JOIN_STYLE) -> BaseGeometry:
    if kerf < 0:
        raise ValueError("kerf must be >= 0")
    if kerf == 0:
        return geom
    return geom.buffer(kerf / 2.0, join_style=join_style)


def offset_hole(geom: BaseGeometry, kerf: float, join_style: str = DEFAULT_JOIN_STYLE) -> BaseGeometry:
    if kerf < 0:
        raise ValueError("kerf must be >= 0")
    if kerf == 0:
        return geom
    shrunk = geom.buffer(-kerf / 2.0, join_style=join_style)
    if shrunk.is_empty:
        raise ValueError("kerf compensation collapsed this hole to nothing -- hole is too small for this kerf")
    return shrunk

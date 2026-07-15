"""Living-hinge slit pattern generator.

A living hinge isn't removed material -- it's a dense pattern of parallel cut
lines, left mostly intact between them, so a normally-rigid sheet flexes
along one axis. Each slit is a straight open cut line, not a polygon to
buffer/offset: the laser's own kerf is what creates the gap, so
lib.kerf's outer/hole compensation doesn't apply here the way it does to a
part's outline or a hole -- these get cut as-is via SVGDocument.add_cut_stroke.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Axis = Literal["x", "y"]


@dataclass(frozen=True)
class HingeSlit:
    p0: tuple[float, float]
    p1: tuple[float, float]


def hinge_slits(
    width: float,
    height: float,
    axis: Axis = "x",
    slit_length: float = 0.5,
    slit_gap: float = 0.08,
    row_pitch: float = 0.15,
    margin: float = 0.15,
) -> list[HingeSlit]:
    """Slits filling a `width` x `height` rectangle (origin at its corner),
    inset by `margin` on every side.

    `axis` is the direction the panel becomes flexible in: "x" cuts vertical
    slits spaced out across x, so the panel can bend/roll along x (curl it
    like a scroll around a vertical fold); "y" is the same pattern rotated
    90 degrees, for bending along y.

    Rows alternate a half-pitch stagger (a brick-like offset) so the material
    stays connected between rows -- without it, the slit ends in every row
    would line up into one continuous crease instead of a smooth, even bend.
    """
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    if slit_length <= 0 or slit_gap <= 0 or row_pitch <= 0:
        raise ValueError("slit_length, slit_gap, and row_pitch must be positive")
    if margin < 0 or margin * 2 >= min(width, height):
        raise ValueError("margin too large for panel size")
    if axis not in ("x", "y"):
        raise ValueError("axis must be 'x' or 'y'")

    inner_w = width - 2 * margin
    inner_h = height - 2 * margin
    along, cross = (inner_w, inner_h) if axis == "x" else (inner_h, inner_w)

    n_rows = max(1, round(along / row_pitch))
    row_spacing = along / n_rows
    period = slit_length + slit_gap
    n_slits = max(1, round(cross / period))
    slit_period = cross / n_slits

    slits: list[HingeSlit] = []
    for row in range(n_rows):
        row_pos = row_spacing * (row + 0.5)
        stagger = (slit_period / 2.0) if (row % 2) else 0.0
        for i in range(n_slits):
            start = stagger + i * slit_period
            end = start + slit_length
            if end > cross:
                continue  # trimmed at the row's far edge by the stagger
            if axis == "x":
                p0 = (margin + row_pos, margin + start)
                p1 = (margin + row_pos, margin + end)
            else:
                p0 = (margin + start, margin + row_pos)
                p1 = (margin + end, margin + row_pos)
            slits.append(HingeSlit(p0, p1))
    return slits

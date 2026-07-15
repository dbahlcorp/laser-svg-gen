"""Finger/box-joint edge generator for panels.

This is the single trickiest geometry in the library, so it is deliberately
narrow in scope: it produces a *nominal* (pre-kerf) zigzag boundary for one
straight edge of a panel. Kerf compensation is applied afterwards, once, by
buffering the whole finished panel polygon with lib.kerf.offset_outer -- see
that module's docstring for why one uniform buffer is correct for both the
tabs and the gaps between them.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class FingerSegment:
    start: float  # distance along the edge, measured from its first endpoint
    end: float
    is_tab: bool  # True: this segment protrudes; False: it stays flush with the edge


def finger_pattern(length: float, finger_width: float, start_with_tab: bool) -> list[FingerSegment]:
    """Split an edge of `length` into an odd number of alternating segments as
    close to `finger_width` as an even tiling allows.

    An odd segment count is what keeps both ends of the edge in the same state
    (both tabs or both gaps) -- required so a panel's opposite corners come out
    symmetric, and so two mating edges of equal length that start in opposite
    states (one tab-first, one gap-first) stay complementary all the way across.
    """
    if length <= 0 or finger_width <= 0:
        raise ValueError("length and finger_width must be positive")
    n = max(1, round(length / finger_width))
    if n % 2 == 0:
        n += 1
    seg_len = length / n
    segments = []
    for i in range(n):
        is_tab = start_with_tab if i % 2 == 0 else not start_with_tab
        segments.append(FingerSegment(start=i * seg_len, end=(i + 1) * seg_len, is_tab=is_tab))
    return segments


def finger_edge_points(
    p0: tuple[float, float],
    p1: tuple[float, float],
    thickness: float,
    finger_width: float,
    start_with_tab: bool,
    tabs_outward: bool = True,
) -> list[tuple[float, float]]:
    """Points tracing a zigzag from p0 to p1 along the straight edge they define.

    Tab segments protrude by `thickness` (the mating panel's material thickness);
    gap segments stay flush with the p0->p1 line. `tabs_outward` selects which
    side of the edge tabs protrude to (True = the left of the p0->p1 direction).
    The returned list starts at p0 and ends at p1, so it can be spliced directly
    into a larger polygon's point list in place of a plain straight edge.
    """
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length == 0:
        raise ValueError("p0 and p1 must be distinct")
    if thickness <= 0:
        raise ValueError("thickness must be positive")
    ux, uy = dx / length, dy / length  # unit vector along the edge
    nx, ny = -uy, ux  # unit normal, rotated +90deg from the edge direction
    sign = 1.0 if tabs_outward else -1.0

    segments = finger_pattern(length, finger_width, start_with_tab)
    points = [p0]
    for seg in segments:
        depth = thickness * sign if seg.is_tab else 0.0
        sx, sy = p0[0] + ux * seg.start, p0[1] + uy * seg.start
        ex, ey = p0[0] + ux * seg.end, p0[1] + uy * seg.end
        points.append((sx + nx * depth, sy + ny * depth))
        points.append((ex + nx * depth, ey + ny * depth))
    points.append(p1)
    return points

"""Alignment holes and per-layer tally marks, shared across every multi-layer design."""
from __future__ import annotations

from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry

from . import shapes


def registration_holes(sheet_w: float, sheet_h: float, hole_d: float = 0.125, margin: float = 0.25) -> list[Polygon]:
    """Four holes near the sheet corners, at a fixed inset from each edge, identical
    on every layer so layers can be pinned/dowelled into alignment once stacked.
    """
    if hole_d <= 0:
        raise ValueError("hole_d must be positive")
    if margin * 2 >= min(sheet_w, sheet_h):
        raise ValueError("margin too large for sheet size")
    r = hole_d / 2.0
    xs = (margin, sheet_w - margin)
    ys = (margin, sheet_h - margin)
    return [shapes.circle(x, y, r) for x in xs for y in ys]


def tally_marks(layer_index: int, sheet_w: float, sheet_h: float, mark_len: float = 0.1, margin: float = 0.25) -> list[Polygon]:
    """`layer_index + 1` short engrave ticks near the sheet's origin corner, so
    stacked layers can be told apart by eye once cut.
    """
    if layer_index < 0:
        raise ValueError("layer_index must be >= 0")
    if margin >= min(sheet_w, sheet_h):
        raise ValueError("margin too large for sheet size")
    n = layer_index + 1
    spacing = mark_len * 1.5
    marks = []
    for i in range(n):
        x = margin + i * spacing
        marks.append(shapes.rounded_rect(x, margin * 0.4, mark_len * 0.4, mark_len, radius=0))
    return marks


def collides_with_any(candidate: BaseGeometry, others: list[BaseGeometry]) -> bool:
    return any(candidate.intersects(o) for o in others)

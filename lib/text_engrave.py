"""Hershey single-stroke text -> polyline strokes, for laser engraving.

SVG <text> is never used for anything that gets cut or engraved -- font
rendering varies across laser software and across machines. Hershey fonts
are vector strokes designed originally for pen plotters: each glyph is a
handful of open polylines, not a filled outline, so there's no fill-to-path
conversion and nothing to render inconsistently.

Uses the `hershey-fonts` PyPI package, importable as `HersheyFonts` (the pip
name and the import name differ -- a common gotcha with this package).
"""
from __future__ import annotations

import math
from typing import Literal

from HersheyFonts import HersheyFonts

DEFAULT_FONT = "futural"

# HersheyFonts.normalize_rendering(1.0) scales every glyph so the full
# em box (descender to ascender) is 1 unit tall, with the baseline fixed at
# y=0.25 in that normalized space -- verified against the library directly
# (cap height spans 0.25 to 1.0, i.e. 0.75 units).
_BASELINE_Y = 0.25
_CAP_HEIGHT = 1.0 - _BASELINE_Y

_font_cache: dict[str, HersheyFonts] = {}


def _get_font(font_name: str) -> HersheyFonts:
    if font_name not in _font_cache:
        hf = HersheyFonts()
        hf.load_default_font(font_name)
        hf.normalize_rendering(1.0)
        _font_cache[font_name] = hf
    return _font_cache[font_name]


HAlign = Literal["left", "center", "right"]
VAlign = Literal["baseline", "center"]


def text_strokes(
    text: str,
    x: float,
    y: float,
    height: float,
    font: str = DEFAULT_FONT,
    halign: HAlign = "center",
    valign: VAlign = "baseline",
    rotation_deg: float = 0.0,
) -> list[list[tuple[float, float]]]:
    """Polyline strokes tracing `text` at cap height `height`, anchored at
    (x, y) per halign/valign, then rotated rotation_deg about that anchor
    (same clockwise-for-positive-angle convention as lib.geometry, since the
    SVG y-axis points down).

    Returns a list of strokes, each a list of >=2 (x, y) points -- feed each
    one to svg_io.SVGDocument.add_engrave_stroke.
    """
    if not text:
        return []
    if height <= 0:
        raise ValueError("height must be positive")

    hf = _get_font(font)
    raw_strokes = [list(stroke) for stroke in hf.strokes_for_text(text)]
    if not raw_strokes:
        return []

    all_pts = [p for stroke in raw_strokes for p in stroke]
    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    scale = height / _CAP_HEIGHT

    if halign == "center":
        x_offset = -(min(xs) + max(xs)) / 2.0
    elif halign == "right":
        x_offset = -max(xs)
    else:
        x_offset = -min(xs)

    if valign == "center":
        y_offset = -(min(ys) + max(ys)) / 2.0
    else:
        y_offset = -_BASELINE_Y

    theta = math.radians(rotation_deg)
    cos_t, sin_t = math.cos(theta), math.sin(theta)

    strokes: list[list[tuple[float, float]]] = []
    for raw_stroke in raw_strokes:
        stroke: list[tuple[float, float]] = []
        for px, py in raw_stroke:
            sx = (px + x_offset) * scale
            sy = -(py + y_offset) * scale  # Hershey y-up -> SVG y-down
            rx = sx * cos_t - sy * sin_t
            ry = sx * sin_t + sy * cos_t
            stroke.append((x + rx, y + ry))
        strokes.append(stroke)
    return strokes

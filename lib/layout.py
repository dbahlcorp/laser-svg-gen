"""Simple shelf/grid nesting: arrange parts' bounding boxes onto sheets of a
fixed size, instead of giving every part its own auto-sized sheet. This is
v1-scope on purpose, per the original project plan: true irregular
(polygon-shape-aware) nesting is a nice-to-have, not implemented here --
shelf packing on axis-aligned bounding boxes is simpler, well-understood,
and good enough when a design is a handful of parts rather than hundreds of
irregular pieces that need optimal packing.

Nesting is a pure geometric arrangement step, applied *after* kerf
compensation -- it doesn't touch kerf or add/remove material, just repositions
already-finished part outlines onto shared sheets.
"""
from __future__ import annotations

from dataclasses import dataclass

from shapely.affinity import rotate, translate
from shapely.geometry.base import BaseGeometry

from . import svg_io


@dataclass
class NestedPart:
    name: str
    geometry: BaseGeometry  # translated (and possibly rotated) into its final sheet position
    sheet_index: int
    rotated: bool


def nest_parts(
    parts: list[tuple[str, BaseGeometry]],
    sheet_w: float,
    sheet_h: float,
    spacing: float = 0.25,
    allow_rotation: bool = True,
) -> list[NestedPart]:
    """Shelf-pack `parts` onto as few `sheet_w` x `sheet_h` sheets as possible.

    Tallest parts are placed first, left to right, filling a "shelf" row; a
    new shelf starts when a part doesn't fit the current row's remaining
    width, and a new sheet starts when a part doesn't fit the remaining
    sheet height. This is a placement heuristic, not an optimizer -- it
    doesn't try alternate orderings to find the tightest possible pack.

    `allow_rotation` is a fallback, not an optimization: a part is rotated
    90 degrees only when it doesn't fit the sheet in its natural orientation
    but does fit rotated. Parts are never dynamically re-rotated to improve
    packing density.
    """
    if sheet_w <= 0 or sheet_h <= 0:
        raise ValueError("sheet_w and sheet_h must be positive")
    if spacing < 0:
        raise ValueError("spacing must be >= 0")

    # A part must fit within the sheet *minus* the margin its own placement
    # needs (spacing on every side) -- checking against the raw sheet size
    # would accept parts that then can never actually be placed once the
    # loop below reserves that margin.
    usable_w = sheet_w - 2 * spacing
    usable_h = sheet_h - 2 * spacing
    if usable_w <= 0 or usable_h <= 0:
        raise ValueError("spacing is too large for this sheet size")

    prepared = []
    for name, geom in parts:
        minx, miny, maxx, maxy = geom.bounds
        w, h = maxx - minx, maxy - miny
        fits_natural = w <= usable_w and h <= usable_h
        if fits_natural:
            rotated = False
        elif allow_rotation and h <= usable_w and w <= usable_h:
            w, h, rotated = h, w, True
        else:
            reason = "" if allow_rotation else " (rotation disabled)"
            raise ValueError(
                f"part {name!r} ({w:.3f}x{h:.3f}) does not fit on a {sheet_w}x{sheet_h} sheet "
                f"with {spacing} spacing{reason}"
            )
        prepared.append((name, geom, w, h, rotated))

    prepared.sort(key=lambda item: item[3], reverse=True)  # tallest first

    sheet_index = 0
    cursor_x = spacing
    cursor_y = spacing
    shelf_h = 0.0
    results: list[NestedPart] = []

    for name, geom, w, h, rotated in prepared:
        if cursor_x + w + spacing > sheet_w:
            cursor_x = spacing
            cursor_y += shelf_h + spacing
            shelf_h = 0.0
        if cursor_y + h + spacing > sheet_h:
            sheet_index += 1
            cursor_x = spacing
            cursor_y = spacing
            shelf_h = 0.0

        placed = rotate(geom, 90, origin=(0, 0)) if rotated else geom
        minx, miny, maxx, maxy = placed.bounds
        placed = translate(placed, xoff=cursor_x - minx, yoff=cursor_y - miny)
        results.append(NestedPart(name=name, geometry=placed, sheet_index=sheet_index, rotated=rotated))

        cursor_x += w + spacing
        shelf_h = max(shelf_h, h)

    return results


def build_nested_sheets(nested: list[NestedPart], sheet_w: float, sheet_h: float, unit: str = "in") -> list[svg_io.SVGDocument]:
    """One SVGDocument per sheet_index, each sized sheet_w x sheet_h, with every
    part assigned to that sheet cut into it at its nested position.
    """
    if not nested:
        return []
    n_sheets = max(p.sheet_index for p in nested) + 1
    docs = [svg_io.SVGDocument(sheet_w, sheet_h, unit=unit) for _ in range(n_sheets)]
    for part in nested:
        docs[part.sheet_index].add_cut(part.geometry)
    return docs

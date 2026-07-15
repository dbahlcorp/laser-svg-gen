"""Finger-jointed open-top box: a bottom panel plus four wall panels, joined at
all eight shared edges (four wall-to-bottom seams, four wall-to-wall corners)
using lib.joints. Every panel is built at nominal (pre-kerf) size; lib.kerf's
offset_outer is applied once per panel afterwards, which compensates the
panel's outer edge and every joint's teeth in the same pass (see kerf.py's
docstring for why one buffer handles both).

Layout: length (L) runs along global x, width (W) along global y, height (H)
along global z (vertical). The four walls sit on the four sides of the L x W
footprint; the top is open (no lid in this template).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from shapely.affinity import translate
from shapely.geometry import Polygon

from lib import joints, kerf, svg_io


@dataclass
class BoxSpec:
    length: float  # interior footprint, x-direction
    width: float  # interior footprint, y-direction
    height: float
    material_thickness: float
    kerf: float = 0.006
    unit: str = "in"
    finger_width: Optional[float] = None  # defaults to material_thickness


@dataclass(frozen=True)
class _EdgeJoint:
    start_with_tab: bool


def _build_panel(w: float, h: float, edges: dict, thickness: float, finger_width: float) -> Polygon:
    """One rectangular panel, w wide (local x) by h tall (local y), corners at
    (0,0)-(w,0)-(w,h)-(0,h), traversed bottom -> right -> top -> left (CCW in
    standard math orientation). `edges` maps each side name to an _EdgeJoint,
    or omits it for a plain straight edge. tabs_outward=False is what points
    fingers away from this panel's own interior for this traversal order --
    verified in tests/test_box.py by checking tab segments extend past the
    panel's nominal bounds rather than into them.
    """
    corners = {
        "bottom": ((0.0, 0.0), (w, 0.0)),
        "right": ((w, 0.0), (w, h)),
        "top": ((w, h), (0.0, h)),
        "left": ((0.0, h), (0.0, 0.0)),
    }
    points: list[tuple[float, float]] = []
    for key in ("bottom", "right", "top", "left"):
        p0, p1 = corners[key]
        edge = edges.get(key)
        if edge is None:
            seg = [p0, p1]
        else:
            seg = joints.finger_edge_points(
                p0, p1, thickness=thickness, finger_width=finger_width,
                start_with_tab=edge.start_with_tab, tabs_outward=False,
            )
        points.extend(seg[:-1])  # the shared corner is contributed by the next edge's first point
    poly = Polygon(points)
    if not poly.is_valid:
        raise ValueError(f"panel {w}x{h} produced an invalid polygon -- check finger_width vs panel size")
    return poly


def build(spec: BoxSpec) -> dict[str, svg_io.SVGDocument]:
    """Returns panel name -> SVGDocument, one sheet per panel, auto-sized and
    positioned to the panel's own bounds (real sheet nesting is a later milestone).
    """
    if spec.length <= 0 or spec.width <= 0 or spec.height <= 0:
        raise ValueError("length, width, and height must be positive")
    t = spec.material_thickness
    fw = spec.finger_width or t
    k = spec.kerf

    T, F = _EdgeJoint(True), _EdgeJoint(False)

    # Bottom's four edges all get tabs; every wall's bottom edge is the
    # complementary gap, so bottom's tabs slot into each wall's base.
    bottom = _build_panel(spec.length, spec.width, {"bottom": T, "right": T, "top": T, "left": T}, t, fw)

    # Vertical corners: front<->right, right<->back, back<->left, left<->front,
    # each pair complementary (see module docstring for the layout).
    front = _build_panel(spec.length, spec.height, {"bottom": F, "right": T, "left": F}, t, fw)
    right = _build_panel(spec.width, spec.height, {"bottom": F, "left": F, "right": T}, t, fw)
    back = _build_panel(spec.length, spec.height, {"bottom": F, "right": F, "left": T}, t, fw)
    left = _build_panel(spec.width, spec.height, {"bottom": F, "right": F, "left": T}, t, fw)

    panels = {"bottom": bottom, "front": front, "back": back, "left": left, "right": right}
    docs: dict[str, svg_io.SVGDocument] = {}
    margin = 0.25
    for name, panel in panels.items():
        compensated = kerf.offset_outer(panel, k)
        minx, miny, maxx, maxy = compensated.bounds
        sheet_w = (maxx - minx) + margin * 2
        sheet_h = (maxy - miny) + margin * 2
        shifted = translate(compensated, xoff=margin - minx, yoff=margin - miny)
        doc = svg_io.SVGDocument(sheet_w, sheet_h, unit=spec.unit)
        doc.add_cut(shifted)
        docs[name] = doc
    return docs

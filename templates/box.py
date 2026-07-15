"""Finger-jointed open-top box: a bottom panel plus four wall panels, joined at
all eight shared edges (four wall-to-bottom seams, four wall-to-wall corners)
using lib.joints. Every panel is built at nominal (pre-kerf) size; lib.kerf's
offset_outer is applied once per panel afterwards, which compensates the
panel's outer edge and every joint's teeth in the same pass (see kerf.py's
docstring for why one buffer handles both).

Layout: length (L) runs along global x, width (W) along global y, height (H)
along global z (vertical). The four walls sit on the four sides of the L x W
footprint; the top is open, unless `BoxSpec.lid` is set, in which case a lid
flap is cut as a single continuous piece with the back wall, joined to it by
a living-hinge band (lib.living_hinge) instead of a separate glued-on piece --
see _build_back_lid_panel.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from shapely.affinity import translate
from shapely.geometry import Polygon

from lib import joints, kerf, living_hinge, svg_io


@dataclass
class BoxSpec:
    length: float  # interior footprint, x-direction
    width: float  # interior footprint, y-direction
    height: float
    material_thickness: float
    kerf: float = 0.006
    unit: str = "in"
    finger_width: Optional[float] = None  # defaults to material_thickness
    lid: bool = False  # fold-down lid, hinged to the back wall as one piece
    hinge_band: float = 0.4  # height of the living-hinge strip between wall and lid
    hinge_slit_length: Optional[float] = None  # defaults to hinge_band * 0.6
    hinge_slit_gap: float = 0.05
    hinge_row_pitch: float = 0.1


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


def _build_back_lid_panel(
    length: float,
    height: float,
    hinge_band: float,
    lid_depth: float,
    thickness: float,
    finger_width: float,
    hinge_slit_length: float,
    hinge_slit_gap: float,
    hinge_row_pitch: float,
) -> tuple[Polygon, list[tuple[tuple[float, float], tuple[float, float]]]]:
    """The back wall (length x height), a living-hinge band, and a lid flap
    (length x lid_depth) stacked into one continuous panel, length wide by
    (height + hinge_band + lid_depth) tall. The lid folds down to cover the
    L x W opening, so lid_depth is the box's own width.

    Traversal is the same CCW bottom -> right -> top -> left order as
    _build_panel, just with the right and left edges each split into two
    consecutive sub-segments: finger-jointed for the wall portion (identical
    to the plain back panel, so it still mates with the bottom/left/right
    panels unchanged), then a plain free edge for the lid portion above it
    (the lid isn't structurally joined to anything -- it just folds down).

    Returns the panel polygon (nominal, pre-kerf) and the hinge band's slit
    segments in the same panel-local coordinates, so the caller can apply the
    identical kerf/translate transform to both.
    """
    total_h = height + hinge_band + lid_depth

    bottom_pts = joints.finger_edge_points(
        (0.0, 0.0), (length, 0.0), thickness=thickness, finger_width=finger_width,
        start_with_tab=False, tabs_outward=False,
    )
    right_wall_pts = joints.finger_edge_points(
        (length, 0.0), (length, height), thickness=thickness, finger_width=finger_width,
        start_with_tab=False, tabs_outward=False,
    )
    right_lid_pts = [(length, height), (length, total_h)]
    top_pts = [(length, total_h), (0.0, total_h)]
    left_lid_pts = [(0.0, total_h), (0.0, height)]
    left_wall_pts = joints.finger_edge_points(
        (0.0, height), (0.0, 0.0), thickness=thickness, finger_width=finger_width,
        start_with_tab=True, tabs_outward=False,
    )

    points: list[tuple[float, float]] = []
    for seg in (bottom_pts, right_wall_pts, right_lid_pts, top_pts, left_lid_pts, left_wall_pts):
        points.extend(seg[:-1])
    poly = Polygon(points)
    if not poly.is_valid:
        raise ValueError("back+lid panel produced an invalid polygon -- check finger_width/hinge_band vs panel size")

    local_slits = living_hinge.hinge_slits(
        width=length,
        height=hinge_band,
        axis="x",
        slit_length=hinge_slit_length,
        slit_gap=hinge_slit_gap,
        row_pitch=hinge_row_pitch,
        margin=min(0.05, hinge_band / 4.0),
    )
    slit_segments = [
        ((s.p0[0], s.p0[1] + height), (s.p1[0], s.p1[1] + height)) for s in local_slits
    ]
    return poly, slit_segments


def build(spec: BoxSpec) -> dict[str, svg_io.SVGDocument]:
    """Returns panel name -> SVGDocument, one sheet per panel, auto-sized and
    positioned to the panel's own bounds (real sheet nesting is a later milestone).
    """
    if spec.length <= 0 or spec.width <= 0 or spec.height <= 0:
        raise ValueError("length, width, and height must be positive")
    t = spec.material_thickness
    fw = spec.finger_width or t
    k = spec.kerf

    if spec.lid and spec.hinge_band <= 0:
        raise ValueError("hinge_band must be positive when lid=True")

    T, F = _EdgeJoint(True), _EdgeJoint(False)

    # Bottom's four edges all get tabs; every wall's bottom edge is the
    # complementary gap, so bottom's tabs slot into each wall's base.
    bottom = _build_panel(spec.length, spec.width, {"bottom": T, "right": T, "top": T, "left": T}, t, fw)

    # Vertical corners: front<->right, right<->back, back<->left, left<->front,
    # each pair complementary (see module docstring for the layout).
    front = _build_panel(spec.length, spec.height, {"bottom": F, "right": T, "left": F}, t, fw)
    right = _build_panel(spec.width, spec.height, {"bottom": F, "left": F, "right": T}, t, fw)
    left = _build_panel(spec.width, spec.height, {"bottom": F, "right": F, "left": T}, t, fw)

    hinge_slits_by_panel: dict[str, list[tuple[tuple[float, float], tuple[float, float]]]] = {}
    if spec.lid:
        back, back_slits = _build_back_lid_panel(
            spec.length, spec.height, spec.hinge_band, spec.width, t, fw,
            spec.hinge_slit_length or spec.hinge_band * 0.6,
            spec.hinge_slit_gap,
            spec.hinge_row_pitch,
        )
        hinge_slits_by_panel["back"] = back_slits
    else:
        back = _build_panel(spec.length, spec.height, {"bottom": F, "right": F, "left": T}, t, fw)

    panels = {"bottom": bottom, "front": front, "back": back, "left": left, "right": right}
    docs: dict[str, svg_io.SVGDocument] = {}
    margin = 0.25
    for name, panel in panels.items():
        compensated = kerf.offset_outer(panel, k)
        minx, miny, maxx, maxy = compensated.bounds
        sheet_w = (maxx - minx) + margin * 2
        sheet_h = (maxy - miny) + margin * 2
        xoff, yoff = margin - minx, margin - miny
        shifted = translate(compensated, xoff=xoff, yoff=yoff)
        doc = svg_io.SVGDocument(sheet_w, sheet_h, unit=spec.unit)
        doc.add_cut(shifted)
        for p0, p1 in hinge_slits_by_panel.get(name, []):
            doc.add_cut_stroke([(p0[0] + xoff, p0[1] + yoff), (p1[0] + xoff, p1[1] + yoff)])
        docs[name] = doc
    return docs

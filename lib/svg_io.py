"""SVG document wrapper. Owns the two conventions every template must follow so
none of them have to re-implement this logic:

  - color coding: red strokes = cut, blue strokes = engrave (laser software reads
    stroke color, not fill -- so fill is always 'none' and lines are hairline-width)
  - units: document width/height carry a real-world unit suffix (in or mm) and the
    viewBox uses the exact same numbers, so 1 user unit == 1 real unit and every
    consumer (laser software, cairosvg preview) scales correctly with no conversion

Geometry must already be kerf-compensated (lib.kerf) before it reaches this
module -- SVGDocument only handles color coding, units, and serialization.
"""
from __future__ import annotations

from shapely.geometry import MultiPolygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

CUT_COLOR = "#FF0000"
ENGRAVE_COLOR = "#0000FF"
HAIRLINE_WIDTH = 0.001  # in document units (inches or mm, matching the doc's unit)

VALID_UNITS = ("in", "mm")


def _ring_to_path_d(coords) -> str:
    pts = list(coords)
    d = f"M {pts[0][0]:.6f},{pts[0][1]:.6f} "
    d += " ".join(f"L {x:.6f},{y:.6f}" for x, y in pts[1:])
    d += " Z"
    return d


def geometry_to_path_d(geom: BaseGeometry) -> str:
    """Convert a shapely Polygon/MultiPolygon into one SVG path 'd' string: exterior
    rings followed by interior rings (holes), the standard even-odd multi-subpath form.
    """
    if geom.is_empty:
        raise ValueError("cannot render an empty geometry")
    polys = list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]
    parts = []
    for poly in polys:
        parts.append(_ring_to_path_d(poly.exterior.coords))
        for interior in poly.interiors:
            parts.append(_ring_to_path_d(interior.coords))
    return " ".join(parts)


class SVGDocument:
    """One sheet/layer of laser-ready SVG."""

    def __init__(self, width: float, height: float, unit: str = "in"):
        if unit not in VALID_UNITS:
            raise ValueError(f"unit must be one of {VALID_UNITS}")
        if width <= 0 or height <= 0:
            raise ValueError("width and height must be positive")
        self.width = width
        self.height = height
        self.unit = unit
        self._elements: list[str] = []
        self._cut_geoms: list[BaseGeometry] = []

    @property
    def cut_geometry(self) -> BaseGeometry:
        """The union of every shape passed to add_cut() (not add_cut_stroke
        or engrave calls -- those are surface detail on a part, not its
        footprint). Empty if this document has no cut geometry yet. Used by
        lib.layout to re-nest a design's parts onto shared sheets.
        """
        if not self._cut_geoms:
            return MultiPolygon()
        return unary_union(self._cut_geoms)

    def add_cut(self, geom: BaseGeometry, stroke_width: float = HAIRLINE_WIDTH) -> None:
        if not geom.is_empty:
            self._cut_geoms.append(geom)
        self._add_path(geom, CUT_COLOR, stroke_width)

    def add_engrave(self, geom: BaseGeometry, stroke_width: float = HAIRLINE_WIDTH) -> None:
        self._add_path(geom, ENGRAVE_COLOR, stroke_width)

    def add_engrave_stroke(self, points: list[tuple[float, float]], stroke_width: float = HAIRLINE_WIDTH) -> None:
        """A single open polyline stroke (e.g. one Hershey-font glyph stroke) -- not
        a closed polygon, so it bypasses geometry_to_path_d.
        """
        self._add_stroke(points, ENGRAVE_COLOR, stroke_width)

    def add_cut_stroke(self, points: list[tuple[float, float]], stroke_width: float = HAIRLINE_WIDTH) -> None:
        """A single open polyline cut line (e.g. one living-hinge slit) -- unlike
        add_cut, this is not a closed polygon representing material to remove;
        it's a line the laser cuts straight through, so kerf compensation
        (lib.kerf) doesn't apply the way it does to an outline or a hole.
        """
        self._add_stroke(points, CUT_COLOR, stroke_width)

    def _add_stroke(self, points: list[tuple[float, float]], color: str, stroke_width: float) -> None:
        if len(points) < 2:
            raise ValueError("a stroke needs at least 2 points")
        d = "M " + " L ".join(f"{x:.6f},{y:.6f}" for x, y in points)
        self._elements.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{stroke_width}" />'
        )

    def _add_path(self, geom: BaseGeometry, color: str, stroke_width: float) -> None:
        if geom.is_empty:
            return
        d = geometry_to_path_d(geom)
        self._elements.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{stroke_width}" fill-rule="evenodd" />'
        )

    def to_svg_string(self) -> str:
        header = (
            '<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{self.width}{self.unit}" height="{self.height}{self.unit}" '
            f'viewBox="0 0 {self.width} {self.height}">'
        )
        body = "\n".join(self._elements)
        return f"{header}\n{body}\n</svg>"

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.to_svg_string())


def save_layers(docs: list[SVGDocument], base_path: str) -> list[str]:
    """Write one file per layer: base_path 'design.svg' -> design_layer1.svg, design_layer2.svg, ..."""
    stem = base_path[: -len(".svg")] if base_path.endswith(".svg") else base_path
    paths = []
    for i, doc in enumerate(docs, start=1):
        p = f"{stem}_layer{i}.svg"
        doc.save(p)
        paths.append(p)
    return paths

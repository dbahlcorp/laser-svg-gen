"""Layered bathymetric/topographic relief map: real elevation data for a
bounding box, sliced into depth or height bands and stacked like the clock's
discs -- each layer is the polygon enclosing everything at or beyond one
threshold, so gluing the stack in order reproduces the basin/hill's shape as
a stepped relief ("wedding cake" model).

mode="underwater": layer 0 (bottom) is the smallest polygon (the deepest
spot only); each layer above it is shallower and larger, up to the full
underwater outline at the top -- a basin, widening toward the surface.

mode="land": layer 0 (bottom) is the largest polygon (nearly the full
footprint); each layer above it is higher and smaller, up to the peak at
the top -- a hill, narrowing toward its summit.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np
from shapely.affinity import affine_transform, translate

from lib import bathymetry, contours, kerf, registration, svg_io

Mode = Literal["underwater", "land"]


@dataclass
class BathymetrySpec:
    south: float
    north: float
    west: float
    east: float
    material_thickness: float
    api_key: str
    num_layers: int = 6
    demtype: str = "GEBCOIceTopo"
    max_dimension: float = 11.0  # inches, the longer side of the output sheets
    kerf: float = 0.006
    unit: str = "in"
    mode: Mode = "underwater"


def build(spec: BathymetrySpec) -> list[svg_io.SVGDocument]:
    if spec.num_layers < 2:
        raise ValueError("need at least 2 layers to make a relief stack")
    if spec.max_dimension <= 0:
        raise ValueError("max_dimension must be positive")

    grid = bathymetry.fetch_grid(spec.south, spec.north, spec.west, spec.east, spec.api_key, spec.demtype)
    data = grid.masked()

    if spec.mode == "underwater":
        sample = data[data <= 0]
    else:
        sample = data[data >= 0]
    if sample.size == 0:
        raise ValueError(
            f"no {'underwater' if spec.mode == 'underwater' else 'land'} data in this bounding box -- "
            "try a different area, or the other mode"
        )

    vmin, vmax = float(sample.min()), float(sample.max())
    if vmin == vmax:
        raise ValueError("this bounding box is perfectly flat in the requested mode -- nothing to layer")
    levels = np.linspace(vmin, vmax, spec.num_layers + 1)

    # Longitude degrees are physically shorter than latitude degrees by
    # cos(latitude); correct for that so the printed aspect ratio matches
    # the true shape instead of being stretched east-west.
    mean_lat_rad = math.radians((spec.south + spec.north) / 2.0)
    lon_scale = math.cos(mean_lat_rad)
    extent_x = grid.ncols * grid.cellsize * lon_scale
    extent_y = grid.nrows * grid.cellsize
    if extent_x >= extent_y:
        out_w = spec.max_dimension
        out_h = spec.max_dimension * extent_y / extent_x
    else:
        out_h = spec.max_dimension
        out_w = spec.max_dimension * extent_x / extent_y
    px_per_col = out_w / grid.ncols
    px_per_row = out_h / grid.nrows

    docs = []
    for i in range(spec.num_layers):
        threshold = levels[i + 1]
        if spec.mode == "underwater":
            mask = data.filled(1e9) <= threshold
        else:
            mask = data.filled(-1e9) >= threshold

        geom = contours.mask_polygons(mask)
        if geom.is_empty:
            raise ValueError(f"layer {i} produced no geometry -- try fewer num_layers or a larger bounding box")

        geom = affine_transform(geom, [px_per_col, 0, 0, px_per_row, 0, 0])

        margin = 0.25
        minx, miny, maxx, maxy = geom.bounds
        sheet_w = (maxx - minx) + margin * 2
        sheet_h = (maxy - miny) + margin * 2
        shifted = translate(geom, xoff=margin - minx, yoff=margin - miny)

        reg_holes = registration.registration_holes(sheet_w, sheet_h, hole_d=0.1, margin=0.2)
        if registration.collides_with_any(shifted, reg_holes):
            raise ValueError("registration holes collide with cut geometry -- increase max_dimension")

        doc = svg_io.SVGDocument(sheet_w, sheet_h, unit=spec.unit)
        doc.add_cut(kerf.offset_outer(shifted, spec.kerf))
        for rh in reg_holes:
            doc.add_cut(kerf.offset_hole(rh, spec.kerf))
        for mark in registration.tally_marks(i, sheet_w, sheet_h):
            doc.add_engrave(mark)
        docs.append(doc)

    return docs

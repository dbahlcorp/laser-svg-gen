"""Depth/elevation contour-band polygons from a 2D grid, via marching squares.

Each layer in a stacked relief model is the region at or beyond a threshold
value -- not a single contour line, but the polygon it encloses, so it can be
cut as one solid panel. Uses skimage.measure.find_contours on a padded
boolean mask (the padding guarantees every contour is a closed loop, never
one that runs off the array edge -- otherwise marching squares can hand back
open paths, which aren't polygons), then assembles the loops into shapely
polygons with simple hole handling: a loop fully contained inside a larger
loop becomes a hole in it (an island in a lake, a lake on an island, etc.).
This handles one level of nesting, not arbitrarily deep nesting -- fine for
the shapes real terrain/bathymetry usually produces, but a hole with its own
island inside it would be flattened rather than punched through correctly.
"""
from __future__ import annotations

import numpy as np
from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union
from skimage import measure


def mask_polygons(mask: np.ndarray) -> BaseGeometry:
    """The polygon(s) (with holes) enclosing True cells in a 2D boolean mask,
    in (col, row) coordinates -- i.e. (x, y) with x=column, y=row, matching
    the array's own index order, not any real-world unit. Callers rescale
    the result afterwards (see templates/bathymetry.py).
    """
    if mask.dtype != bool:
        raise ValueError("mask must be a boolean array")
    if mask.ndim != 2:
        raise ValueError("mask must be 2D")
    if not mask.any():
        return Polygon()

    padded = np.pad(mask.astype(float), pad_width=1, mode="constant", constant_values=0.0)
    raw_contours = measure.find_contours(padded, level=0.5)

    loops: list[Polygon] = []
    for contour in raw_contours:
        # find_contours yields (row, col) in the padded array; undo the pad
        # offset and flip to (x, y) = (col, row)
        pts = [(c - 1.0, r - 1.0) for r, c in contour]
        if len(pts) < 3:
            continue
        loop = Polygon(pts)
        if not loop.is_valid:
            loop = loop.buffer(0)  # heal self-touching marching-squares loops
        if loop.is_empty:
            continue
        if loop.geom_type == "Polygon":
            loops.append(loop)
        else:  # buffer(0) split a self-touching loop into a MultiPolygon
            loops.extend(g for g in loop.geoms if not g.is_empty)

    if not loops:
        return Polygon()

    loops.sort(key=lambda p: p.area, reverse=True)
    shells: list[Polygon] = []
    claimed = [False] * len(loops)
    for i, loop in enumerate(loops):
        if claimed[i]:
            continue
        holes = []
        for j in range(i + 1, len(loops)):
            if not claimed[j] and loop.contains(loops[j]):
                holes.append(loops[j].exterior.coords)
                claimed[j] = True
        shells.append(Polygon(loop.exterior.coords, holes))
        claimed[i] = True

    return unary_union(shells)

import numpy as np
import pytest

from lib import contours


def test_rejects_non_boolean_mask():
    with pytest.raises(ValueError):
        contours.mask_polygons(np.zeros((5, 5), dtype=float))


def test_rejects_non_2d_mask():
    with pytest.raises(ValueError):
        contours.mask_polygons(np.zeros((5, 5, 2), dtype=bool))


def test_empty_mask_returns_empty_geometry():
    mask = np.zeros((10, 10), dtype=bool)
    geom = contours.mask_polygons(mask)
    assert geom.is_empty


def test_full_mask_returns_geometry_spanning_the_array():
    mask = np.ones((10, 10), dtype=bool)
    geom = contours.mask_polygons(mask)
    assert not geom.is_empty
    minx, miny, maxx, maxy = geom.bounds
    assert minx < 1
    assert maxx > 8
    assert miny < 1
    assert maxy > 8


def test_single_square_blob_area_roughly_matches_cell_count():
    mask = np.zeros((20, 20), dtype=bool)
    mask[5:15, 5:15] = True  # a 10x10 block
    geom = contours.mask_polygons(mask)
    assert geom.area == pytest.approx(100, rel=0.05)


def test_two_disconnected_blobs_produce_two_shells():
    mask = np.zeros((20, 20), dtype=bool)
    mask[1:4, 1:4] = True
    mask[10:15, 10:15] = True
    geom = contours.mask_polygons(mask)
    assert geom.geom_type in ("MultiPolygon", "GeometryCollection")
    assert len(geom.geoms) == 2


def test_ring_shaped_mask_produces_a_hole():
    mask = np.zeros((20, 20), dtype=bool)
    mask[3:17, 3:17] = True
    mask[7:13, 7:13] = False  # punch a hole in the middle
    geom = contours.mask_polygons(mask)
    assert not geom.is_empty
    # outer area (14x14=196) minus the hole (6x6=36) roughly
    assert geom.area == pytest.approx(196 - 36, rel=0.1)


def test_coordinates_are_col_row_not_row_col():
    # a mask that's wider than it is tall should produce a wider-than-tall polygon
    mask = np.zeros((5, 20), dtype=bool)
    mask[:, :] = True
    geom = contours.mask_polygons(mask)
    minx, miny, maxx, maxy = geom.bounds
    assert (maxx - minx) > (maxy - miny)

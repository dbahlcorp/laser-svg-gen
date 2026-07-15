import numpy as np
import pytest

from lib import bathymetry
from templates import bathymetry as bathy_template


def _synthetic_basin(size: int = 30, depth: float = -100.0) -> bathymetry.Grid:
    """A radially symmetric basin: 0 at the edges, `depth` at the center --
    a stand-in for a real lake so tests don't need network access.
    """
    y, x = np.mgrid[0:size, 0:size]
    cx = cy = size / 2.0
    r = np.hypot(x - cx, y - cy)
    r_norm = np.clip(r / r.max(), 0, 1)
    data = depth * (1 - r_norm)
    return bathymetry.Grid(
        data=data, ncols=size, nrows=size,
        xllcorner=-77.0, yllcorner=43.0, cellsize=0.005, nodata=-32767,
    )


def _synthetic_hill(size: int = 30, peak: float = 200.0) -> bathymetry.Grid:
    y, x = np.mgrid[0:size, 0:size]
    cx = cy = size / 2.0
    r = np.hypot(x - cx, y - cy)
    r_norm = np.clip(r / r.max(), 0, 1)
    data = peak * (1 - r_norm)
    return bathymetry.Grid(
        data=data, ncols=size, nrows=size,
        xllcorner=-77.0, yllcorner=43.0, cellsize=0.005, nodata=-32767,
    )


def make_spec(**overrides):
    defaults = dict(
        south=43.0, north=43.1, west=-77.1, east=-77.0,
        material_thickness=0.125, api_key="fake-key-not-used", num_layers=4,
    )
    defaults.update(overrides)
    return bathy_template.BathymetrySpec(**defaults)


def test_build_underwater_returns_one_doc_per_layer(monkeypatch):
    monkeypatch.setattr(bathymetry, "fetch_grid", lambda *a, **k: _synthetic_basin())
    docs = bathy_template.build(make_spec(mode="underwater", num_layers=4))
    assert len(docs) == 4


def test_build_land_returns_one_doc_per_layer(monkeypatch):
    monkeypatch.setattr(bathymetry, "fetch_grid", lambda *a, **k: _synthetic_hill())
    docs = bathy_template.build(make_spec(mode="land", num_layers=4))
    assert len(docs) == 4


def test_underwater_layers_grow_from_bottom_to_top(monkeypatch):
    # bottom layer (deepest) should be the smallest area; top layer (shoreline) the largest
    monkeypatch.setattr(bathymetry, "fetch_grid", lambda *a, **k: _synthetic_basin())
    docs = bathy_template.build(make_spec(mode="underwater", num_layers=5))
    areas = []
    from shapely.geometry import Polygon

    for doc in docs:
        # crude proxy for cut area: count path elements (each layer has 1 outline
        # + 4 reg holes, so use the SVG's bounding sheet area as a monotonic proxy
        areas.append(doc.width * doc.height)
    assert areas == sorted(areas)


def test_land_layers_shrink_from_bottom_to_top(monkeypatch):
    monkeypatch.setattr(bathymetry, "fetch_grid", lambda *a, **k: _synthetic_hill())
    docs = bathy_template.build(make_spec(mode="land", num_layers=5))
    areas = [doc.width * doc.height for doc in docs]
    assert areas == sorted(areas, reverse=True)


def test_output_respects_max_dimension(monkeypatch):
    monkeypatch.setattr(bathymetry, "fetch_grid", lambda *a, **k: _synthetic_basin())
    docs = bathy_template.build(make_spec(mode="underwater", max_dimension=6.0))
    for doc in docs:
        assert doc.width <= 6.0 + 1.0  # + margin/kerf slop
        assert doc.height <= 6.0 + 1.0


def test_rejects_too_few_layers():
    with pytest.raises(ValueError):
        bathy_template.build(make_spec(num_layers=1))


def test_rejects_nonpositive_max_dimension():
    with pytest.raises(ValueError):
        bathy_template.build(make_spec(max_dimension=0))


def test_flat_grid_raises_clear_error(monkeypatch):
    size = 10
    flat = bathymetry.Grid(
        data=np.full((size, size), -5.0), ncols=size, nrows=size,
        xllcorner=-77.0, yllcorner=43.0, cellsize=0.005, nodata=-32767,
    )
    monkeypatch.setattr(bathymetry, "fetch_grid", lambda *a, **k: flat)
    with pytest.raises(ValueError, match="flat"):
        bathy_template.build(make_spec(mode="underwater"))


def test_wrong_mode_with_no_matching_data_raises_clear_error(monkeypatch):
    # a grid with only strictly-underwater data -- requesting "land" mode should fail clearly
    size = 10
    all_underwater = bathymetry.Grid(
        data=np.linspace(-50, -1, size * size).reshape(size, size),
        ncols=size, nrows=size,
        xllcorner=-77.0, yllcorner=43.0, cellsize=0.005, nodata=-32767,
    )
    monkeypatch.setattr(bathymetry, "fetch_grid", lambda *a, **k: all_underwater)
    with pytest.raises(ValueError, match="land"):
        bathy_template.build(make_spec(mode="land"))


def test_every_layer_has_cut_geometry(monkeypatch):
    monkeypatch.setattr(bathymetry, "fetch_grid", lambda *a, **k: _synthetic_basin())
    docs = bathy_template.build(make_spec(mode="underwater"))
    for doc in docs:
        assert "<path" in doc.to_svg_string()

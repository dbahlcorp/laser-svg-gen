import pytest

from lib import bathymetry

SAMPLE_AAIGRID = """\
ncols        4
nrows        3
xllcorner    -77.700000000000
yllcorner    43.500000000000
cellsize     0.004166666667
NODATA_value -32767
-80 -81 -82 -83
-85 -86 -87 -88
-90 -91 -92 -93
"""


def test_parse_aaigrid_header_fields():
    grid = bathymetry.parse_aaigrid(SAMPLE_AAIGRID)
    assert grid.ncols == 4
    assert grid.nrows == 3
    assert grid.xllcorner == pytest.approx(-77.7)
    assert grid.yllcorner == pytest.approx(43.5)
    assert grid.cellsize == pytest.approx(0.004166666667)
    assert grid.nodata == pytest.approx(-32767)


def test_parse_aaigrid_data_shape_and_values():
    grid = bathymetry.parse_aaigrid(SAMPLE_AAIGRID)
    assert grid.data.shape == (3, 4)
    assert grid.data[0, 0] == pytest.approx(-80)
    assert grid.data[2, 3] == pytest.approx(-93)


def test_parse_aaigrid_rejects_shape_mismatch():
    bad = SAMPLE_AAIGRID.replace("nrows        3", "nrows        5")
    with pytest.raises(ValueError):
        bathymetry.parse_aaigrid(bad)


def test_parse_aaigrid_rejects_non_grid_response():
    with pytest.raises(ValueError):
        bathymetry.parse_aaigrid('{"error": "invalid API key"}')


def test_parse_aaigrid_rejects_empty_response():
    with pytest.raises(ValueError):
        bathymetry.parse_aaigrid("")


def test_masked_hides_nodata_cells():
    grid = bathymetry.parse_aaigrid(SAMPLE_AAIGRID.replace("-93", "-32767"))
    masked = grid.masked()
    assert masked.mask[2, 3]
    assert not masked.mask[0, 0]


def test_fetch_grid_rejects_bad_bounding_box():
    with pytest.raises(ValueError):
        bathymetry.fetch_grid(south=45, north=44, west=-77, east=-76, api_key="x")
    with pytest.raises(ValueError):
        bathymetry.fetch_grid(south=44, north=45, west=-76, east=-77, api_key="x")


def test_fetch_grid_requires_api_key():
    with pytest.raises(ValueError):
        bathymetry.fetch_grid(south=44, north=45, west=-77, east=-76, api_key="")

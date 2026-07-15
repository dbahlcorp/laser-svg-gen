"""Live smoke tests against the real OpenTopography API. Skipped unless
OPENTOPO_API_KEY is set -- run manually with
`OPENTOPO_API_KEY=... pytest tests/test_bathymetry_live.py -v` to validate
against real data. Uses a bounding box within Lake Ontario, which (unlike
small inland lakes) has real bathymetric detail in GEBCO's ~450m global grid
-- see lib/bathymetry.py's docstring.
"""
import os

import pytest

from lib import bathymetry
from templates import bathymetry as bathy_template

API_KEY = os.environ.get("OPENTOPO_API_KEY")

pytestmark = pytest.mark.skipif(
    not API_KEY, reason="requires a live OpenTopography API credential (OPENTOPO_API_KEY)"
)

# a box within Lake Ontario, away from shore, confirmed to have real depth variation
LAKE_ONTARIO_BOUNDS = dict(south=43.15, north=43.95, west=-79.9, east=-76.2)


def test_fetch_grid_returns_real_underwater_depths():
    grid = bathymetry.fetch_grid(**LAKE_ONTARIO_BOUNDS, api_key=API_KEY)
    data = grid.masked()
    assert data.min() < -50  # Lake Ontario is genuinely deep


def test_full_relief_stack_builds_from_real_data():
    spec = bathy_template.BathymetrySpec(
        **LAKE_ONTARIO_BOUNDS, material_thickness=0.125, api_key=API_KEY,
        num_layers=6, mode="underwater", max_dimension=11.0,
    )
    docs = bathy_template.build(spec)
    assert len(docs) == 6
    sizes = [doc.width * doc.height for doc in docs]
    assert sizes == sorted(sizes)  # bottom (deepest) smallest -> top (shoreline) largest

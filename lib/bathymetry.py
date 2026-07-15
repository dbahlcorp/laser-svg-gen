"""Fetch elevation/bathymetry grids from OpenTopography's Global DEM API.

Uses the AAIGrid (Arc/Info ASCII Grid) output format rather than GeoTIFF -- a
plain-text row/column grid with a small fixed header, parseable with the
standard library and numpy alone. This sidesteps GDAL/rasterio, which are a
much worse version of the native-library-install problem cairosvg hit on
Windows (see preview/render.py) -- there's no equivalent portability trap
here since AAIGrid needs no native library at all.
"""
from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

import numpy as np

API_URL = "https://portal.opentopography.org/API/globaldem"

_HEADER_INT_KEYS = {"ncols", "nrows"}
_HEADER_FLOAT_KEYS = {"xllcorner", "yllcorner", "xllcenter", "yllcenter", "cellsize"}


@dataclass
class Grid:
    data: np.ndarray  # shape (nrows, ncols); data[0] is the northernmost row
    ncols: int
    nrows: int
    xllcorner: float  # longitude of the grid's west edge
    yllcorner: float  # latitude of the grid's south edge
    cellsize: float  # degrees per cell
    nodata: float

    def masked(self) -> np.ma.MaskedArray:
        return np.ma.masked_equal(self.data, self.nodata)


def fetch_grid(
    south: float,
    north: float,
    west: float,
    east: float,
    api_key: str,
    demtype: str = "GEBCOIceTopo",
) -> Grid:
    """Fetch a lon/lat-bounded elevation grid. Negative values are below sea
    level (bathymetric depth); positive values are land elevation.

    `demtype` defaults to GEBCOIceTopo, OpenTopography's global bathymetry +
    topography compilation -- its ~15 arc-second (~450m) resolution means
    small inland lakes usually show no real depth detail, only the
    surrounding land elevation. It's meaningful for ocean coastlines and
    large lakes (e.g. the Great Lakes), not small ponds.
    """
    if not (south < north and west < east):
        raise ValueError("require south < north and west < east")
    if not api_key:
        raise ValueError("api_key is required")

    params = {
        "demtype": demtype,
        "south": south,
        "north": north,
        "west": west,
        "east": east,
        "outputFormat": "AAIGrid",
        "API_Key": api_key,
    }
    url = f"{API_URL}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=60) as resp:
            text = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"OpenTopography request failed ({exc.code}): {body}") from exc

    return parse_aaigrid(text)


def parse_aaigrid(text: str) -> Grid:
    """Parse an ESRI/Arc-Info ASCII grid: a handful of `key value` header
    lines, then nrows lines of ncols whitespace-separated numbers.
    """
    lines = text.strip().splitlines()
    if not lines:
        raise ValueError("empty AAIGrid response")

    header: dict[str, float] = {}
    data_start = 0
    for idx, line in enumerate(lines):
        parts = line.split()
        if len(parts) != 2:
            data_start = idx
            break
        key = parts[0].lower()
        if key in _HEADER_INT_KEYS:
            header[key] = int(parts[1])
        elif key in _HEADER_FLOAT_KEYS:
            header[key] = float(parts[1])
        elif key == "nodata_value":
            header["nodata"] = float(parts[1])
        else:
            data_start = idx
            break
    else:
        raise ValueError("AAIGrid response has no data rows")

    if "ncols" not in header or "nrows" not in header:
        raise ValueError(
            f"response doesn't look like an AAIGrid (no ncols/nrows header) -- "
            f"first 300 chars: {text[:300]!r}"
        )

    rows = []
    for line in lines[data_start:]:
        if line.strip():
            rows.append([float(v) for v in line.split()])
    data = np.array(rows, dtype=float)

    ncols, nrows = int(header["ncols"]), int(header["nrows"])
    if data.shape != (nrows, ncols):
        raise ValueError(f"grid shape mismatch: header says {nrows}x{ncols}, parsed {data.shape}")

    return Grid(
        data=data,
        ncols=ncols,
        nrows=nrows,
        xllcorner=header.get("xllcorner", header.get("xllcenter", 0.0)),
        yllcorner=header.get("yllcorner", header.get("yllcenter", 0.0)),
        cellsize=header["cellsize"],
        nodata=header.get("nodata", -9999.0),
    )

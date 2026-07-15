import pytest

from interpret.interpret import dispatch
from interpret.schema import DesignSpec


def test_dispatch_clock_builds_expected_layer_count():
    spec = DesignSpec(
        template="clock",
        dimensions={"diameter": 11.0},
        material_thickness=0.25,
        layer_count=5,
    )
    docs = dispatch(spec)
    assert len(docs) == 5


def test_dispatch_clock_defaults_layer_count_when_none():
    spec = DesignSpec(
        template="clock",
        dimensions={"diameter": 8.0},
        material_thickness=0.25,
        layer_count=None,
    )
    docs = dispatch(spec)
    assert len(docs) == 5  # dispatch()'s default


def test_dispatch_clock_applies_style_params():
    spec = DesignSpec(
        template="clock",
        dimensions={"diameter": 8.0},
        material_thickness=0.25,
        layer_count=3,
        style_params={"num_hour_marks": 4, "tooth_count": 24},
    )
    docs = dispatch(spec)
    face = docs[-1]
    from lib import svg_io

    assert face.to_svg_string().count(svg_io.ENGRAVE_COLOR) >= 4


def test_dispatch_box_builds_five_panels():
    spec = DesignSpec(
        template="box",
        dimensions={"length": 6.0, "width": 4.0, "height": 3.0},
        material_thickness=0.125,
    )
    docs = dispatch(spec)
    assert set(docs.keys()) == {"bottom", "front", "back", "left", "right"}


def test_dispatch_box_lid_style_param_produces_hinged_back_panel():
    plain = dispatch(DesignSpec(
        template="box",
        dimensions={"length": 6.0, "width": 4.0, "height": 3.0},
        material_thickness=0.125,
    ))
    hinged = dispatch(DesignSpec(
        template="box",
        dimensions={"length": 6.0, "width": 4.0, "height": 3.0},
        material_thickness=0.125,
        style_params={"lid": True},
    ))
    assert hinged["back"].height > plain["back"].height


def test_dispatch_clock_numeral_style_param_engraves_numerals():
    spec = DesignSpec(
        template="clock",
        dimensions={"diameter": 8.0},
        material_thickness=0.25,
        style_params={"numeral_style": "roman"},
    )
    docs = dispatch(spec)
    assert "<path" in docs[-1].to_svg_string()


def test_dispatch_gear_builds_single_doc():
    spec = DesignSpec(
        template="gear",
        dimensions={"diameter": 4.0},
        material_thickness=0.25,
        style_params={"tooth_count": 20},
    )
    doc = dispatch(spec)
    assert "<path" in doc.to_svg_string()


def test_dispatch_ignores_unknown_style_params_keys():
    # An LLM-invented key should be silently dropped, not crash the dataclass
    spec = DesignSpec(
        template="gear",
        dimensions={"diameter": 4.0},
        material_thickness=0.25,
        style_params={"tooth_count": 16, "color": "gold"},
    )
    doc = dispatch(spec)
    assert "<path" in doc.to_svg_string()


def test_dispatch_bathymetry_requires_api_key(monkeypatch):
    monkeypatch.delenv("OPENTOPO_API_KEY", raising=False)
    spec = DesignSpec(
        template="bathymetry",
        dimensions={"south": 43.15, "north": 43.95, "west": -79.9, "east": -76.2},
        material_thickness=0.125,
    )
    with pytest.raises(ValueError, match="OPENTOPO_API_KEY"):
        dispatch(spec)


def test_dispatch_bathymetry_uses_explicit_api_key_and_style_params(monkeypatch):
    import numpy as np

    from lib import bathymetry as bathy_lib

    def fake_fetch(*args, **kwargs):
        size = 20
        y, x = np.mgrid[0:size, 0:size]
        cx = cy = size / 2.0
        r_norm = np.clip(np.hypot(x - cx, y - cy) / (size / 2.0), 0, 1)
        return bathy_lib.Grid(
            data=-100 * (1 - r_norm), ncols=size, nrows=size,
            xllcorner=-77.0, yllcorner=43.0, cellsize=0.005, nodata=-32767,
        )

    monkeypatch.setattr(bathy_lib, "fetch_grid", fake_fetch)

    spec = DesignSpec(
        template="bathymetry",
        dimensions={"south": 43.0, "north": 43.1, "west": -77.1, "east": -77.0},
        material_thickness=0.125,
        style_params={"num_layers": 3},
    )
    docs = dispatch(spec, opentopo_api_key="explicit-test-key")
    assert len(docs) == 3


def test_dispatch_custom_raises_with_notes():
    spec = DesignSpec(
        template="custom",
        dimensions={},
        material_thickness=0.25,
        notes="A hexagonal coaster with a radial_array of 6 notches.",
    )
    with pytest.raises(ValueError, match="hexagonal coaster"):
        dispatch(spec)


def test_design_spec_requires_material_thickness():
    with pytest.raises(Exception):
        DesignSpec(template="gear", dimensions={"diameter": 4.0})

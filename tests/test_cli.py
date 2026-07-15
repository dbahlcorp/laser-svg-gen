import pytest

import cli
from interpret.schema import DesignSpec
from templates import gear


def test_slugify_basic():
    assert cli.slugify("11 inch Gear Clock!!") == "11-inch-gear-clock"


def test_slugify_empty_falls_back_to_design():
    assert cli.slugify("###") == "design"


def test_slugify_truncates():
    long_text = "a" * 100
    assert len(cli.slugify(long_text, max_len=10)) == 10


def test_docs_from_build_result_normalizes_dict_list_and_single():
    doc = gear.build(gear.GearSpec(diameter=2.0, material_thickness=0.25))
    assert set(cli._docs_from_build_result({"a": doc, "b": doc}).keys()) == {"a", "b"}
    assert set(cli._docs_from_build_result([doc, doc]).keys()) == {"layer1", "layer2"}
    assert set(cli._docs_from_build_result(doc).keys()) == {"design"}


def test_write_design_creates_svg_and_readme(tmp_path):
    spec = DesignSpec(
        template="gear",
        dimensions={"diameter": 2.0},
        material_thickness=0.25,
        style_params={"tooth_count": 12},
        notes="a small test gear",
    )
    doc = gear.build(gear.GearSpec(diameter=2.0, material_thickness=0.25, tooth_count=12))
    outdir = tmp_path / "design"
    cli.write_design(spec, doc, outdir)

    assert (outdir / "design.svg").exists()
    assert (outdir / "README.md").exists()
    readme = (outdir / "README.md").read_text(encoding="utf-8")
    assert "gear" in readme
    assert "a small test gear" in readme
    assert "design.svg" in readme


def test_write_design_box_produces_one_file_per_panel(tmp_path):
    from templates import box

    spec = DesignSpec(
        template="box",
        dimensions={"length": 6.0, "width": 4.0, "height": 3.0},
        material_thickness=0.125,
    )
    result = box.build(box.BoxSpec(length=6.0, width=4.0, height=3.0, material_thickness=0.125))
    outdir = tmp_path / "box_design"
    cli.write_design(spec, result, outdir)

    for name in ("bottom", "front", "back", "left", "right"):
        assert (outdir / f"{name}.svg").exists()


def test_main_full_flow_with_monkeypatched_interpret(tmp_path, monkeypatch):
    spec = DesignSpec(
        template="gear",
        dimensions={"diameter": 3.0},
        material_thickness=0.25,
        style_params={"tooth_count": 14},
    )
    monkeypatch.setattr(cli, "interpret", lambda description: spec)

    outdir = tmp_path / "out"
    rc = cli.main(["a small test gear", "--outdir", str(outdir)])

    assert rc == 0
    assert (outdir / "design.svg").exists()
    assert (outdir / "README.md").exists()


def test_main_custom_template_returns_nonzero_and_writes_nothing(tmp_path, monkeypatch):
    spec = DesignSpec(
        template="custom",
        dimensions={},
        material_thickness=0.25,
        notes="not a template we support",
    )
    monkeypatch.setattr(cli, "interpret", lambda description: spec)

    outdir = tmp_path / "out"
    rc = cli.main(["something weird", "--outdir", str(outdir)])

    assert rc == 1
    assert not outdir.exists()


def test_main_custom_template_with_allow_custom_builds_and_warns_in_readme(tmp_path, monkeypatch):
    from templates import gear

    spec = DesignSpec(
        template="custom",
        dimensions={},
        material_thickness=0.25,
        notes="a hexagonal honeycomb shelf",
    )
    monkeypatch.setattr(cli, "interpret", lambda description: spec)

    captured = {}

    def fake_dispatch(spec, opentopo_api_key=None, allow_custom=False, description=""):
        captured["allow_custom"] = allow_custom
        captured["description"] = description
        return gear.build(gear.GearSpec(diameter=2.0, material_thickness=0.25))

    monkeypatch.setattr(cli, "dispatch", fake_dispatch)

    outdir = tmp_path / "out"
    rc = cli.main(["a hexagonal honeycomb shelf", "--outdir", str(outdir), "--allow-custom"])

    assert rc == 0
    assert captured["allow_custom"] is True
    assert captured["description"] == "a hexagonal honeycomb shelf"
    readme = (outdir / "README.md").read_text(encoding="utf-8")
    assert "AI-composed design" in readme


def test_main_interpret_error_returns_nonzero(monkeypatch):
    def boom(description):
        raise RuntimeError("no API key")

    monkeypatch.setattr(cli, "interpret", boom)
    rc = cli.main(["anything"])
    assert rc == 2


def test_main_dispatch_error_returns_nonzero_and_writes_nothing(tmp_path, monkeypatch):
    spec = DesignSpec(
        template="bathymetry",
        dimensions={"south": 43.0, "north": 43.1, "west": -77.1, "east": -77.0},
        material_thickness=0.125,
    )
    monkeypatch.setattr(cli, "interpret", lambda description: spec)

    def boom(spec, opentopo_api_key=None, allow_custom=False, description=""):
        raise ValueError("template='bathymetry' needs an OpenTopography API key")

    monkeypatch.setattr(cli, "dispatch", boom)

    outdir = tmp_path / "out"
    rc = cli.main(["a relief map of some lake", "--outdir", str(outdir)])

    assert rc == 3
    assert not outdir.exists()


def test_main_passes_opentopo_api_key_from_environment(monkeypatch, tmp_path):
    from templates import gear

    spec = DesignSpec(template="gear", dimensions={"diameter": 2.0}, material_thickness=0.25)
    monkeypatch.setattr(cli, "interpret", lambda description: spec)
    monkeypatch.setenv("OPENTOPO_API_KEY", "env-test-key")

    captured = {}

    def fake_dispatch(spec, opentopo_api_key=None, allow_custom=False, description=""):
        captured["key"] = opentopo_api_key
        return gear.build(gear.GearSpec(diameter=2.0, material_thickness=0.25))

    monkeypatch.setattr(cli, "dispatch", fake_dispatch)

    outdir = tmp_path / "out"
    rc = cli.main(["a tiny gear", "--outdir", str(outdir)])

    assert rc == 0
    assert captured["key"] == "env-test-key"


def test_main_default_outdir_uses_slug_and_timestamp(monkeypatch, tmp_path):
    spec = DesignSpec(
        template="gear",
        dimensions={"diameter": 2.0},
        material_thickness=0.25,
    )
    monkeypatch.setattr(cli, "interpret", lambda description: spec)
    monkeypatch.chdir(tmp_path)

    rc = cli.main(["a tiny gear for testing"])
    assert rc == 0
    generated = list((tmp_path / "output").iterdir())
    assert len(generated) == 1
    assert generated[0].name.startswith("a-tiny-gear-for-testing-")


# -- --nest --------------------------------------------------------------

def test_parse_sheet_size_valid():
    assert cli._parse_sheet_size("12x24") == (12.0, 24.0)
    assert cli._parse_sheet_size("12.5 X 24") == (12.5, 24.0)


def test_parse_sheet_size_rejects_bad_format():
    with pytest.raises(ValueError):
        cli._parse_sheet_size("not-a-size")


def test_nest_result_combines_box_panels_onto_fewer_sheets(tmp_path):
    from templates import box

    result = box.build(box.BoxSpec(length=6.0, width=4.0, height=3.0, material_thickness=0.125))
    nested = cli._nest_result(result, sheet_w=24.0, sheet_h=24.0)
    assert len(nested) >= 1
    assert len(nested) < 5  # fewer sheets than the 5 original per-panel sheets


def test_main_with_nest_flag_writes_nested_sheets(tmp_path, monkeypatch):
    from templates import box

    spec = DesignSpec(
        template="box",
        dimensions={"length": 6.0, "width": 4.0, "height": 3.0},
        material_thickness=0.125,
    )
    monkeypatch.setattr(cli, "interpret", lambda description: spec)
    monkeypatch.setattr(
        cli, "dispatch",
        lambda spec, opentopo_api_key=None, allow_custom=False, description="": box.build(box.BoxSpec(length=6.0, width=4.0, height=3.0, material_thickness=0.125)),
    )

    outdir = tmp_path / "out"
    rc = cli.main(["a box", "--outdir", str(outdir), "--nest", "24x24"])

    assert rc == 0
    svgs = list(outdir.glob("nested_sheet*.svg"))
    assert svgs
    assert not (outdir / "bottom.svg").exists()  # replaced, not added alongside


def test_main_with_nest_mode_shape_writes_nested_sheets(tmp_path, monkeypatch):
    from templates import box

    spec = DesignSpec(
        template="box",
        dimensions={"length": 6.0, "width": 4.0, "height": 3.0},
        material_thickness=0.125,
    )
    monkeypatch.setattr(cli, "interpret", lambda description: spec)
    monkeypatch.setattr(
        cli, "dispatch",
        lambda spec, opentopo_api_key=None, allow_custom=False, description="": box.build(box.BoxSpec(length=6.0, width=4.0, height=3.0, material_thickness=0.125)),
    )

    outdir = tmp_path / "out"
    rc = cli.main(["a box", "--outdir", str(outdir), "--nest", "24x24", "--nest-mode", "shape"])

    assert rc == 0
    assert list(outdir.glob("nested_sheet*.svg"))


def test_nest_result_shape_mode_uses_shape_aware_packer(monkeypatch):
    from templates import box

    result = box.build(box.BoxSpec(length=6.0, width=4.0, height=3.0, material_thickness=0.125))
    called = {}

    def fake_shape_aware(parts, sheet_w, sheet_h):
        called["used"] = True
        from lib import layout as layout_module

        return layout_module.nest_parts(parts, sheet_w, sheet_h)  # delegate for a valid result

    monkeypatch.setattr(cli.layout, "nest_parts_shape_aware", fake_shape_aware)
    cli._nest_result(result, sheet_w=24.0, sheet_h=24.0, mode="shape")
    assert called.get("used")


def test_main_nest_error_returns_nonzero(tmp_path, monkeypatch):
    from templates import box

    spec = DesignSpec(
        template="box",
        dimensions={"length": 6.0, "width": 4.0, "height": 3.0},
        material_thickness=0.125,
    )
    monkeypatch.setattr(cli, "interpret", lambda description: spec)
    monkeypatch.setattr(
        cli, "dispatch",
        lambda spec, opentopo_api_key=None, allow_custom=False, description="": box.build(box.BoxSpec(length=6.0, width=4.0, height=3.0, material_thickness=0.125)),
    )

    outdir = tmp_path / "out"
    # a panel won't fit on a sheet this tiny
    rc = cli.main(["a box", "--outdir", str(outdir), "--nest", "1x1"])

    assert rc == 4


# -- --material-cost-per-sqft ---------------------------------------------

def test_main_with_cost_estimate_writes_readme_section(tmp_path, monkeypatch):
    spec = DesignSpec(template="gear", dimensions={"diameter": 2.0}, material_thickness=0.25)
    monkeypatch.setattr(cli, "interpret", lambda description: spec)

    outdir = tmp_path / "out"
    rc = cli.main(["a tiny gear", "--outdir", str(outdir), "--material-cost-per-sqft", "5.0"])

    assert rc == 0
    readme = (outdir / "README.md").read_text(encoding="utf-8")
    assert "Material estimate" in readme
    assert "Estimated cost" in readme


def test_estimate_cost_computation():
    from lib.svg_io import SVGDocument

    doc = SVGDocument(12, 12)  # 144 sq in = 1 sq ft
    sqft, cost = cli._estimate_cost({"a": doc}, cost_per_sqft=10.0)
    assert sqft == pytest.approx(1.0)
    assert cost == pytest.approx(10.0)


# -- --kerf-test ------------------------------------------------------------

def test_main_kerf_test_writes_files_without_any_api_call(tmp_path, monkeypatch):
    # interpret/dispatch must never be touched in --kerf-test mode
    def boom(*a, **k):
        raise AssertionError("should not be called in --kerf-test mode")

    monkeypatch.setattr(cli, "interpret", boom)
    monkeypatch.setattr(cli, "dispatch", boom)

    outdir = tmp_path / "out"
    rc = cli.main(["--kerf-test", "--outdir", str(outdir), "--material-thickness", "0.25"])

    assert rc == 0
    assert (outdir / "kerf_test.svg").exists()
    readme = (outdir / "README.md").read_text(encoding="utf-8")
    assert "kerf" in readme.lower()


# -- --batch ------------------------------------------------------------

def test_main_batch_processes_each_line(tmp_path, monkeypatch):
    batch_file = tmp_path / "descriptions.txt"
    batch_file.write_text("a tiny gear one\n# a comment line\n\na tiny gear two\n", encoding="utf-8")

    specs = {
        "a tiny gear one": DesignSpec(template="gear", dimensions={"diameter": 2.0}, material_thickness=0.25),
        "a tiny gear two": DesignSpec(template="gear", dimensions={"diameter": 3.0}, material_thickness=0.25),
    }
    monkeypatch.setattr(cli, "interpret", lambda description: specs[description])
    monkeypatch.chdir(tmp_path)

    rc = cli.main(["--batch", str(batch_file)])

    assert rc == 0
    generated = list((tmp_path / "output").iterdir())
    assert len(generated) == 2


def test_main_batch_continues_past_individual_failures(tmp_path, monkeypatch):
    batch_file = tmp_path / "descriptions.txt"
    batch_file.write_text("good one\nbad one\n", encoding="utf-8")

    def fake_interpret(description):
        if description == "bad one":
            raise RuntimeError("interpretation failed")
        return DesignSpec(template="gear", dimensions={"diameter": 2.0}, material_thickness=0.25)

    monkeypatch.setattr(cli, "interpret", fake_interpret)
    monkeypatch.chdir(tmp_path)

    rc = cli.main(["--batch", str(batch_file)])

    assert rc == 6  # nonzero: at least one line failed
    generated = list((tmp_path / "output").iterdir())
    assert len(generated) == 1  # only the good one wrote a directory


def test_main_batch_and_description_together_errors(capsys):
    with pytest.raises(SystemExit):
        cli.main(["a description", "--batch", "somefile.txt"])


def test_main_no_args_errors():
    with pytest.raises(SystemExit):
        cli.main([])


def test_main_batch_missing_file_returns_nonzero(tmp_path):
    rc = cli.main(["--batch", str(tmp_path / "does_not_exist.txt")])
    assert rc == 5


# -- material thickness caveat in README ----------------------------------

def test_readme_flags_nominal_material_thickness(tmp_path, monkeypatch):
    spec = DesignSpec(template="gear", dimensions={"diameter": 2.0}, material_thickness=0.25)
    monkeypatch.setattr(cli, "interpret", lambda description: spec)

    outdir = tmp_path / "out"
    rc = cli.main(["a tiny gear", "--outdir", str(outdir)])

    assert rc == 0
    readme = (outdir / "README.md").read_text(encoding="utf-8")
    assert "Material note" in readme

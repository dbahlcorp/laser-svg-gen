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

    def boom(spec, opentopo_api_key=None):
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

    def fake_dispatch(spec, opentopo_api_key=None):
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

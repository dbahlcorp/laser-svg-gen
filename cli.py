"""Entry point: python cli.py "your description" [options]

Turns a plain-language laser-cut design description into ready-to-cut SVGs, a
per-design README, and (best-effort, if a local SVG rasterizer is available)
PNG previews. Requires ANTHROPIC_API_KEY to be set -- the description is
interpreted by interpret/interpret.py, which calls the Claude API. Requests
for the "bathymetry" template additionally need OPENTOPO_API_KEY set (free
key at opentopography.org).

Other modes:
  --batch FILE      process one description per line from a text file
  --nest WxH        re-nest the design's parts onto shared WxH sheets
  --kerf-test       generate a kerf calibration pattern, no API call needed
  --allow-custom    let Claude compose primitives directly (validated, but
                     experimental) for requests that don't match a template,
                     instead of just describing what a human should build
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from interpret.interpret import dispatch, interpret
from interpret.schema import DesignSpec
from lib import layout, materials
from lib.svg_io import SVGDocument
from preview.render import RendererUnavailable, render_svg_to_png
from templates import kerf_test


def slugify(text: str, max_len: int = 40) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len] or "design"


def _docs_from_build_result(result) -> dict[str, SVGDocument]:
    """Normalize each template's return shape (clock: list, box: dict, gear:
    a single doc) into a uniform name -> SVGDocument mapping for file output.
    """
    if isinstance(result, dict):
        return result
    if isinstance(result, list):
        return {f"layer{i + 1}": doc for i, doc in enumerate(result)}
    return {"design": result}


def _parse_sheet_size(text: str) -> tuple[float, float]:
    match = re.fullmatch(r"\s*([\d.]+)\s*[xX]\s*([\d.]+)\s*", text)
    if not match:
        raise ValueError(f"--nest expects WIDTHxHEIGHT (e.g. 12x24), got {text!r}")
    return float(match.group(1)), float(match.group(2))


def _nest_result(result, sheet_w: float, sheet_h: float, mode: str = "shelf") -> dict[str, SVGDocument]:
    """Re-nest a built design's parts (pulled from each part's own cut_geometry,
    see lib.svg_io) onto shared sheet_w x sheet_h sheets, replacing the
    per-part auto-sized sheets that _docs_from_build_result would otherwise
    produce. mode="shelf" is the fast bounding-box packer; mode="shape" is
    the slower but tighter shape-aware packer (see lib.layout).
    """
    docs = _docs_from_build_result(result)
    unit = next(iter(docs.values())).unit if docs else "in"
    parts = [(name, doc.cut_geometry) for name, doc in docs.items() if not doc.cut_geometry.is_empty]
    if not parts:
        raise ValueError("nothing to nest -- the design produced no cut geometry")
    if mode == "shape":
        nested = layout.nest_parts_shape_aware(parts, sheet_w, sheet_h)
    else:
        nested = layout.nest_parts(parts, sheet_w, sheet_h)
    sheets = layout.build_nested_sheets(nested, sheet_w, sheet_h, unit=unit)
    return {f"nested_sheet{i + 1}": doc for i, doc in enumerate(sheets)}


def _estimate_cost(docs: dict[str, SVGDocument], cost_per_sqft: float) -> tuple[float, float]:
    """Total sheet area actually generated (every output sheet's full
    rectangle, not just the cut shapes) converted to sq ft, and the estimated
    cost at cost_per_sqft. This reflects whatever sheets were written --
    combine with --nest for a realistic "how many stock sheets do I need"
    estimate; without it, it's the sum of each part's own auto-sized sheet.
    """
    total_sqin = 0.0
    for doc in docs.values():
        area = doc.width * doc.height
        if doc.unit == "mm":
            area /= 25.4**2
        total_sqin += area
    total_sqft = total_sqin / 144.0
    return total_sqft, total_sqft * cost_per_sqft


def _build_readme(
    spec: DesignSpec,
    svg_names: list[str],
    png_names: list[str],
    cost_info: tuple[float, float] | None = None,
) -> str:
    lines = [
        f"# {spec.template} design",
        "",
        f"- Template: `{spec.template}`",
        f"- Dimensions: {spec.dimensions}",
        f"- Material thickness: {spec.material_thickness}in",
    ]
    if spec.layer_count:
        lines.append(f"- Layers: {spec.layer_count}")
    if spec.style_params:
        lines.append(f"- Style params: {spec.style_params}")
    if spec.notes:
        lines += ["", "## Notes from the interpreter", "", spec.notes]

    if spec.template == "custom":
        lines += [
            "",
            "## AI-composed design -- inspect before cutting",
            "",
            "This design was composed directly by Claude from raw primitives (circles, rings, "
            "polygons, etc.), not built from a tested template like the others this generator "
            "produces. It passed automated sanity checks (no negative sizes, nothing exceeds the "
            "sheet bounds), but review the SVG yourself before sending it to a laser.",
        ]

    thickness_note = materials.caveat_for(spec.material_thickness)
    if thickness_note:
        lines += ["", "## Material note", "", thickness_note]

    if cost_info:
        total_sqft, total_cost = cost_info
        lines += [
            "",
            "## Material estimate",
            "",
            f"- Total sheet area: {total_sqft:.2f} sq ft",
            f"- Estimated cost: ${total_cost:.2f}",
        ]

    lines += ["", "## Files (red = cut, blue = engrave)", ""]
    for name in svg_names:
        lines.append(f"- `{name}`")
    if png_names:
        lines += ["", "## Previews", ""]
        for name in png_names:
            lines.append(f"![{name}]({name})")
    return "\n".join(lines) + "\n"


def write_design(spec: DesignSpec, result, outdir: Path, cost_per_sqft: float | None = None) -> Path:
    """Write every SVG in `result`, a best-effort PNG preview for each, and a
    README describing the design, into `outdir`. Returns `outdir`.
    """
    outdir.mkdir(parents=True, exist_ok=True)
    docs = _docs_from_build_result(result)

    svg_names: list[str] = []
    png_names: list[str] = []
    for name, doc in docs.items():
        svg_path = outdir / f"{name}.svg"
        doc.save(str(svg_path))
        svg_names.append(svg_path.name)

        png_path = svg_path.with_suffix(".png")
        try:
            render_svg_to_png(svg_path, png_path)
            png_names.append(png_path.name)
        except RendererUnavailable:
            pass  # previews are a convenience; the SVG is the real deliverable

    cost_info = _estimate_cost(docs, cost_per_sqft) if cost_per_sqft else None
    (outdir / "README.md").write_text(_build_readme(spec, svg_names, png_names, cost_info), encoding="utf-8")
    if cost_info:
        print(f"Estimated material: {cost_info[0]:.2f} sq ft (~${cost_info[1]:.2f})")
    return outdir


def _write_kerf_test(outdir: Path, spec: kerf_test.KerfTestSpec) -> Path:
    outdir.mkdir(parents=True, exist_ok=True)
    doc = kerf_test.build(spec)
    doc.save(str(outdir / "kerf_test.svg"))
    readme = "\n".join([
        "# kerf calibration test",
        "",
        f"- Material thickness: {spec.material_thickness}in",
        f"- Kerf range tested: {spec.kerf_min}in to {spec.kerf_max}in, step {spec.kerf_step}in",
        "",
        "## How to use",
        "",
        "Cut kerf_test.svg on your actual laser and material. Test-fit each numbered",
        "comb tooth into the reference slot -- the tooth that fits snugly (not loose,",
        "not forced) is labeled with your laser's real kerf for this material and",
        "power/speed setting. Use that value as `kerf=` for future designs.",
        "",
        "## Files",
        "",
        "- `kerf_test.svg`",
    ]) + "\n"
    (outdir / "README.md").write_text(readme, encoding="utf-8")
    return outdir


def _run_one(description: str, args: argparse.Namespace, outdir: Path) -> int:
    """Interpret, build, and write one description. Returns an exit code."""
    try:
        spec = interpret(description)
    except Exception as exc:  # network/auth/API errors -- surface plainly, no traceback
        print(f"Could not interpret the description: {exc}", file=sys.stderr)
        return 2

    if spec.template == "custom" and not args.allow_custom:
        print("This description doesn't match an existing template (clock/box/gear/bathymetry).")
        print(f"Interpreter notes: {spec.notes}")
        print("No files were generated -- pass --allow-custom to let Claude compose primitives")
        print("directly (validated, but experimental), or design this by hand.")
        return 1

    try:
        result = dispatch(
            spec,
            opentopo_api_key=os.environ.get("OPENTOPO_API_KEY"),
            allow_custom=args.allow_custom,
            description=description,
        )
    except Exception as exc:  # missing API key, no data in the bounding box, failed validation, etc.
        print(f"Could not build the design: {exc}", file=sys.stderr)
        return 3

    if args.nest:
        try:
            sheet_w, sheet_h = _parse_sheet_size(args.nest)
            result = _nest_result(result, sheet_w, sheet_h, mode=args.nest_mode)
        except ValueError as exc:
            print(f"Could not nest the design: {exc}", file=sys.stderr)
            return 4

    write_design(spec, result, outdir, cost_per_sqft=args.material_cost_per_sqft)
    print(f"Wrote {spec.template} design to {outdir}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("description", nargs="?", help="e.g. '11 inch gear clock, 5 layers, 1/4 inch acrylic'")
    parser.add_argument(
        "--outdir",
        default=None,
        help="output directory (default: ./output/<slug>-<timestamp>; in --batch mode, the parent directory for each design's own subfolder)",
    )
    parser.add_argument(
        "--batch",
        metavar="FILE",
        default=None,
        help="path to a text file with one description per line (blank lines and lines starting with # are skipped); runs each independently and keeps going past individual failures",
    )
    parser.add_argument(
        "--nest",
        metavar="WIDTHxHEIGHT",
        default=None,
        help="re-nest the design's parts onto shared sheets of this size (design units, e.g. --nest 12x24), instead of one auto-sized sheet per part",
    )
    parser.add_argument(
        "--nest-mode",
        choices=("shelf", "shape"),
        default="shelf",
        help="only used with --nest: 'shelf' (default) is a fast bounding-box packer; "
        "'shape' is a slower but tighter shape-aware packer that can nest a part into "
        "another's concave negative space (e.g. a ring's own hole)",
    )
    parser.add_argument(
        "--material-cost-per-sqft",
        type=float,
        default=None,
        help="if given, estimate total material cost from the sheet area actually generated (combine with --nest for a realistic stock-sheet estimate)",
    )
    parser.add_argument(
        "--kerf-test",
        action="store_true",
        help="generate a kerf calibration test pattern and exit -- no description or API call needed",
    )
    parser.add_argument(
        "--material-thickness",
        type=float,
        default=0.125,
        help="material thickness in inches, only used with --kerf-test",
    )
    parser.add_argument(
        "--allow-custom",
        action="store_true",
        help="when a description doesn't match a template, let Claude compose primitives directly "
        "(validated, but experimental) instead of just describing what a human should build",
    )
    args = parser.parse_args(argv)

    if args.kerf_test:
        outdir = Path(args.outdir) if args.outdir else Path("output") / f"kerf-test-{datetime.now():%Y%m%d-%H%M%S}"
        _write_kerf_test(outdir, kerf_test.KerfTestSpec(material_thickness=args.material_thickness))
        print(f"Wrote kerf calibration test to {outdir}")
        return 0

    if not args.description and not args.batch:
        parser.error("provide a description, or --batch FILE, or --kerf-test")
    if args.description and args.batch:
        parser.error("provide either a description or --batch, not both")

    if args.batch:
        batch_path = Path(args.batch)
        try:
            lines = [
                line.strip()
                for line in batch_path.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.strip().startswith("#")
            ]
        except OSError as exc:
            print(f"Could not read --batch file: {exc}", file=sys.stderr)
            return 5
        if not lines:
            print("--batch file has no descriptions to process", file=sys.stderr)
            return 5

        base = Path(args.outdir) if args.outdir else Path("output")
        succeeded = failed = 0
        for description in lines:
            outdir = base / f"{slugify(description)}-{datetime.now():%Y%m%d-%H%M%S}"
            print(f"--- {description}")
            rc = _run_one(description, args, outdir)
            if rc == 0:
                succeeded += 1
            else:
                failed += 1
        print(f"\nBatch complete: {succeeded} succeeded, {failed} failed")
        return 0 if failed == 0 else 6

    outdir = (
        Path(args.outdir)
        if args.outdir
        else Path("output") / f"{slugify(args.description)}-{datetime.now():%Y%m%d-%H%M%S}"
    )
    return _run_one(args.description, args, outdir)


if __name__ == "__main__":
    sys.exit(main())

"""Entry point: python cli.py "your description" [--outdir DIR]

Turns a plain-language laser-cut design description into ready-to-cut SVGs, a
per-design README, and (best-effort, if a local SVG rasterizer is available)
PNG previews. Requires ANTHROPIC_API_KEY to be set -- the description is
interpreted by lib/../interpret/interpret.py, which calls the Claude API.
Requests for the "bathymetry" template additionally need OPENTOPO_API_KEY set
(free key at opentopography.org).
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
from lib.svg_io import SVGDocument
from preview.render import RendererUnavailable, render_svg_to_png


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


def _build_readme(spec: DesignSpec, svg_names: list[str], png_names: list[str]) -> str:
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
    lines += ["", "## Files (red = cut, blue = engrave)", ""]
    for name in svg_names:
        lines.append(f"- `{name}`")
    if png_names:
        lines += ["", "## Previews", ""]
        for name in png_names:
            lines.append(f"![{name}]({name})")
    return "\n".join(lines) + "\n"


def write_design(spec: DesignSpec, result, outdir: Path) -> Path:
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

    (outdir / "README.md").write_text(_build_readme(spec, svg_names, png_names), encoding="utf-8")
    return outdir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("description", help="e.g. '11 inch gear clock, 5 layers, 1/4 inch acrylic'")
    parser.add_argument(
        "--outdir",
        default=None,
        help="output directory (default: ./output/<slug>-<timestamp>)",
    )
    args = parser.parse_args(argv)

    try:
        spec = interpret(args.description)
    except Exception as exc:  # network/auth/API errors -- surface plainly, no traceback
        print(f"Could not interpret the description: {exc}", file=sys.stderr)
        return 2

    if spec.template == "custom":
        print("This description doesn't match an existing template (clock/box/gear/bathymetry).")
        print(f"Interpreter notes: {spec.notes}")
        print("No files were generated -- this needs a human to design by hand.")
        return 1

    try:
        result = dispatch(spec, opentopo_api_key=os.environ.get("OPENTOPO_API_KEY"))
    except Exception as exc:  # missing API key, no data in the bounding box, etc.
        print(f"Could not build the design: {exc}", file=sys.stderr)
        return 3

    outdir = (
        Path(args.outdir)
        if args.outdir
        else Path("output") / f"{slugify(args.description)}-{datetime.now():%Y%m%d-%H%M%S}"
    )
    write_design(spec, result, outdir)
    print(f"Wrote {spec.template} design to {outdir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

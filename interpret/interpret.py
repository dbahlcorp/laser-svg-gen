"""Claude API call: plain-language description -> DesignSpec -> template dispatch.

The default path is the four templates (clock/box/gear/bathymetry). A
"custom" DesignSpec is returned as data for a human to review, not executed
by default -- composing raw primitives for open-ended requests is opt-in via
allow_custom=True (CLI: --allow-custom), which hands off to interpret/custom.py
for a second, constrained-and-validated composition step. This two-tier
default matches the project plan ("guardrailed version working and
trustworthy first" -- template dispatch needs no opt-in; primitive
composition does).
"""
from __future__ import annotations

import dataclasses
import os
from typing import Any

import anthropic

from interpret.schema import DesignSpec
from templates import bathymetry, box, clock, gear

MODEL = "claude-opus-4-8"

SYSTEM_PROMPT = """You turn plain-language laser-cut design requests into a structured DesignSpec \
for a laser-cutting design generator.

Available templates and their required `dimensions` keys (all values in inches):
- "clock": a multi-layer gear clock. dimensions: {"diameter": <in>}.
  style_params may include: tooth_count, num_hour_marks, center_hole_d, standoff_hole_d, standoff_count,
  numeral_style (one of "ticks" [plain line marks, the default], "arabic" [1, 2, 3...], "roman" [I, II, III...] --
  set this whenever the user asks for numbers, digits, or numerals on the face).
  layer_count applies here (default 5 if the user doesn't say).
- "box": a finger-jointed box (bottom + 4 walls). Open-top by default. If the user asks for a lid, a
  hinged lid, or something that folds/closes shut, set style_params.lid = true -- this cuts the lid as
  one continuous piece with the back wall, joined by a living-hinge (flexible slit) band, not a separate
  glued-on lid. Related style_params (only set these if the user gives a reason to change them from their
  defaults): hinge_band (inches, height of the flexible strip -- default 0.4), hinge_slit_length,
  hinge_slit_gap, hinge_row_pitch (finer control over the hinge's flex/stiffness, default reasonable values
  if omitted). dimensions: {"length": <in>, "width": <in>, "height": <in>}.
  Other style_params: finger_width. layer_count does not apply -- leave it null.
- "gear": a single-piece spur gear with true involute teeth (meshes correctly with another gear
  of the same module -- diameter/tooth_count -- and pressure_angle_deg) and a shaft hole.
  dimensions: {"diameter": <in>} (this is the pitch diameter; teeth extend about one module beyond it).
  style_params may include: tooth_count, pressure_angle_deg (standard is 20, rarely needs changing),
  shaft_hole_d, spoke_count. layer_count does not apply -- leave it null.
- "bathymetry": a layered relief map of real elevation/depth data, stacked like the clock's discs --
  each layer is a solid panel for one depth or height band, so the glued stack forms a stepped
  "wedding cake" model of a lake bed or hill. dimensions: {"south": <deg>, "north": <deg>,
  "west": <deg>, "east": <deg>} -- an approximate lat/lon bounding box for the named place, filled in
  from your own geographic knowledge (west/east are negative for western longitudes). style_params may
  include: mode ("underwater" [default -- lakes, bays, seas] or "land" [hills, mountains]), num_layers
  (default 6), max_dimension (inches, the longest side of the output, default 11), demtype.
  layer_count does not apply -- leave it null (use style_params.num_layers instead).
  IMPORTANT caveat: the underlying data is a global ~450m-resolution grid. It has real depth/relief
  detail for oceans, seas, and large lakes (the Great Lakes, for instance), but a small pond or lake
  (anything much under a few km across) will show no real detail -- just flat surrounding land. If the
  named place is small, still return template="bathymetry" with your best-guess bounding box, but say
  so plainly in `notes` so the person knows the output may come out flat/wrong before they cut anything.
- "custom": use only when the request clearly does not match clock/box/gear/bathymetry -- e.g. a shape \
none of the four templates can produce. Do not invent geometry yourself. Instead, in `notes`, describe \
which primitives (circle, ring, radial_array, polygon, finger/box joints, living-hinge slit bands, \
Hershey-font text engraving) a human should compose; a human will review before that path is ever \
executed.

Rules:
- Use exactly the dimension key names listed above -- the dispatcher matches on them literally.
- All dimensions and material_thickness are in inches. If the user gives mm, convert by dividing \
by 25.4 and say so in `notes`.
- Do not include "kerf" in style_params unless the user explicitly states a kerf value; the generator \
applies a sensible default otherwise.
- Before returning, sanity-check that the dimensions are physically plausible for the stated \
material_thickness (e.g. a large unsupported span in thin material, or a hole bigger than the part \
it's cut from). If something looks off, still fill in your best-guess DesignSpec but flag the concern \
in `notes` rather than silently proceeding as if everything were fine.
"""


def interpret(description: str, client: "anthropic.Anthropic | None" = None) -> DesignSpec:
    client = client or anthropic.Anthropic()
    response = client.messages.parse(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": description}],
        output_format=DesignSpec,
    )
    return response.parsed_output


def _filtered_kwargs(spec_cls: type, style_params: dict[str, Any]) -> dict[str, Any]:
    """Keep only the style_params keys that spec_cls actually declares, so an
    LLM-invented key doesn't blow up the dataclass constructor with a TypeError.
    """
    valid = {f.name for f in dataclasses.fields(spec_cls)}
    return {k: v for k, v in style_params.items() if k in valid}


def dispatch(
    spec: DesignSpec,
    *,
    opentopo_api_key: str | None = None,
    allow_custom: bool = False,
    description: str = "",
):
    """Build the design described by `spec`. Returns whatever the underlying
    template returns: a list[SVGDocument] for clock and bathymetry,
    dict[str, SVGDocument] for box, or a single SVGDocument for gear/custom.

    `opentopo_api_key` is only used for template="bathymetry" (falls back to
    the OPENTOPO_API_KEY env var) -- it never comes from the LLM-produced
    spec, since a design description is not where an API key should live.

    template="custom" raises by default -- a human must design it by hand.
    Pass allow_custom=True (and the original `description`, needed for
    context alongside spec.notes) to instead let Claude compose primitives
    directly via interpret/custom.py's constrained, validated path.
    """
    if spec.template == "custom":
        if not allow_custom:
            raise ValueError(
                "template='custom' has no automatic build path by default -- a human must design "
                "this by hand, or pass allow_custom=True (CLI: --allow-custom) to let Claude compose "
                f"primitives directly (still validated, not guaranteed correct). Notes: {spec.notes!r}"
            )
        from interpret import custom

        design = custom.compose_custom(description, spec.notes)
        return custom.build(design)

    if spec.template == "clock":
        kwargs = _filtered_kwargs(clock.ClockSpec, spec.style_params)
        clock_spec = clock.ClockSpec(
            diameter=spec.dimensions["diameter"],
            material_thickness=spec.material_thickness,
            layer_count=spec.layer_count or 5,
            **kwargs,
        )
        return clock.build(clock_spec)

    if spec.template == "box":
        kwargs = _filtered_kwargs(box.BoxSpec, spec.style_params)
        box_spec = box.BoxSpec(
            length=spec.dimensions["length"],
            width=spec.dimensions["width"],
            height=spec.dimensions["height"],
            material_thickness=spec.material_thickness,
            **kwargs,
        )
        return box.build(box_spec)

    if spec.template == "gear":
        kwargs = _filtered_kwargs(gear.GearSpec, spec.style_params)
        gear_spec = gear.GearSpec(
            diameter=spec.dimensions["diameter"],
            material_thickness=spec.material_thickness,
            **kwargs,
        )
        return gear.build(gear_spec)

    if spec.template == "bathymetry":
        api_key = opentopo_api_key or os.environ.get("OPENTOPO_API_KEY")
        if not api_key:
            raise ValueError(
                "template='bathymetry' needs an OpenTopography API key -- set the OPENTOPO_API_KEY "
                "environment variable, or pass opentopo_api_key= directly. Get a free key at "
                "opentopography.org."
            )
        kwargs = _filtered_kwargs(bathymetry.BathymetrySpec, spec.style_params)
        bathy_spec = bathymetry.BathymetrySpec(
            south=spec.dimensions["south"],
            north=spec.dimensions["north"],
            west=spec.dimensions["west"],
            east=spec.dimensions["east"],
            material_thickness=spec.material_thickness,
            api_key=api_key,
            **kwargs,
        )
        return bathymetry.build(bathy_spec)

    raise ValueError(f"unknown template: {spec.template!r}")


def interpret_and_build(
    description: str,
    client: "anthropic.Anthropic | None" = None,
    opentopo_api_key: str | None = None,
    allow_custom: bool = False,
):
    """Convenience wrapper: description -> DesignSpec -> built template."""
    spec = interpret(description, client=client)
    return dispatch(spec, opentopo_api_key=opentopo_api_key, allow_custom=allow_custom, description=description)

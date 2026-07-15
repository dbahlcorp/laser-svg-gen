"""Claude API call: plain-language description -> DesignSpec -> template dispatch.

Only the template path is wired up (clock/box/gear). A "custom" DesignSpec is
returned as data for a human to review, not executed -- composing raw
primitives for open-ended requests is a later milestone, per the project plan
("guardrailed version working and trustworthy first").
"""
from __future__ import annotations

import dataclasses
from typing import Any

import anthropic

from interpret.schema import DesignSpec
from templates import box, clock, gear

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
- "gear": a single-piece spur gear with a shaft hole.
  dimensions: {"diameter": <in>}.
  style_params may include: tooth_count, shaft_hole_d, spoke_count. layer_count does not apply -- leave it null.
- "custom": use only when the request clearly does not match clock/box/gear -- e.g. a shape none \
of the three templates can produce. Do not invent geometry yourself. Instead, in `notes`, describe \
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


def dispatch(spec: DesignSpec):
    """Build the design described by `spec`. Returns whatever the underlying
    template returns: a list[SVGDocument] for clock, dict[str, SVGDocument]
    for box, or a single SVGDocument for gear. Raises for "custom" -- there is
    no primitive-composition path yet, so a custom spec is data for a human,
    not something this function executes.
    """
    if spec.template == "custom":
        raise ValueError(
            "template='custom' has no automatic build path yet -- a human must "
            f"design this by hand. Notes from the interpreter: {spec.notes!r}"
        )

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

    raise ValueError(f"unknown template: {spec.template!r}")


def interpret_and_build(description: str, client: "anthropic.Anthropic | None" = None):
    """Convenience wrapper: description -> DesignSpec -> built template."""
    spec = interpret(description, client=client)
    return dispatch(spec)

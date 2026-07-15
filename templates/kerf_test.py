"""Kerf calibration test pattern: cut once on your actual laser/material,
then test-fit each numbered comb tooth into the reference slot. The tooth
that fits snugly -- not loose, not forced -- is labeled with your laser's
real kerf for this material and power/speed setting, which is far more
reliable than guessing or trusting a generic spec-sheet number.

Geometry is deliberately drawn at nominal (uncompensated) size -- lib.kerf's
offset_outer/offset_hole don't apply here, since the whole point is to bake
a *range* of kerf assumptions into the tooth widths and let a real cut reveal
which one was correct.

Why the tooth width formula works: cutting with kerf K shrinks an outer
shape (a tooth) by K and grows a hole (the reference slot) by K (see
lib/kerf.py's docstring). A tooth drawn at nominal width `slot_width + 2*k`
therefore comes out physically sized `slot_width + 2*k - K` after cutting,
which equals the slot's own physical size (`slot_width + K`) exactly when
k == K. Whichever tooth fits the slot best tells you K.
"""
from __future__ import annotations

from dataclasses import dataclass

from shapely.affinity import translate

from lib import shapes, svg_io, text_engrave


@dataclass
class KerfTestSpec:
    material_thickness: float  # informational; not used in-plane
    slot_width: float = 0.5  # nominal reference-slot width; tooth widths are derived from it
    slot_height: float = 0.3
    kerf_min: float = 0.002
    kerf_max: float = 0.014
    kerf_step: float = 0.001
    unit: str = "in"


def build(spec: KerfTestSpec) -> svg_io.SVGDocument:
    if spec.slot_width <= 0 or spec.slot_height <= 0:
        raise ValueError("slot_width and slot_height must be positive")
    if spec.kerf_min <= 0 or spec.kerf_step <= 0 or spec.kerf_max < spec.kerf_min:
        raise ValueError("require 0 < kerf_min <= kerf_max and kerf_step > 0")

    n_teeth = int(round((spec.kerf_max - spec.kerf_min) / spec.kerf_step)) + 1
    kerf_values = [spec.kerf_min + i * spec.kerf_step for i in range(n_teeth)]

    margin = 0.3
    gap = spec.slot_height * 0.5
    max_tooth_w = spec.slot_width + 2 * spec.kerf_max
    spine_h = spec.slot_height * 0.4
    label_h = 0.15

    # reference slot, cut as a hole in its own solid backing block
    block_w = spec.slot_width + margin * 2
    block_h = spec.slot_height + margin * 2
    block = shapes.rounded_rect(0, 0, block_w, block_h, radius=0)
    slot = shapes.rounded_rect(margin, margin, spec.slot_width, spec.slot_height, radius=0)
    reference = block.difference(slot)

    # comb: a spine with one tooth per kerf guess, widths derived from it
    comb_w = n_teeth * (max_tooth_w + gap) + gap
    comb_geom = shapes.rounded_rect(0, 0, comb_w, spine_h, radius=0)
    tooth_centers: list[tuple[float, float]] = []
    x = gap
    for k in kerf_values:
        tooth_w = spec.slot_width + 2 * k
        tooth_x = x + (max_tooth_w - tooth_w) / 2.0
        tooth = shapes.rounded_rect(tooth_x, spine_h, tooth_w, spec.slot_height, radius=0)
        comb_geom = comb_geom.union(tooth)
        tooth_centers.append((x + max_tooth_w / 2.0, k))
        x += max_tooth_w + gap

    sheet_w = max(block_w, comb_w) + margin * 2
    comb_yoff = margin + block_h + margin
    sheet_h = comb_yoff + spine_h + spec.slot_height + label_h + margin

    doc = svg_io.SVGDocument(sheet_w, sheet_h, unit=spec.unit)
    doc.add_cut(translate(reference, xoff=margin, yoff=margin))
    doc.add_cut(translate(comb_geom, xoff=margin, yoff=comb_yoff))

    for cx, k in tooth_centers:
        label_x = margin + cx
        label_y = comb_yoff + spine_h + spec.slot_height + label_h * 0.8
        for stroke in text_engrave.text_strokes(f"{k:.3f}", label_x, label_y, label_h, halign="center", valign="baseline"):
            doc.add_engrave_stroke(stroke)

    return doc

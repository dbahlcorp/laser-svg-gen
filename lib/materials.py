"""Common nominal material thicknesses and how far they typically run from
their labeled size.

This is deliberately advisory, not authoritative: "1/4 inch" plywood is very
often actually closer to 0.22-0.24in depending on supplier and batch, and
that gap is exactly the kind of thing that produces a loose or overly-tight
finger joint. `resolve_thickness` looks up a preset by name; `caveat_for`
flags when a *raw float* passed as material_thickness matches a common
nominal value closely enough that it was probably typed in without
measuring the actual sheet -- the fix is always "measure with calipers",
never a silent substitution.
"""
from __future__ import annotations

# name -> (nominal inches, typical actual inches). Actual values are
# approximate, commonly-cited midpoints (Baltic birch and hobby plywood tend
# to run thin of nominal; cast acrylic tends to run close to nominal).
PRESETS: dict[str, tuple[float, float]] = {
    "1/8in plywood": (0.125, 0.115),
    "3/16in plywood": (0.1875, 0.170),
    "1/4in plywood": (0.25, 0.220),
    "1/2in plywood": (0.5, 0.450),
    "1/8in acrylic": (0.125, 0.118),
    "3/16in acrylic": (0.1875, 0.177),
    "1/4in acrylic": (0.25, 0.236),
    "1/8in mdf": (0.125, 0.125),
    "1/4in mdf": (0.25, 0.245),
    "3mm baltic birch": (3.0 / 25.4, 2.8 / 25.4),
    "6mm baltic birch": (6.0 / 25.4, 5.6 / 25.4),
}

_NOMINAL_MATCH_TOLERANCE = 0.005  # inches; how close to a preset's nominal counts as "probably typed the label, not a measurement"


def resolve_thickness(name: str) -> float:
    """The typical actual thickness (inches) for a preset name, e.g.
    "1/4in plywood". Raises KeyError with the available names if unknown.
    """
    key = name.strip().lower()
    if key not in PRESETS:
        available = ", ".join(sorted(PRESETS))
        raise KeyError(f"unknown material preset {name!r} -- available: {available}")
    return PRESETS[key][1]


def caveat_for(thickness: float) -> str | None:
    """A one-line advisory if `thickness` matches a common *nominal* size
    closely enough that it looks like a label was typed in rather than a
    measured value -- None if it doesn't match anything, or if it already
    looks like a measured (non-round) value.
    """
    for name, (nominal, actual) in PRESETS.items():
        if abs(thickness - nominal) <= _NOMINAL_MATCH_TOLERANCE and abs(thickness - actual) > _NOMINAL_MATCH_TOLERANCE:
            return (
                f"material_thickness ({thickness:.3f}in) matches the nominal label for {name}, "
                f"which often actually runs closer to {actual:.3f}in -- measure your actual sheet "
                f"with calipers before cutting finger joints, or the fit may be loose or too tight."
            )
    return None

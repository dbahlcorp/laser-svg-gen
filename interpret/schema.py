"""The structured design spec Claude produces from a plain-language description.

Kept deliberately narrow for the template-dispatch milestone: `template` is
restricted to the four built templates plus "custom" (a human-review escape
hatch -- see interpret.py's system prompt). Composing raw primitives for
"custom" requests is a later milestone.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

TemplateName = Literal["clock", "box", "gear", "bathymetry", "custom"]


class DesignSpec(BaseModel):
    template: TemplateName
    dimensions: dict[str, float] = Field(default_factory=dict)
    material_thickness: float
    layer_count: Optional[int] = None
    style_params: dict = Field(default_factory=dict)
    notes: str = ""

"""Polar/cartesian helpers and angle math shared by every shape and template.

Nothing fancy on purpose -- this is the one place these conversions are written,
so no template ever re-derives them.
"""
from __future__ import annotations

import math


def polar_to_xy(r: float, theta_deg: float, cx: float = 0.0, cy: float = 0.0) -> tuple[float, float]:
    theta = math.radians(theta_deg)
    return (cx + r * math.cos(theta), cy + r * math.sin(theta))


def xy_to_polar(x: float, y: float, cx: float = 0.0, cy: float = 0.0) -> tuple[float, float]:
    dx, dy = x - cx, y - cy
    r = math.hypot(dx, dy)
    theta_deg = math.degrees(math.atan2(dy, dx))
    return (r, normalize_angle_deg(theta_deg))


def normalize_angle_deg(theta_deg: float) -> float:
    """Wrap an angle into [0, 360)."""
    return theta_deg % 360.0


def angle_span_deg(start_deg: float, end_deg: float) -> float:
    """Positive counter-clockwise sweep from start to end, in [0, 360)."""
    return normalize_angle_deg(end_deg - start_deg)


def evenly_spaced_angles(count: int, start_deg: float = 0.0) -> list[float]:
    """`count` angles evenly spaced around a full circle, starting at start_deg."""
    if count <= 0:
        raise ValueError("count must be positive")
    step = 360.0 / count
    return [normalize_angle_deg(start_deg + i * step) for i in range(count)]

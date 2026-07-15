import math

import pytest

from lib import text_engrave


def test_empty_text_returns_no_strokes():
    assert text_engrave.text_strokes("", 0, 0, 1.0) == []


def test_rejects_nonpositive_height():
    with pytest.raises(ValueError):
        text_engrave.text_strokes("A", 0, 0, 0)


def test_single_letter_cap_height_matches_requested_height():
    strokes = text_engrave.text_strokes("A", 0, 0, height=1.0, valign="baseline")
    pts = [p for stroke in strokes for p in stroke]
    ys = [p[1] for p in pts]
    # baseline anchor at y=0, letters extend upward -> negative y (SVG y-down)
    assert max(ys) == pytest.approx(0.0, abs=1e-6)
    assert min(ys) == pytest.approx(-1.0, abs=1e-2)


def test_center_halign_centers_around_anchor_x():
    strokes = text_engrave.text_strokes("A", 5.0, 0, height=1.0, halign="center")
    pts = [p for stroke in strokes for p in stroke]
    xs = [p[0] for p in pts]
    center = (min(xs) + max(xs)) / 2.0
    assert center == pytest.approx(5.0, abs=1e-6)


def test_left_halign_starts_at_anchor_x():
    strokes = text_engrave.text_strokes("A", 5.0, 0, height=1.0, halign="left")
    pts = [p for stroke in strokes for p in stroke]
    xs = [p[0] for p in pts]
    assert min(xs) == pytest.approx(5.0, abs=1e-6)


def test_right_halign_ends_at_anchor_x():
    strokes = text_engrave.text_strokes("A", 5.0, 0, height=1.0, halign="right")
    pts = [p for stroke in strokes for p in stroke]
    xs = [p[0] for p in pts]
    assert max(xs) == pytest.approx(5.0, abs=1e-6)


def test_valign_center_centers_around_anchor_y():
    strokes = text_engrave.text_strokes("A", 0, 5.0, height=1.0, valign="center")
    pts = [p for stroke in strokes for p in stroke]
    ys = [p[1] for p in pts]
    center = (min(ys) + max(ys)) / 2.0
    assert center == pytest.approx(5.0, abs=1e-6)


def test_longer_text_is_wider_than_shorter_text():
    short = text_engrave.text_strokes("1", 0, 0, height=1.0)
    long = text_engrave.text_strokes("12", 0, 0, height=1.0)

    def width(strokes):
        xs = [p[0] for stroke in strokes for p in stroke]
        return max(xs) - min(xs)

    assert width(long) > width(short)


def test_rotation_90_swaps_extent_axes():
    unrotated = text_engrave.text_strokes("I", 0, 0, height=1.0, rotation_deg=0)
    rotated = text_engrave.text_strokes("I", 0, 0, height=1.0, rotation_deg=90)

    def bounds(strokes):
        xs = [p[0] for stroke in strokes for p in stroke]
        ys = [p[1] for stroke in strokes for p in stroke]
        return (max(xs) - min(xs), max(ys) - min(ys))

    uw, uh = bounds(unrotated)
    rw, rh = bounds(rotated)
    assert rw == pytest.approx(uh, abs=1e-6)
    assert rh == pytest.approx(uw, abs=1e-6)


def test_every_stroke_has_at_least_two_points():
    strokes = text_engrave.text_strokes("Hello", 0, 0, height=1.0)
    assert strokes
    for stroke in strokes:
        assert len(stroke) >= 2


def test_font_cache_returns_consistent_results():
    a = text_engrave.text_strokes("X", 0, 0, height=1.0)
    b = text_engrave.text_strokes("X", 0, 0, height=1.0)
    assert a == b

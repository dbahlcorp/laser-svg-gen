"""Best-effort PNG preview of a generated SVG, via cairosvg.

cairosvg needs the system cairo library (libcairo-2.dll on Windows / cairo.so
elsewhere), which isn't part of the Python environment and isn't installed on
every machine. Preview PNGs are a convenience, not the deliverable -- the SVGs
are the actual cut files -- so every entry point here fails soft: if cairo
isn't available, `render_svg_to_png` raises `RendererUnavailable` once
(callers should catch it and just skip previews) rather than letting an
`OSError` from deep inside cairocffi surface as a confusing crash.
"""
from __future__ import annotations

from pathlib import Path


class RendererUnavailable(RuntimeError):
    """Raised when no working SVG rasterizer is available on this machine."""


def render_svg_to_png(svg_path: str | Path, png_path: str | Path, scale: float = 4.0) -> None:
    try:
        import cairosvg
    except ImportError as exc:
        raise RendererUnavailable("cairosvg is not installed") from exc

    try:
        cairosvg.svg2png(url=str(svg_path), write_to=str(png_path), scale=scale)
    except OSError as exc:
        raise RendererUnavailable(
            "cairosvg is installed but the system cairo library isn't -- "
            "install the GTK3 runtime (Windows) or libcairo2 (Linux/Mac) for local PNG previews"
        ) from exc

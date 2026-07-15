# laser-svg-gen

Procedural laser-cut SVG generator. Describe a design in plain language and get
ready-to-cut SVGs back — correct units, cut/engrave color coding, kerf
handling, and registration marks, without hand-writing geometry math each time.

```
python cli.py "11 inch gear clock, 5 layers, 1/4 inch acrylic"
python cli.py "a jewelry box, 6x4x3 inches, 1/8 inch plywood"
python cli.py "a 4 inch gear with 16 teeth, 1/4 inch acrylic"
```

Requires `ANTHROPIC_API_KEY` to be set — descriptions are interpreted by the
Claude API and dispatched onto one of three templates.

## Architecture

Two layers, kept separate on purpose:

- **`lib/`** — hand-written, tested primitives: geometry helpers, shape
  builders (circle, ring, radial arrays), kerf offsetting, finger/box joints,
  registration holes, and the SVG document wrapper (red = cut, blue =
  engrave). All the geometry math lives here, solved once.
- **`interpret/`** — a Claude API call that reads a plain-language
  description and picks a template + fills in its parameters. It composes
  primitives via the templates below; it never derives raw geometry itself.

Templates, built on `lib/` only:

- **`templates/clock.py`** — multi-layer gear clock (stacked discs, pocketed
  gear teeth, engraved hour ticks, registration holes + tally marks).
- **`templates/box.py`** — open-top finger-jointed box (bottom + 4 walls, 8
  finger-jointed seams).
- **`templates/gear.py`** — single-piece spur gear with a shaft hole and
  optional spoke pockets.

`preview/render.py` renders an SVG to PNG for a local look, best-effort — it
needs a system `cairo` library that isn't always present; when it's missing,
preview generation is silently skipped and the SVG (the actual cut file) is
unaffected.

## Development

```
pip install -r requirements.txt
pytest
```

## Building the standalone executable

```
pip install pyinstaller
python -m PyInstaller --onefile --name laser-svg-gen --collect-all shapely --collect-all anthropic --collect-all pydantic --collect-all pydantic_core cli.py
```

Produces `dist/laser-svg-gen.exe` — run it the same way as `cli.py`, with
`ANTHROPIC_API_KEY` set in the environment.

## Status

Milestones 1–5 from the original build plan are done (primitive library,
templates, template-dispatch interpretation, CLI). Not yet built: the
"custom" free-form composition path (Claude composing raw primitives for
requests outside the three templates) and `lib/text_engrave.py` (Hershey-font
text engraving) — both are explicitly later-milestone/stretch items.

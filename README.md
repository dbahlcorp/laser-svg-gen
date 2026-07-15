# laser-svg-gen

Procedural laser-cut SVG generator. Describe a design in plain language and get
ready-to-cut SVGs back — correct units, cut/engrave color coding, kerf
handling, and registration marks, without hand-writing geometry math each time.

```
python cli.py "11 inch gear clock with roman numerals, 5 layers, 1/4 inch acrylic"
python cli.py "a jewelry box with a hinged lid, 6x4x3 inches, 1/8 inch plywood"
python cli.py "a 4 inch gear with 16 teeth, 1/4 inch acrylic"
python cli.py "a layered relief map of Lake Ontario, 6 layers, 1/8 inch plywood"
```

Requires `ANTHROPIC_API_KEY` to be set — descriptions are interpreted by the
Claude API and dispatched onto one of four templates. The `bathymetry`
template additionally needs `OPENTOPO_API_KEY` (free key at
[opentopography.org](https://opentopography.org)) to fetch real elevation data.

**Other CLI options:**

```
--nest WIDTHxHEIGHT          re-nest the design's parts onto shared sheets of
                              this size (e.g. --nest 12x24) instead of one
                              auto-sized sheet per part
--material-cost-per-sqft N   estimate material cost from the sheet area
                              actually generated (combine with --nest for a
                              realistic "how many stock sheets" estimate)
--batch FILE                 process one description per line from a text
                              file, independently, past individual failures
--kerf-test                  generate a kerf calibration test pattern and
                              exit -- no description or API call needed
```

## Architecture

Two layers, kept separate on purpose:

- **`lib/`** — hand-written, tested primitives: geometry helpers, shape
  builders (circle, ring, radial arrays), kerf offsetting, finger/box joints,
  living hinges, Hershey-font text engraving, registration holes, real-world
  elevation/bathymetry data fetching + contour extraction, shelf/grid sheet
  nesting (`layout.py`), material-thickness presets/advisory notes
  (`materials.py`), and the SVG document wrapper (red = cut, blue = engrave).
  All the geometry math lives here, solved once.
- **`interpret/`** — a Claude API call that reads a plain-language
  description and picks a template + fills in its parameters. It composes
  primitives via the templates below; it never derives raw geometry itself.

Templates, built on `lib/` only:

- **`templates/clock.py`** — multi-layer gear clock (stacked discs, pocketed
  gear teeth, registration holes + tally marks, hour marks as plain ticks or
  engraved arabic/roman numerals).
- **`templates/box.py`** — finger-jointed box (bottom + 4 walls, 8
  finger-jointed seams), open-top by default or with an optional hinged lid
  cut as one continuous piece with the back wall via a living-hinge band.
- **`templates/gear.py`** — single-piece spur gear with a shaft hole and
  optional spoke pockets.
- **`templates/bathymetry.py`** — layered relief map of real elevation/depth
  data for a bounding box (lake, bay, sea, or hill), stacked like the clock's
  discs into a stepped "wedding cake" model. Data comes from OpenTopography's
  global ~450m-resolution grid — meaningful detail for oceans and large lakes
  (the Great Lakes, for instance), not small ponds; see the module docstring.
- **`templates/kerf_test.py`** — a kerf calibration pattern (a reference slot
  plus a comb of numbered teeth spanning a range of assumed kerf values). Cut
  it once on your actual laser/material; whichever tooth fits the slot
  snugly tells you your real kerf. Reachable via `--kerf-test`, no
  interpretation or API call needed.

`preview/render.py` renders an SVG to PNG for a local look, best-effort — it
needs a system `cairo` library that isn't always present; when it's missing,
preview generation is silently skipped and the SVG (the actual cut file) is
unaffected.

## Development

```
pip install -r requirements.txt
pytest
```

Live/network-dependent tests (`tests/test_interpret_live.py`,
`tests/test_bathymetry_live.py`) are skipped by default; run them with
`ANTHROPIC_API_KEY` / `OPENTOPO_API_KEY` set to validate against the real
APIs.

## Building the standalone executable

```
pip install pyinstaller
python -m PyInstaller --onefile --name laser-svg-gen --collect-all shapely --collect-all anthropic --collect-all pydantic --collect-all pydantic_core --collect-all skimage cli.py
```

Produces `dist/laser-svg-gen.exe` — run it the same way as `cli.py`, with
`ANTHROPIC_API_KEY` (and `OPENTOPO_API_KEY` for the bathymetry template) set
in the environment.

## Status

Milestones 1–5 from the original build plan are done (primitive library,
templates, template-dispatch interpretation, CLI), plus living hinges, text
engraving, clock numeral styles, a hinged box lid, a bathymetric/topographic
relief template, sheet nesting, a kerf calibration pattern, material-cost
estimates, batch mode, and material-thickness advisory notes.

Not yet built: the "custom" free-form composition path (Claude composing raw
primitives for requests outside the templates above), which is explicitly a
later-milestone/stretch item; true irregular (shape-aware) sheet nesting
(current nesting is v1-scope bounding-box shelf packing, per the original
plan); and involute gear teeth (the gear template's teeth are decorative
rectangular blocks, not a profile that meshes with a real gear).

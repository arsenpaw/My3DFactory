# CLAUDE.md — Parametric 3D-Printable Parts (CadQuery)

## Purpose

Design functional, FDM-printable parts from measured specs. Output is always a parametric CadQuery script plus STL and STEP exports.

## Printer and plastic (config/)

The printer and plastic are **config, not code**. Never hard-code them here or guess them.

- `config/profile.toml` picks the active `printer` and default `material` (file names in the folders below).
- `config/printers/<name>.toml`: build volume, nozzle, layer height, temps, enclosure, fit clearances, printability rules.
- `config/materials/<name>.toml`: temps, heat limit, stiffness, extra clearance, what it is good for or bad at.
- A part can use another plastic with a `Material config: <name>` line in its `brief.md`.

Before designing, run `.venv/bin/python scripts/config.py --part <part_name>` and use its numbers:
build volume, `fit_mm` clearances (printer value + material extra) and `rules` minimums.
If it prints a WARNING (e.g. plastic needs an enclosure the printer lacks), tell the user before designing.
If the user's printer or plastic has no file yet, ask for its specs and add one (copy the closest existing file).

## Stack

- Python 3.11+ in the project `.venv` (`scripts/setup.sh` creates it): `cadquery`, `cairosvg`
- Optional for the human: OCP CAD Viewer (VS Code) for interactive inspection

## Project layout

```
config/
  profile.toml    # active printer + default plastic
  printers/*.toml
  materials/*.toml
parts/<part_name>/
  brief.md        # spec: dimensions, fit, load, orientation
  model.py        # CadQuery script, all parameters at top
  out/<part_name>.stl
  out/<part_name>.step
  out/views/{front,top,right,iso}.png
  HISTORY.md      # one entry per version (make-part skill)
  versions/vNNN/  # frozen copies: never edit
scripts/
  setup.sh        # one-time .venv setup
  config.py       # loads + checks the active profile
  render.py       # exports + preview renders + checks
```

## Hard rules

1. **No guessing dimensions.** If a dimension needed for fit is missing from `brief.md`, ask. Never invent a critical measurement. Non-critical cosmetic dimensions may be chosen, but list them as assumptions.
2. **Units are millimetres.** Origin at the part's print-bed contact face, centred in XY.
3. **Fully parametric.** Every dimension is a named variable at the top of `model.py`, with a unit comment. No magic numbers in the geometry code.
4. **Model in print orientation.** The largest flat face sits on Z=0 unless the brief says otherwise. State why the orientation was chosen.
5. **Build in phases:** base shape → render and check → features (holes, slots, bosses) → render and check → finishing (fillets and chamfers last). Do not do everything in one pass.
6. **Fillets last, and guarded.** Fillets are the most common CadQuery failure. Apply them at the end with explicit edge selectors. If one fails, reduce the radius or drop it and report it. Don't silently skip it.

## Printability checks (run every iteration)

Limits come from the active printer's `[rules]` table; the numbers below are the defaults for a 0.4 mm nozzle.

- `shape.isValid()` must be True. Report the bounding box and confirm it fits the build volume (`render.py` checks it).
- Minimum wall: `min_wall_mm` (1.2 mm = 3 perimeters at 0.4 nozzle). Structural walls: `structural_wall_mm` (2.0 mm) or more.
- Overhangs over `max_overhang_deg` (45°) from vertical need a chamfer, a teardrop shape or an explicit support note.
- Horizontal holes over 6 mm Ø: use a teardrop or flat-top profile.
- Bridges: flag any longer than `max_bridge_mm` (20 mm).
- Minimum feature or detail size: `min_feature_mm` (0.8 mm).
- Material: respect its `heat_limit_c` and `avoid` notes (e.g. no flexing snap-fits in PLA); say so if the use clashes.
- Print load path matters: layer lines are weak in Z. Flag any part whose main load pulls layers apart.

## Fit tolerances

Clearances come from the active printer's `[fit]` table plus the material's `clearance_extra_mm`
(`scripts/config.py` prints the sums). Heat-set inserts: per the insert datasheet (typically Ø4.0–4.2 mm for M3).
Once a value is chosen for a part, it is written into that part's `model.py` as a literal parameter, so old versions stay reproducible when the config changes later.

For any mating fit, offer a small **tolerance test coupon** first (a few clearances side by side) before the full part.

## Render & verify loop

- `scripts/render.py <part_name>` must: run `model.py`, export STL + STEP to `out/`, export SVG views (front, top, right, iso) with `cq.exporters.export(..., opt={"projectionDir": ...})`, then convert them to PNG in `out/views/`.
- After every phase, **open and inspect the PNGs yourself** before reporting progress. Compare against `brief.md` feature by feature. If something is wrong, fix it before showing the user.
- Report: bounding box, volume (cm³), any failed checks, assumptions made.

## Commands

```bash
scripts/setup.sh                                   # one-time: .venv with cadquery + cairosvg
.venv/bin/python scripts/config.py                 # active printer + plastic
.venv/bin/python scripts/render.py <part_name>     # export + checks
```

New or changed parts go through the `make-part` skill (`.claude/skills/make-part/`): versioned folders under `parts/` plus a published 3D viewer artifact per part.

## Brief template (`brief.md`)

```
Part:
What it does / mates with:
Critical dimensions (measured, mm):
Fit requirements:
Load: direction + rough magnitude
Material:
Material config: (file name in config/materials, only if not the profile default)
Print orientation constraints:
Cosmetic freedom: (what Claude may decide)
```

## Don'ts

- Don't output mesh-only results. STEP is mandatory so the part can be edited in Fusion or FreeCAD.
- Don't claim a part "will fit" or "is strong enough". State the assumptions and suggest a test print.
- Don't keep iterating blindly. After 3 failed attempts at the same feature, stop and explain the blocker.

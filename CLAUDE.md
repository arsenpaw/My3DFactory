# CLAUDE.md — Parametric 3D-Printable Parts (CadQuery)

## Purpose

Design functional, FDM-printable parts from measured specs. Output is always a parametric CadQuery script plus STL and STEP exports.

## Printer profile

- Printer: Bambu Lab A1 mini — build volume: 180×180×180 mm
- Nozzle: 0.4 mm — layer height: 0.2 mm
- Default material: PETG, Тірапласт (Tiraplast) filament (PLA for non-load, non-heat parts)
- Slicer: Bambu Studio (assumed — the A1 mini's own slicer)

## Stack

- Python 3.10+, `cadquery` (pip install cadquery)
- `cairosvg` for converting preview SVGs to PNG
- Optional for the human: OCP CAD Viewer (VS Code) for interactive inspection

## Project layout

```
parts/<part_name>/
  brief.md        # spec: dimensions, fit, load, orientation
  model.py        # CadQuery script, all parameters at top
  out/<part_name>.stl
  out/<part_name>.step
  out/views/{front,top,right,iso}.png
scripts/
  render.py       # exports + preview renders (create if missing)
```

## Hard rules

1. **No guessing dimensions.** If a dimension needed for fit is missing from `brief.md`, ask. Never invent a critical measurement. Non-critical cosmetic dimensions may be chosen, but list them as assumptions.
2. **Units are millimetres.** Origin at the part's print-bed contact face, centred in XY.
3. **Fully parametric.** Every dimension is a named variable at the top of `model.py`, with a unit comment. No magic numbers in the geometry code.
4. **Model in print orientation.** The largest flat face sits on Z=0 unless the brief says otherwise. State why the orientation was chosen.
5. **Build in phases:** base shape → render and check → features (holes, slots, bosses) → render and check → finishing (fillets and chamfers last). Do not do everything in one pass.
6. **Fillets last, and guarded.** Fillets are the most common CadQuery failure. Apply them at the end with explicit edge selectors. If one fails, reduce the radius or drop it and report it. Don't silently skip it.

## Printability checks (run every iteration)

- `shape.isValid()` must be True. Report the bounding box and confirm it fits the build volume.
- Minimum wall: 1.2 mm (3 perimeters at 0.4 nozzle). Structural walls: 2.0 mm or more.
- Overhangs over 45° from vertical need a chamfer, a teardrop shape or an explicit support note.
- Horizontal holes over 6 mm Ø: use a teardrop or flat-top profile.
- Bridges: flag any longer than 20 mm.
- Minimum feature or detail size: 0.8 mm.
- Print load path matters: layer lines are weak in Z. Flag any part whose main load pulls layers apart.

## Fit tolerances (starting values; tune per printer)

| Fit                              | Clearance per side                           |
| -------------------------------- | -------------------------------------------- |
| Press fit                        | 0.05–0.1 mm                                  |
| Snug or sliding fit              | 0.2 mm                                       |
| Loose fit or drop-in             | 0.3–0.4 mm                                   |
| Hole for an M3 screw (clearance) | Ø3.4 mm                                      |
| Hole for an M3 heat-set insert   | per insert datasheet (typically Ø4.0–4.2 mm) |

For any mating fit, offer a small **tolerance test coupon** first (a few clearances side by side) before the full part.

## Render & verify loop

- `scripts/render.py <part_name>` must: run `model.py`, export STL + STEP to `out/`, export SVG views (front, top, right, iso) with `cq.exporters.export(..., opt={"projectionDir": ...})`, then convert them to PNG in `out/views/`.
- After every phase, **open and inspect the PNGs yourself** before reporting progress. Compare against `brief.md` feature by feature. If something is wrong, fix it before showing the user.
- Report: bounding box, volume (cm³), any failed checks, assumptions made.

## Commands

```bash
# one-time setup: project venv (system python3 is 3.9, too old for cadquery)
uv venv --python python3.12 .venv && uv pip install --python .venv/bin/python cadquery cairosvg
.venv/bin/python scripts/render.py <part_name>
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
Print orientation constraints:
Cosmetic freedom: (what Claude may decide)
```

## Don'ts

- Don't output mesh-only results. STEP is mandatory so the part can be edited in Fusion or FreeCAD.
- Don't claim a part "will fit" or "is strong enough". State the assumptions and suggest a test print.
- Don't keep iterating blindly. After 3 failed attempts at the same feature, stop and explain the blocker.

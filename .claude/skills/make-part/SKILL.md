---
name: make-part
description: Create or edit a 3D-printable part from a text description. Each part lives in its own folder under parts/ (brief.md + parametric CadQuery model.py + STL/STEP/preview exports), every accepted change is saved as a numbered version with a HISTORY.md entry, and each part gets a published artifact (interactive 3D viewer with its full version history) that is updated on every version. Use when the user asks to make, design, model, change, tweak, or revert a 3D part or model.
argument-hint: <description of the part, or part name + change>
model: opus
---

# make-part

Turn a description into a parametric, printable part, keep a full edit history per part, and publish an artifact for it.
`CLAUDE.md` holds the design rules (units, orientation, printability checks, tolerances, don'ts). Follow it; this skill adds the folder, workflow and versioning on top.

## Folder layout (one folder per part)

```
parts/<part_name>/            # snake_case, e.g. cable_clip_6mm
  brief.md                    # the spec (CLAUDE.md brief template) — source of truth for requirements
  model.py                    # CadQuery script; parameters at top; must define `result`
  out/                        # current exports, written by scripts/render.py
    <part_name>.stl
    <part_name>.step
    report.json               # validity, bbox, volume, build-volume fit
    views/{front,top,right,iso}.png
  HISTORY.md                  # append-only changelog, one entry per version
  versions/
    v001/                     # frozen copy: brief.md, model.py, out/, meta.json
    v002/
    ...
  artifact.json               # slug + url of this part's published viewer (keep; it is how edits update the same page)
  artifact/                   # generated viewer files (gitignored; rebuilt from versions/)
```

Python: use the project venv, `.venv/bin/python` (has cadquery + cairosvg). If `.venv` is missing, run `scripts/setup.sh`.
Printer and plastic come from `config/` (see CLAUDE.md); never assume them.

The top-level `brief.md`, `model.py` and `out/` are always the **current** version. `versions/vNNN/` are frozen snapshots — **never edit, delete, or renumber anything under `versions/`**, and never rewrite past entries in `HISTORY.md`.

## Step 0 — New part or edit?

- List `parts/`. If the request clearly refers to an existing part, it is an **edit**. If ambiguous (similar name exists), ask.
- For a new part, propose a short snake_case `part_name` and use it unless the user objects. Never reuse an existing folder for a different part.

## New part

1. **Brief first.** Run `.venv/bin/python scripts/config.py` for the active printer and plastic. If it prints a WARNING, or the part's use clashes with the plastic (heat limit, `avoid`), tell the user first. Create `parts/<part_name>/brief.md` from the template in `CLAUDE.md`, filled from the description; record the printer and plastic, and add `Material config: <name>` only when the part uses a plastic other than the profile default. Take clearances from `config.py`'s `fit_mm` and minimums from its `rules`, and write them into `model.py` as literal parameters.
   - Any dimension needed for fit or function that the user did not give → **stop and ask** (CLAUDE.md hard rule 1). Ask for all missing critical dimensions in one message.
   - Cosmetic dimensions you choose go under `Cosmetic freedom` as explicit assumptions.
   - If the part mates with something, offer a tolerance test coupon before the full part.
2. **Model in phases** (CLAUDE.md rule 5), writing `model.py`:
   - base shape → render & inspect → features → render & inspect → fillets/chamfers last → render & inspect.
   - After each render, open the PNGs in `out/views/` with the Read tool and compare to `brief.md` feature by feature. Fix problems before moving on.
3. **Checks.** `.venv/bin/python scripts/render.py <part_name>` must exit 0. Then do the manual printability review from CLAUDE.md (walls, overhangs, holes, bridges, load vs layer direction).
4. **Snapshot v001:**
   ```bash
   python3 .claude/skills/make-part/scripts/snapshot.py <part_name> -m "Initial version: <one-line summary>"
   ```
   Then fill in the `Checks` / `Assumptions` lines of the new HISTORY.md entry if anything needs noting.
5. **Fit test (mating parts).** Assemble the pieces in code (e.g. lid flipped onto base at each lock angle) and check `a.intersect(b).Volume()` is 0 where it must be free and > 0 only where interference is intended (detents, press fits). Check the contained object (ball, PCB, tool) clears too.
6. **Publish the artifact** (see *Artifact* below).
7. **Report** (CLAUDE.md format): version number, bounding box, volume, failed checks, assumptions, print orientation and why, and the artifact link.

## Edit an existing part

1. Read `HISTORY.md`, `brief.md` and `model.py` before changing anything.
2. If the request changes a requirement (size, fit, material, load), update `brief.md` first so it stays the spec. Missing critical dimensions → ask, same as for a new part.
3. Change `model.py`. Prefer changing parameters over restructuring geometry; keep every dimension a named parameter.
4. Render, inspect the PNGs, run the checks — same loop as above.
5. Snapshot:
   ```bash
   python3 .claude/skills/make-part/scripts/snapshot.py <part_name> -m "<what the user asked for, and what changed>"
   ```
   The script records which parameters changed (old → new) automatically.
6. Update the artifact (see *Artifact* below).
7. Report as above, plus what changed versus the previous version, and the artifact link.

## Revert to an earlier version

```bash
python3 .claude/skills/make-part/scripts/snapshot.py <part_name> --restore v002
.venv/bin/python scripts/render.py <part_name>
python3 .claude/skills/make-part/scripts/snapshot.py <part_name> -m "Revert to v002"
```

A revert creates a **new** version; history is never rewound. Update the artifact afterwards.

## Artifact (one per part, updated every version)

Each part has one published page: an interactive 3D viewer (rotate/zoom, version list, ghost of the previous version, what changed, parameters, checks, brief). It is rebuilt from `versions/` after every snapshot.

1. Build the files:
   ```bash
   python3 .claude/skills/make-part/scripts/build_viewer.py <part_name>
   ```
   It prints the title, the saved artifact (or null) and the `files` list (`index.html`, `data.json`, `models/vNNN.json`; STLs are stored as base64 JSON because the artifact server does not serve `.stl`).
2. **First publish** (`artifact` is null): if guide's `pages` topic has not been read this session, call `mcp__claude-artifacts__guide` with topic `pages` first. Then `mcp__claude-artifacts__publish_files` with the `files` list, `title` from the output, `icon: "cube"`, `label: "<vNNN>"`, no slug. Write `parts/<part_name>/artifact.json`:
   ```json
   {"slug": "...", "url": "...", "title": "...", "version": "<artifact version>", "published_part_version": "vNNN"}
   ```
3. **Later versions** (`artifact` is set): `mcp__claude-artifacts__get_artifact` with the slug for the live version and `read` mode, `mcp__claude-artifacts__list_files`, then `publish_files` with `slug`, `base_version`, `shared_live` (only if read is users/org/public), `label: "<vNNN>"`, and the full `files` list (patch mode). Omit title and icon. Update `version` and `published_part_version` in `artifact.json`.
4. Give the user the url. Never delete or recreate the artifact to "start fresh": its own version history is part of the record.

## When to snapshot

- One snapshot per completed user request that passed the checks — not per intermediate phase or failed attempt.
- If a change cannot be made to pass (CLAUDE.md: stop after 3 failed attempts at one feature), do not snapshot; restore the last good version with `--restore` and explain the blocker.
- `snapshot.py` refuses to create a version identical to the previous one, and refuses if `out/` has no STL/STEP (run `render.py` first).

## model.py conventions

```python
"""<Part name> — see brief.md."""
import cadquery as cq

# --- Parameters (mm) ---
WIDTH = 40.0          # mm, overall X
DEPTH = 20.0          # mm, overall Y
HEIGHT = 10.0         # mm, overall Z
WALL = 2.0            # mm, structural wall
FILLET_R = 1.0        # mm, outer edge fillet

# --- Geometry ---
result = (
    cq.Workplane("XY")
    .box(WIDTH, DEPTH, HEIGHT, centered=(True, True, False))  # bed face on Z=0, centred in XY
)
```

- Parameters: top-level `UPPER_CASE = <number>` lines, each with a unit comment. `snapshot.py` diffs these, so keep them as simple literals at module level.
- The script must define `result` (a `cq.Workplane` or `cq.Shape`). `render.py` imports it from there.
- No exports or file writes inside `model.py`; `render.py` does that.

## Setup

Needs Python 3.10+ with `cadquery` and `cairosvg` — the project `.venv`. `snapshot.py` and `build_viewer.py` use only the standard library.
If `render.py` fails on import, tell the user what is missing rather than skipping the render.

Git: don't commit automatically. Versions are preserved in the folder itself; commit only when the user asks.

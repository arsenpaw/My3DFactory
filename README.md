# Describe it, print it

A starter harness for designing **3D-printable parts with Claude Code**. Describe the part in plain words. Claude writes a parametric CadQuery model, checks it against your printer and plastic, exports STL + STEP, saves every edit as a numbered version, and publishes an interactive 3D viewer for each part.

![Ping pong ball case, base and lid laid out on the print bed](parts/ping_pong_ball_case/out/views/iso.png)

*Example: `/make-part I need a case for one table tennis ball so it survives my backpack` → a two-piece twist-lock capsule.*

---

## What you get

- **One folder per part.** Brief, model, exports and history live together in `parts/<name>/`.
- **Full edit history.** Every accepted change becomes `versions/v001`, `v002`, … with its own STL/STEP and a `HISTORY.md` entry that lists which parameters changed. Old versions stay printable as they are.
- **Your printer, your plastic.** Build volume, fit clearances and printability limits come from `config/`, not from guesses.
- **A viewer for each part.** A published page where you can rotate the model, step through versions and compare a version with the previous one.
- **Checks before every version.** Valid solid, fits the bed, wall and overhang rules, and a virtual fit test for parts that go together.

## How it works

```
 your description
       │
       ▼
 brief.md ──► asks for any missing critical dimension, never guesses
       │
       ▼
 model.py ──► CadQuery, every dimension a named parameter
       │         built in phases: base shape → features → chamfers/fillets
       ▼
 render.py ─► STL + STEP + front/top/right/iso previews + report.json
       │         (valid? fits the printer? config warnings?)
       ▼
 snapshot ──► versions/vNNN/ + HISTORY.md entry
       │
       ▼
 viewer ────► one published 3D page per part, updated every version
```

The rules Claude follows (units, print orientation, wall minimums, fillets last, "don't claim it will fit") are in [`CLAUDE.md`](CLAUDE.md). The workflow is the [`make-part`](.claude/skills/make-part/SKILL.md) skill.

## Quick start

1. **Install** (needs [uv](https://docs.astral.sh/uv/); on macOS also `brew install cairo`):
   ```bash
   scripts/setup.sh
   ```
   This creates `.venv` with CadQuery and cairosvg, then prints your active printer and plastic.

2. **Set your printer and plastic** in `config/profile.toml` (see below).

3. **Ask for a part** in Claude Code:
   ```
   /make-part a wall hook for a 25 mm broom handle, screws into drywall with two M4 screws
   ```
   Claude writes the brief and asks for any measurement it needs. Then it models, checks, saves `v001` and gives you the viewer link.

4. **Change it** by asking normally, e.g. "make the hook 5 mm deeper". That becomes `v002`. To go back: "revert the hook to v001" (that creates `v003`; history is never rewritten).

## Printer and plastic config

Each user keeps their own setup in `config/`:

```
config/
  profile.toml              ← which printer + default plastic you use
  printers/
    bambu_a1_mini.toml
  materials/
    petg_tiraplast.toml
    generic_petg.toml  generic_pla.toml  generic_tpu.toml  generic_asa.toml
```

**`profile.toml`** chooses the active files:

```toml
printer = "bambu_a1_mini"
material = "petg_tiraplast"
```

**A printer file** holds what decides the geometry:

| Key | What it is for |
| --- | --- |
| `build_volume_mm` | `render.py` fails the part if it doesn't fit |
| `nozzle_mm`, `layer_height_mm` | wall and feature sizing |
| `enclosed`, `nozzle_max_c`, `bed_max_c` | warns when a plastic needs more than the printer has |
| `[fit]` `press` / `snug` / `loose` | clearance per side for parts that fit together |
| `[rules]` | minimum wall, structural wall, minimum feature, longest bridge, steepest overhang |

**A plastic file** holds how the material behaves:

| Key | What it is for |
| --- | --- |
| `nozzle_temp_c`, `bed_temp_c` | printing, and the printer compatibility check |
| `heat_limit_c` | warns when a part will get hotter than the plastic can take |
| `stiffness`, `good_for`, `avoid` | e.g. no repeatedly flexing snap-fits in PLA |
| `needs_enclosure` | ASA/ABS on an open-frame printer gets a warning |
| `clearance_extra_mm` | added to every `[fit]` value (PETG often prints slightly oversize) |

**New printer or plastic?** Copy the closest file, rename it, edit the numbers, and point `profile.toml` at it. Check it with:

```bash
.venv/bin/python scripts/config.py                    # summary + warnings
.venv/bin/python scripts/config.py --material generic_asa
```

One part can use a different plastic: put `Material config: generic_tpu` in its `brief.md`.

Clearances are copied into each part's `model.py` as fixed numbers when the part is designed. If you tune the config later, old versions still rebuild exactly as they were printed.

> **Tune your fits once.** The `[fit]` values are starting points. Print a small tolerance coupon (ask Claude for one), see which gap turns, slides or presses well, and write those numbers back into your printer file.

## Project layout

```
CLAUDE.md                     design rules Claude follows
README.md                     this file
config/                       your printer + plastic (above)
scripts/
  setup.sh                    one-time environment setup
  config.py                   loads and checks the active profile
  render.py                   exports, previews and checks for one part
.claude/skills/make-part/
  SKILL.md                    the workflow: new part, edit, revert, publish viewer
  scripts/snapshot.py         saves versions, writes HISTORY.md and meta.json
  scripts/build_viewer.py     builds the viewer from versions/
  scripts/viewer_template.html
parts/<part_name>/
  brief.md  model.py          current spec and model
  out/                        current STL, STEP, previews, report.json
  HISTORY.md                  every version: what changed and why
  versions/vNNN/              frozen copies, never edited
  artifact.json               link to this part's viewer
```

## Parts

| Part | What it is | Latest | Viewer |
| --- | --- | --- | --- |
| [`ping_pong_ball_case`](parts/ping_pong_ball_case/HISTORY.md) | Twist-lock capsule for one 40 mm table tennis ball, Ø50.7 × 46.2 mm, PETG, no supports | v002 | [open](https://claude.ai/artifact/AfgqJDkvTo7CP6wUHF79mq) |

Viewer pages start private to whoever published them; share one from its page on claude.ai.

## Commands

```bash
scripts/setup.sh                                               # once
.venv/bin/python scripts/config.py                             # active printer + plastic
.venv/bin/python scripts/render.py <part>                      # export + check current model
python3 .claude/skills/make-part/scripts/snapshot.py <part> -m "what changed"
python3 .claude/skills/make-part/scripts/snapshot.py <part> --list
python3 .claude/skills/make-part/scripts/snapshot.py <part> --restore v001
python3 .claude/skills/make-part/scripts/build_viewer.py <part>
```

Normally you don't run these yourself: `/make-part` runs them in order.

## Requirements

- Python 3.11+ (setup uses 3.12 through uv) with `cadquery` and `cairosvg`
- The cairo library (macOS: `brew install cairo`)
- Claude Code, for the `/make-part` skill

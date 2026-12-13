#!/usr/bin/env python3
"""Active printer + plastic profile.

    .venv/bin/python scripts/config.py                  # summary of the active profile
    .venv/bin/python scripts/config.py --part <name>    # profile for one part (honours its brief's material)
    .venv/bin/python scripts/config.py --json           # machine-readable

The profile lives in config/:
    profile.toml          printer = "<file>", material = "<file>"
    printers/<file>.toml  build volume, nozzle, temps, fit clearances, printability rules
    materials/<file>.toml temps, heat limit, stiffness, extra clearance, notes

A part uses a different plastic when its brief.md has a line "Material config: <file>".
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    sys.exit("error: needs Python 3.11+ — run with .venv/bin/python")

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"


class ConfigError(Exception):
    pass


def _read(path: Path) -> dict:
    if not path.is_file():
        raise ConfigError(f"{path.relative_to(ROOT)} not found")
    with path.open("rb") as fh:
        return tomllib.load(fh)


def _choices(kind: str) -> str:
    return ", ".join(sorted(p.stem for p in (CONFIG / kind).glob("*.toml"))) or "none"


def part_material(part_name: str) -> str | None:
    """The 'Material config: <file>' line from a part's brief, if any."""
    brief = ROOT / "parts" / part_name / "brief.md"
    if not brief.is_file():
        return None
    m = re.search(r"^Material config:\s*([\w.-]+)", brief.read_text(encoding="utf-8"), re.MULTILINE)
    return m.group(1) if m else None


def load(part_name: str | None = None, material: str | None = None) -> dict:
    profile = _read(CONFIG / "profile.toml")
    printer_id = profile.get("printer")
    material_id = material or (part_material(part_name) if part_name else None) or profile.get("material")
    if not printer_id or not material_id:
        raise ConfigError("config/profile.toml must set printer and material")
    try:
        printer = _read(CONFIG / "printers" / f"{printer_id}.toml")
    except ConfigError:
        raise ConfigError(f"printer '{printer_id}' not found (have: {_choices('printers')})")
    try:
        mat = _read(CONFIG / "materials" / f"{material_id}.toml")
    except ConfigError:
        raise ConfigError(f"material '{material_id}' not found (have: {_choices('materials')})")
    printer["id"], mat["id"] = printer_id, material_id

    extra = float(mat.get("clearance_extra_mm", 0.0))
    fit = {k: round(v + extra, 3) if not k.endswith("_d") else v for k, v in printer.get("fit", {}).items()}

    return {
        "printer": printer,
        "material": mat,
        "fit_mm": fit,
        "rules": printer.get("rules", {}),
        "warnings": compatibility(printer, mat),
    }


def compatibility(printer: dict, mat: dict) -> list[str]:
    w = []
    name, pname = mat.get("name", mat.get("id")), printer.get("name", printer.get("id"))
    if mat.get("needs_enclosure") and not printer.get("enclosed", False):
        w.append(f"{name} needs an enclosure; {pname} is open-frame (expect warping on larger parts)")
    bed = mat.get("bed_temp_c")
    if bed and printer.get("bed_max_c") is not None and bed[0] > printer["bed_max_c"]:
        w.append(f"{name} wants a {bed[0]}–{bed[1]} °C bed; {pname} bed max is {printer['bed_max_c']} °C")
    noz = mat.get("nozzle_temp_c")
    if noz and printer.get("nozzle_max_c") is not None and noz[0] > printer["nozzle_max_c"]:
        w.append(f"{name} wants a {noz[0]}–{noz[1]} °C nozzle; {pname} max is {printer['nozzle_max_c']} °C")
    return w


def summary(cfg: dict) -> str:
    p, m = cfg["printer"], cfg["material"]
    bv = "×".join(str(v) for v in p.get("build_volume_mm", []))
    lines = [
        f"Printer:  {p.get('name')} [{p['id']}] — {bv} mm, {p.get('nozzle_mm')} mm nozzle, "
        f"{p.get('layer_height_mm')} mm layers, {'enclosed' if p.get('enclosed') else 'open frame'}, "
        f"slicer {p.get('slicer')}",
        f"Material: {m.get('name')} [{m['id']}] — nozzle {m.get('nozzle_temp_c')} °C, bed {m.get('bed_temp_c')} °C, "
        f"heat limit {m.get('heat_limit_c')} °C, {m.get('stiffness')}",
        "Fit clearances per side (incl. material extra): "
        + ", ".join(f"{k} {v}" for k, v in cfg["fit_mm"].items()),
        "Rules: " + ", ".join(f"{k} {v}" for k, v in cfg["rules"].items()),
    ]
    if m.get("notes"):
        lines.append(f"Notes: {m['notes']}")
    lines += [f"WARNING: {w}" for w in cfg["warnings"]]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--part", help="part name: use the material from its brief")
    ap.add_argument("--material", help="material file name, overrides profile and brief")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        cfg = load(a.part, a.material)
    except ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(cfg, indent=2, ensure_ascii=False) if a.json else summary(cfg))
    return 0


if __name__ == "__main__":
    sys.exit(main())

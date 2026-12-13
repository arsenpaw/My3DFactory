#!/usr/bin/env python3
"""Render a part: run parts/<name>/model.py, export STL + STEP + preview PNGs, write out/report.json.

    .venv/bin/python scripts/render.py <part_name> [--build-volume 256x256x256]

The build volume comes from the active printer in config/ (see scripts/config.py) unless given on the
command line. Printer/material mismatches (e.g. ASA on an open-frame printer) are reported as warnings.
Exits non-zero if the shape is invalid or does not fit the build volume.
"""
from __future__ import annotations

import argparse
import json
import re
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Each view rotates the part so the camera looks down -Z with world Z pointing up on screen.
# (CadQuery's SVG exporter picks its own screen axes for any other projectionDir.)
VIEWS = {
    "front": [((1, 0, 0), -90)],                                       # from -Y
    "top": [],                                                         # from +Z
    "right": [((0, 0, 1), -90), ((1, 0, 0), -90)],                     # from +X
    "iso": [((0, 0, 1), -45), ((1, 0, 0), -90), ((1, 0, 0), 35.264)],  # from (1,-1,1)
}
TOL = 0.05  # mm, origin checks (CadQuery bounding boxes are ~0.01 mm loose on curved faces)


def parse_volume(text: str) -> tuple[float, float, float] | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)", text)
    return tuple(float(v) for v in m.groups()) if m else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("part_name")
    ap.add_argument("--build-volume", help="e.g. 256x256x256 (mm); overrides the printer config")
    a = ap.parse_args()

    try:
        import cadquery as cq
        import cairosvg
    except ImportError as e:
        print(f"error: {e}. Install with: pip install cadquery cairosvg (Python 3.10+)", file=sys.stderr)
        return 2

    part = ROOT / "parts" / a.part_name
    model_py = part / "model.py"
    if not model_py.is_file():
        print(f"error: {model_py} not found", file=sys.stderr)
        return 2

    ns = runpy.run_path(str(model_py), run_name="__model__")
    if "result" not in ns:
        print("error: model.py must define `result`", file=sys.stderr)
        return 2
    result = ns["result"]
    if isinstance(result, cq.Workplane):
        solids = [o for o in result.vals() if isinstance(o, cq.Shape)]
        if not solids:
            print("error: `result` contains no shapes", file=sys.stderr)
            return 2
        shape = solids[0] if len(solids) == 1 else cq.Compound.makeCompound(solids)
    elif isinstance(result, cq.Shape):
        shape = result
    else:
        print(f"error: `result` is {type(result).__name__}, expected Workplane or Shape", file=sys.stderr)
        return 2

    out = part / "out"
    views = out / "views"
    views.mkdir(parents=True, exist_ok=True)

    stl = out / f"{a.part_name}.stl"
    step = out / f"{a.part_name}.step"
    cq.exporters.export(shape, str(stl), tolerance=0.01, angularTolerance=0.1)
    cq.exporters.export(shape, str(step))

    for view, rotations in VIEWS.items():
        svg = views / f"{view}.svg"
        posed = shape
        for axis, angle in rotations:
            posed = posed.rotate((0, 0, 0), axis, angle)
        cq.exporters.export(
            posed,
            str(svg),
            opt={
                "projectionDir": (0, 0, 1),
                "width": 800,
                "height": None,  # keep the drawing's aspect ratio, nothing clipped
                "marginLeft": 40,
                "marginTop": 40,
                "showAxes": False,
                "showHidden": True,
            },
        )
        cairosvg.svg2png(url=str(svg), write_to=str(views / f"{view}.png"), background_color="white")
        svg.unlink()

    valid = bool(shape.isValid())
    bb = shape.BoundingBox()
    size = (round(bb.xlen, 3), round(bb.ylen, 3), round(bb.zlen, 3))
    warnings = []
    if abs(bb.zmin) > TOL:
        warnings.append(f"bed face not on Z=0 (zmin={bb.zmin:.3f})")
    cx, cy = (bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2
    if abs(cx) > TOL or abs(cy) > TOL:
        warnings.append(f"not centred in XY (centre=({cx:.3f}, {cy:.3f}))")

    sys.path.insert(0, str(ROOT / "scripts"))
    import config

    printer = material = None
    vol = parse_volume(a.build_volume) if a.build_volume else None
    try:
        cfg = config.load(part_name=a.part_name)
        printer = {"id": cfg["printer"]["id"], "name": cfg["printer"].get("name")}
        material = {"id": cfg["material"]["id"], "name": cfg["material"].get("name")}
        warnings.extend(cfg["warnings"])
        if vol is None and cfg["printer"].get("build_volume_mm"):
            vol = tuple(float(v) for v in cfg["printer"]["build_volume_mm"])
    except config.ConfigError as e:
        warnings.append(f"config: {e}")
    fits = None
    if vol is None:
        warnings.append("build volume unknown: set the printer in config/profile.toml")
    else:
        fits = all(s <= v for s, v in zip(size, vol))

    report = {
        "part": a.part_name,
        "valid": valid,
        "bbox_mm": dict(zip("xyz", size)),
        "volume_cm3": round(shape.Volume() / 1000.0, 3),
        "printer": printer,
        "material": material,
        "build_volume_mm": list(vol) if vol else None,
        "fits_build_volume": fits,
        "warnings": warnings,
    }
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"wrote {stl.relative_to(ROOT)}, {step.relative_to(ROOT)}, {views.relative_to(ROOT)}/*.png")

    if not valid:
        print("FAIL: shape is not valid", file=sys.stderr)
        return 1
    if fits is False:
        print(f"FAIL: {size} does not fit build volume {vol}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

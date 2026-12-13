#!/usr/bin/env python3
"""Freeze the current state of a part as a new numbered version.

    snapshot.py <part_name> -m "summary"       # copy brief.md, model.py, out/ -> versions/vNNN (+ meta.json), append HISTORY.md
    snapshot.py <part_name> --restore v002      # copy versions/v002 brief.md + model.py back to the top level
    snapshot.py <part_name> --list              # list versions

Standard library only. Run from the repository root (or pass --root).
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import filecmp
import json
import re
import shutil
import sys
from pathlib import Path

VERSION_RE = re.compile(r"^v(\d{3,})$")
TRACKED = ("brief.md", "model.py")


def fail(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def versions(part: Path) -> list[Path]:
    vdir = part / "versions"
    if not vdir.is_dir():
        return []
    found = [p for p in vdir.iterdir() if p.is_dir() and VERSION_RE.match(p.name)]
    return sorted(found, key=lambda p: int(VERSION_RE.match(p.name).group(1)))


def params(model_py: Path) -> dict[str, str]:
    """Top-level NAME = literal assignments, as source text."""
    if not model_py.is_file():
        return {}
    src = model_py.read_text()
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return {}
    out: dict[str, str] = {}
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id.isupper()
        ):
            try:
                ast.literal_eval(node.value)
            except ValueError:
                continue
            out[node.targets[0].id] = ast.get_source_segment(src, node.value) or "?"
    return out


def param_diff(old: dict[str, str], new: dict[str, str]) -> list[dict]:
    changes = []
    for k in sorted(set(old) | set(new)):
        if old.get(k) != new.get(k):
            changes.append({"name": k, "old": old.get(k), "new": new.get(k)})
    return changes


def diff_lines(changes: list[dict]) -> list[str]:
    lines = []
    for c in changes:
        if c["old"] is None:
            lines.append(f"  - `{c['name']}`: added = {c['new']}")
        elif c["new"] is None:
            lines.append(f"  - `{c['name']}`: removed (was {c['old']})")
        else:
            lines.append(f"  - `{c['name']}`: {c['old']} → {c['new']}")
    return lines


def load_report(out_dir: Path) -> dict:
    try:
        return json.loads((out_dir / "report.json").read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def report_line(out_dir: Path) -> str:
    rp = out_dir / "report.json"
    if not rp.is_file():
        return "no report.json"
    try:
        r = json.loads(rp.read_text())
    except json.JSONDecodeError:
        return "report.json unreadable"
    bb = r.get("bbox_mm", {})
    size = f"{bb.get('x', '?')} × {bb.get('y', '?')} × {bb.get('z', '?')} mm"
    parts = [
        f"valid={r.get('valid')}",
        f"bbox {size}",
        f"volume {r.get('volume_cm3', '?')} cm³",
        f"fits build volume={r.get('fits_build_volume')}",
    ]
    if r.get("warnings"):
        parts.append("warnings: " + "; ".join(r["warnings"]))
    return ", ".join(parts)


def snapshot(part: Path, name: str, message: str) -> None:
    for f in TRACKED:
        if not (part / f).is_file():
            fail(f"{part / f} missing")
    out = part / "out"
    if not (out / f"{name}.stl").is_file() or not (out / f"{name}.step").is_file():
        fail(f"{out} has no {name}.stl/.step — run `python scripts/render.py {name}` first")

    existing = versions(part)
    prev = existing[-1] if existing else None
    if prev and all(
        (prev / f).is_file() and filecmp.cmp(part / f, prev / f, shallow=False) for f in TRACKED
    ):
        fail(f"brief.md and model.py are unchanged since {prev.name}; nothing to snapshot")

    num = int(VERSION_RE.match(prev.name).group(1)) + 1 if prev else 1
    vname = f"v{num:03d}"
    dest = part / "versions" / vname
    dest.mkdir(parents=True)
    for f in TRACKED:
        shutil.copy2(part / f, dest / f)
    shutil.copytree(out, dest / "out")

    cur_params = params(part / "model.py")
    changes = param_diff(params(prev / "model.py") if prev else {}, cur_params)
    brief_changed = prev is not None and not filecmp.cmp(part / "brief.md", prev / "brief.md", shallow=False)
    now = dt.datetime.now()

    meta = {
        "id": vname,
        "date": now.strftime("%Y-%m-%d %H:%M"),
        "summary": message.strip(),
        "based_on": prev.name if prev else None,
        "brief_changed": brief_changed,
        "param_changes": changes,
        "params": cur_params,
        "report": load_report(out),
    }
    (dest / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")

    history = part / "HISTORY.md"
    if not history.is_file():
        history.write_text(f"# {name} — history\n\nNewest last. Files for each version are in `versions/<vNNN>/`.\n")
    entry = ["", f"## {vname} — {meta['date']}", "", message.strip(), ""]
    if prev:
        entry.append(f"- Based on: {prev.name}")
        entry.append(f"- Brief changed: {'yes' if brief_changed else 'no'}")
        if changes:
            entry.append("- Parameters changed:")
            entry.extend(diff_lines(changes))
        else:
            entry.append("- Parameters changed: none (geometry code only)")
    entry.append(f"- Checks: {report_line(out)}")
    with history.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(entry) + "\n")

    print(f"saved {dest}")
    print(f"updated {history}")


def restore(part: Path, vname: str) -> None:
    src = part / "versions" / vname
    if not src.is_dir():
        fail(f"{src} not found (have: {', '.join(p.name for p in versions(part)) or 'none'})")
    for f in TRACKED:
        shutil.copy2(src / f, part / f)
    print(f"restored brief.md and model.py from {vname}; now re-render and snapshot")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("part_name")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("-m", "--message", help="summary of this version")
    g.add_argument("--restore", metavar="vNNN", help="copy a version's brief.md + model.py back to the top level")
    g.add_argument("--list", action="store_true", help="list versions")
    ap.add_argument("--root", default=".", help="repository root (default: current directory)")
    a = ap.parse_args()

    part = Path(a.root) / "parts" / a.part_name
    if not part.is_dir():
        fail(f"{part} does not exist")

    if a.list:
        for v in versions(part):
            print(v.name)
    elif a.restore:
        restore(part, a.restore)
    else:
        if not a.message.strip():
            fail("message must not be empty")
        snapshot(part, a.part_name, a.message)


if __name__ == "__main__":
    main()

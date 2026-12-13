#!/usr/bin/env python3
"""Build the artifact (3D viewer page) for a part from its saved versions.

    build_viewer.py <part_name> [--root .]

Writes parts/<part_name>/artifact/:
    index.html            viewer page (from viewer_template.html)
    data.json             every version: summary, changes, parameters, checks, brief
    models/vNNN.json      the STL of every version, base64 in JSON (the artifact server does not serve .stl)

Then prints the file list to pass to publish_files, and the saved artifact slug if the part was published before.
Standard library only.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "viewer_template.html"
VERSION_RE = re.compile(r"^v(\d{3,})$")


def fail(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def title_for(name: str) -> str:
    words = name.replace("-", "_").split("_")
    return " ".join(words).strip().capitalize() or name


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("part_name")
    ap.add_argument("--root", default=".")
    a = ap.parse_args()

    part = (Path(a.root) / "parts" / a.part_name).resolve()
    vdir = part / "versions"
    vers = sorted(
        (p for p in vdir.glob("v*") if p.is_dir() and VERSION_RE.match(p.name)),
        key=lambda p: int(VERSION_RE.match(p.name).group(1)),
    ) if vdir.is_dir() else []
    if not vers:
        fail(f"{part} has no versions yet — run snapshot.py first")

    art = part / "artifact"
    if art.exists():
        shutil.rmtree(art)
    (art / "models").mkdir(parents=True)

    entries = []
    for v in vers:
        stl = v / "out" / f"{a.part_name}.stl"
        if not stl.is_file():
            fail(f"{stl} missing")
        payload = {"format": "stl-base64", "name": stl.name,
                   "data": base64.b64encode(stl.read_bytes()).decode("ascii")}
        (art / "models" / f"{v.name}.json").write_text(json.dumps(payload), encoding="utf-8")
        try:
            meta = json.loads((v / "meta.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            meta = {"id": v.name, "summary": "(no meta.json for this version)"}
        meta["id"] = v.name
        meta["model"] = f"models/{v.name}.json"
        brief = v / "brief.md"
        meta["brief"] = brief.read_text(encoding="utf-8") if brief.is_file() else ""
        entries.append(meta)

    title = f"{title_for(a.part_name)} — 3D part"
    data = {
        "part": a.part_name,
        "title": title,
        "built": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "versions": entries,
    }
    (art / "data.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    page = TEMPLATE.read_text(encoding="utf-8").replace("__TITLE__", html.escape(title))
    (art / "index.html").write_text(page, encoding="utf-8")

    files = [{"as": "index.html", "path": str(art / "index.html")},
             {"as": "data.json", "path": str(art / "data.json")}]
    files += [{"as": f"models/{v.name}.json", "path": str(art / "models" / f"{v.name}.json")} for v in vers]

    saved = part / "artifact.json"
    print(json.dumps({
        "title": title,
        "latest": vers[-1].name,
        "artifact": json.loads(saved.read_text()) if saved.is_file() else None,
        "files": files,
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 durchgemacht
"""Write docs/mods.json for the web patcher from mods/builds.json and the mods' patch.json files.

Usage (from the repository root):
    python3 -I tools/build_site_data.py           # write docs/mods.json
    python3 -I tools/build_site_data.py --check   # only check that docs/mods.json is up to date

The site (docs/, served by GitHub Pages) cannot read files outside its own folder, so the patch data it needs is
bundled into one file. mods/builds.json and mods/*/patch.json stay the source.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILDS = ROOT / "mods" / "builds.json"
OUT = ROOT / "docs" / "mods.json"


def die(msg: str) -> None:
    raise SystemExit(f"ERROR: {msg}")


def bundle() -> str:
    builds = json.loads(BUILDS.read_text())
    version = builds["firmware"]["version"]
    ids = [m["id"] for m in builds["mods"]]
    if len(set(ids)) != len(ids):
        die("mod ids in builds.json are not unique")
    mods = []
    for m in builds["mods"]:
        spec = json.loads((ROOT / "mods" / m["folder"] / "patch.json").read_text())
        if spec.get("base_version") != version:
            die(f"{m['folder']}: patch is for {spec.get('base_version')}, builds.json says {version}")
        mods.append({"id": m["id"], "folder": m["folder"], "title": m["title"], "patches": spec["patches"]})
    for b in builds["builds"]:
        unknown = set(b["mods"]) - set(ids)
        if unknown:
            die(f"build {b['mods']} uses unknown mods {sorted(unknown)}")
    data = {
        "generated_by": "tools/build_site_data.py from mods/builds.json and mods/*/patch.json (do not edit)",
        "firmware": builds["firmware"],
        "mods": mods,
        "builds": [{"mods": sorted(b["mods"]), "sha256": b["sha256"]} for b in builds["builds"]],
    }
    return json.dumps(data, indent=2) + "\n"


def main() -> None:
    text = bundle()
    if "--check" in sys.argv[1:]:
        if not OUT.exists() or OUT.read_text() != text:
            die(f"{OUT.relative_to(ROOT)} is out of date: run python3 -I tools/build_site_data.py")
        print(f"OK: {OUT.relative_to(ROOT)} is up to date")
        return
    OUT.write_text(text)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

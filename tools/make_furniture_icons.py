#!/usr/bin/env python3
"""Download SchaleDB's icon for every furniture piece the viewer can show, into icons/furniture/<id>.webp.

Usage: python3 tools/make_furniture_icons.py   (run after tools/make_manifest.py)
- The pieces are the ones in the models fork's furniture/cafe_interactions.json, at the commit pinned in
  models.json (the same list as the Background panel's "Game furniture"),
  plus the field props in field-interactions.json.
- Icons already in the folder are kept. Pieces SchaleDB has no icon for (field props, a few event pieces) are
  listed: their icons are renders of the 3D model (idle pose, from the front left and above, on transparent,
  cropped and fitted to SchaleDB's 146×116), made in the browser and saved by hand. Without one the viewer shows
  the name.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SCHALE = "https://schaledb.com"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "icons" / "furniture"
UA = {"User-Agent": "ba-viewer-manifest"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def main():
    manifest = json.loads((ROOT / "models.json").read_text(encoding="utf-8"))
    cafe = json.loads(get(f"https://raw.githubusercontent.com/{manifest['repo']}/{manifest['commit']}/furniture/cafe_interactions.json"))
    field = json.loads((ROOT / "field-interactions.json").read_text(encoding="utf-8"))
    ids = sorted({it["furnitureId"] for it in [*cafe.get("interactions", []), *field] if it.get("furnitureId") and it.get("furnitureGlb")})
    furniture = json.loads(get(f"{SCHALE}/data/en/furniture.min.json"))
    furniture = list(furniture.values()) if isinstance(furniture, dict) else furniture
    icons = {f["Icon"].lower(): f["Icon"] for f in furniture if f.get("Icon")}

    OUT.mkdir(parents=True, exist_ok=True)
    fetched, missing = 0, []
    for fid in ids:
        dest = OUT / f"{fid}.webp"
        if dest.exists():
            continue
        icon = icons.get(fid.lower())
        if not icon:
            missing.append(fid)
            continue
        try:
            data = get(f"{SCHALE}/images/furniture/icon/{urllib.parse.quote(icon)}.webp")
        except urllib.error.HTTPError:
            missing.append(fid)
            continue
        if not data.startswith(b"RIFF"):
            missing.append(fid)
            continue
        dest.write_bytes(data)
        fetched += 1
        time.sleep(0.1)
    have = sum(1 for fid in ids if (OUT / f"{fid}.webp").exists())
    print(f"{len(ids)} pieces: {have} with icons ({fetched} new)")
    print(f"{len(missing)} without: {', '.join(missing) or '-'}")


if __name__ == "__main__":
    main()

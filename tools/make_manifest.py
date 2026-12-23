#!/usr/bin/env python3
"""Regenerate models.json (and icons/) from the kotonbu/BlueArchiveModels repository.

Usage: python3 tools/make_manifest.py [--check] [--local <path to a BlueArchiveModels checkout>]
- Pins the manifest to the model repo's current commit so cached models never go stale silently.
  --local reads the commit and file list from a local checkout's HEAD instead of GitHub (to build the
  manifest before that commit is pushed; push it before publishing the manifest).
- Bosses, NPCs and summons come from tools/extra_models.json: students (with names and icons) and
  environments (offered with the cafe furniture).
- Matches every model to a SchaleDB student and downloads its 2D icon into icons/<id>.webp.
  Characters SchaleDB has no student icon for use a Blue Archive wiki icon saved by hand as
  icons/npc_<name>.webp (see WIKI_ICONS); the script never downloads those.
- --check builds the list without writing anything and reports how it differs from models.json.
"""
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = "kotonbu/BlueArchiveModels"
SCHALE = "https://schaledb.com"
ROOT = Path(__file__).resolve().parent.parent
EXTRA_MODELS = ROOT / "tools" / "extra_models.json"
OUT = ROOT / "models.json"
ICONS = ROOT / "icons"
UA = {"User-Agent": "ba-viewer-manifest"}

# model-repo wording -> SchaleDB wording
NAME_ALIAS = {"Arisu": "Aris", "Shiroko＊Terror": "Shiroko*Terror", "Shiroko Terror": "Shiroko*Terror"}
VARIANT_ALIAS = {
    "Bunny Girl": "Bunny", "School Uniform": "School", "Sportswear": "Track",
    "Cheerleader": "Cheer Squad", "Camping": "Camp", "Pajama": "Pajamas",
    "Idol": "Pop Idol", "Riding": "Cycling", "Kid": "Small", "Battle": "Armed",
}
# Variants whose 3D model is identical to another entry (same geometry and textures); they only add
# animations. They're hidden from the list and their clips are merged into the main entry, labelled with
# the given suffix. (Found by comparing mesh/texture data of every model; re-check when models are added.)
MERGE = {
    "Arisu (Battle) (Carrier)": ("Arisu (Battle)", "Carrier"),
    "Eimi (Battle) (Carrier)": ("Eimi (Battle) (Scenario)", "Carrier"),
    "Kei (Carrier 2)": ("Kei", "Carrier 2"),
    "Kei (Carrier)": ("Kei (Scenario 1)", "Carrier"),
    "Toki (Battle) (Scenario)": ("Toki (Battle)", "Scenario"),
    "Reisa (Magical) (Special)": ("Reisa (Magical)", "Special"),
}
# Display overrides for entries whose file name is misleading: shown name, list label, and the SchaleDB
# student to take the icon from. The file name (used in links) stays the same.
DISPLAY = {
    "Shun (Swimsuit) (1)": {"display": "Shun (Swimsuit)", "variant": "Swimsuit"},
    "Shun (Swimsuit) (2)": {"display": "Shun (Swimsuit) (Kid)", "variant": "Swimsuit (Kid)", "icon": "Shunling (Swimsuit)"},
}
# Characters and outfits SchaleDB has no student icon for (bosses, NPCs, mobs, unplayable outfits): icon file saved
# by hand from the Blue Archive wiki (https://bluearchive.fandom.com), cropped square and sized 120 px like the
# SchaleDB icons. Mobs with no wiki icon use a crop of their sprite (Genbu Store Cook) or portrait (Masked Kyogeki:
# Peking Opera Club Student 2), or a front render of the head from this viewer (Genryumon Mafia). The wiki has no
# image of Rio's Bot: its icon is a render from this viewer (on a green background, keyed out).
WIKI_ICONS = {
    "Akemi": "npc_akemi", "Akira": "npc_akira", "Asuka": "npc_asuka", "Ayame": "npc_ayame",
    "Ayame (Corrupted)": "npc_ayame_corrupted", "Genbu Store Food Truck": "npc_genbu_store_food_truck",
    "Genbu Store Mob (AR)": "npc_genbu_store_mob_ar", "Genbu Store Mob (MG)": "npc_genbu_store_mob_mg",
    "Genbu Store Mob (SG)": "npc_genbu_store_mob_sg", "Genryumon Mob (AR)": "npc_genryumon_mob_ar",
    "Genryumon Mob (HG)": "npc_genryumon_mob_hg", "Genryumon Mob (MG)": "npc_genryumon_mob_mg",
    "Hina (Pajama)": "hina_pajama", "Hoshino (Terror)": "npc_hoshino_terror", "JTF Mob": "npc_jtf_mob",
    "Kai": "npc_kai", "Malkuth": "npc_malkuth", "Malkuth (Raid)": "npc_malkuth_raid",
    "Masked Kyogeki": "npc_masked_kyogeki", "Material Development Club Member": "npc_material_dev_member",
    "Niko (Field)": "niko_field", "Ohr": "npc_ohr", "Rio's Bot": "npc_rios_bot", "Suou": "npc_suou",
    "Toki (Abi-Eshuh)": "toki_abi_eshuh", "Trinity Mob": "npc_trinity_mob", "Yukino": "npc_yukino",
}
# Outfits SchaleDB has no icon for, shown with another student's icon (the SchaleDB name) instead of the
# base student's: Wakamo rides the hovercraft in her swimsuit.
# Students too new for SchaleDB: icon saved by hand, a head crop of their full-length art from
# https://bluearchive.wiki. Marked "student" in models.json, since a hand-saved icon otherwise means an NPC.
NEW_STUDENTS = {"Ikumi": "ikumi", "Mami": "mami"}
ICON_FROM = {"Wakamo (Hovercraft)": "Wakamo (Swimsuit)"}
# list grouping for files named differently from the student they belong to
BASE = {"Shiroko Terror (Boss)": ("Shiroko＊Terror", "Boss")}
# models in the repository that the viewer leaves out
EXCLUDE = {"Arona", "Beatrice", "Phrenapates", "Plana"}
# qualifiers that only distinguish model files, not outfits
EXTRA = re.compile(r"^(Carrier( \d+)?|Scenario( \d+)?|Cut-in|Cafe|Special|No Weapon|Prototype|\d+)$")


def get(url, accept=None):
    headers = dict(UA)
    if accept:
        headers["Accept"] = accept
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
        return r.read()


def api(path):
    return json.loads(get(f"https://api.github.com/repos/{REPO}/{path}", "application/vnd.github+json"))


def split(name):
    m = re.match(r"^(.*?)\s*((?:\([^)]*\)\s*)*)$", name)
    return m.group(1).strip(), re.findall(r"\(([^)]*)\)", m.group(2))


def resolve_icon(name, by_name):
    """Return (schale_id, exact) for a model name, or (None, False)."""
    if name in by_name:
        return by_name[name], True
    base, quals = split(name)
    base = NAME_ALIAS.get(base, base)
    quals = [VARIANT_ALIAS.get(q, q) for q in quals if not EXTRA.match(q)]
    for cand in ([f"{base} ({quals[0]})"] if quals else []) + [base]:
        if cand in by_name:
            return by_name[cand], cand == (f"{base} ({quals[0]})" if quals else base)
    return None, False


def local_tree(path):
    git = lambda *a: subprocess.run(["git", "-C", path, *a], capture_output=True, text=True, check=True).stdout
    commit = git("rev-parse", "HEAD").strip()
    tree = []
    for line in git("ls-tree", "-r", "-l", "-z", "HEAD").split("\0"):
        if not line:
            continue
        meta, p = line.split("\t", 1)
        _, kind, sha, size = meta.split()
        tree.append({"path": p, "type": kind, "sha": sha, "size": int(size) if size != "-" else 0})
    return commit, {"tree": tree}


def main():
    if "--local" in sys.argv:
        commit, tree = local_tree(sys.argv[sys.argv.index("--local") + 1])
    else:
        commit = api("commits/main")["sha"]
        tree = api(f"git/trees/{commit}?recursive=1")
        if tree.get("truncated"):
            raise SystemExit("tree listing truncated")

    students = json.loads(get(f"{SCHALE}/data/en/students.min.json"))
    students = list(students.values()) if isinstance(students, dict) else students
    by_name = {s["Name"]: s["Id"] for s in students}

    models, fallback, none = [], [], []
    for t in tree["tree"]:
        if t["type"] != "blob" or not t["path"].endswith(".glb") or "/" in t["path"]:
            continue
        name = t["path"][:-4]
        if name in EXCLUDE:
            continue
        base, quals = split(name)
        variant = ", ".join(quals)
        if name in BASE:
            base, variant = BASE[name]
        if name in WIKI_ICONS or name in NEW_STUDENTS:
            icon, exact = WIKI_ICONS.get(name) or NEW_STUDENTS[name], True
            if not (ICONS / f"{icon}.webp").exists():
                print(f"warning: wiki icon icons/{icon}.webp for {name} is missing")
        elif name in ICON_FROM:
            if ICON_FROM[name] not in by_name:
                raise SystemExit(f"ICON_FROM {ICON_FROM[name]!r} not found in SchaleDB")
            icon, exact = by_name[ICON_FROM[name]], True
        else:
            icon, exact = resolve_icon(name, by_name)
        if icon is None:
            none.append(name)
        elif not exact:
            fallback.append(name)
        entry = {"name": name, "base": base, "variant": variant,
                 "file": t["path"], "size": t["size"], "sha": t["sha"], "icon": icon}
        if name in NEW_STUDENTS:
            entry["student"] = True
        if name in DISPLAY:
            o = DISPLAY[name]
            entry["display"] = o["display"]
            entry["variant"] = o["variant"]
            if "icon" in o:
                if o["icon"] not in by_name:
                    raise SystemExit(f"DISPLAY icon {o['icon']!r} not found in SchaleDB")
                entry["icon"] = by_name[o["icon"]]
        models.append(entry)
    extra = json.loads(EXTRA_MODELS.read_text(encoding="utf-8"))
    blobs = {t["path"]: t for t in tree["tree"] if t["type"] == "blob"}
    for e in extra["students"]:
        t = blobs.get(e["file"])
        if t is None:
            print(f"warning: {e['file']} ({e['name']}) is not in the repo")
            continue
        if "icon" in e and not (ICONS / f"{e['icon']}.webp").exists():
            print(f"warning: icon icons/{e['icon']}.webp for {e['name']} is missing")
        models.append({"name": e["name"], "base": e["base"], "variant": e["variant"], "file": e["file"],
                       "size": t["size"], "sha": t["sha"], "icon": e.get("icon"), **({"lead": True} if e.get("lead") else {})})
    environments = []
    for e in extra["environments"]:
        if e["file"] not in blobs:
            print(f"warning: environment {e['file']} is not in the repo")
            continue
        environments.append(e)
    by_name = {m["name"]: m for m in models}
    for extra, (main, label) in MERGE.items():
        if extra in by_name and main in by_name:
            by_name[extra]["mergedInto"] = main
            by_name[main].setdefault("extras", []).append({"name": extra, "label": label})
        else:
            print(f"warning: merge {extra} -> {main} skipped (not in repo)")
    # a group's leader or boss (lead) comes first among its variants
    models.sort(key=lambda x: (x["base"].lower(), x["variant"] != "", not x.get("lead"), x["variant"].lower()))
    for m in models:
        m.pop("lead", None)

    if "--check" in sys.argv:
        old = {m["name"]: m for m in json.loads(OUT.read_text(encoding="utf-8"))["models"]}
        new = {m["name"]: m for m in models}
        print(f"commit {commit[:10]}: {len(new)} models (models.json has {len(old)})")
        print("added:", ", ".join(sorted(new.keys() - old.keys())) or "-")
        print("removed:", ", ".join(sorted(old.keys() - new.keys())) or "-")
        diff = [n for n in sorted(new.keys() & old.keys()) if new[n] != old[n]]
        for n in diff:
            keys = sorted(k for k in new[n].keys() | old[n].keys() if new[n].get(k) != old[n].get(k))
            print(f"  changed {n}: " + "; ".join(f"{k} {old[n].get(k)!r} -> {new[n].get(k)!r}" for k in keys))
        print(f"{len(diff)} entries differ")
        old_env = json.loads(OUT.read_text(encoding="utf-8")).get("environments", [])
        print(f"environments: {len(environments)} (models.json has {len(old_env)})")
        return

    ICONS.mkdir(exist_ok=True)
    fetched = 0
    for icon in sorted({m["icon"] for m in models if isinstance(m["icon"], int)}):
        dest = ICONS / f"{icon}.webp"
        if dest.exists():
            continue
        dest.write_bytes(get(f"{SCHALE}/images/student/icon/{icon}.webp"))
        fetched += 1
        time.sleep(0.1)

    OUT.write_text(json.dumps({"repo": REPO, "commit": commit, "models": models, "environments": environments},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(models)} models, commit {commit[:10]}); downloaded {fetched} new icons")
    print(f"{len(fallback)} models use their base outfit's icon: {', '.join(fallback)}")
    print(f"{len(none)} models have no icon: {', '.join(none) or '-'}")


if __name__ == "__main__":
    main()

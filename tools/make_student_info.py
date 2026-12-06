#!/usr/bin/env python3
"""Write student-info.json: each student's school, club, role and so on, for category search.

Usage: python3 tools/make_student_info.py   (run after tools/make_manifest.py)
- Data from SchaleDB: students.min.json for the categories, localization.min.json in every language the viewer
  has (plus SchaleDB's other Chinese set) for their names, so "school trinity", "トリニティ" and "三一" all work.
- Models are linked through the SchaleDB id in models.json's "icon". Models with a wiki icon use their base
  student (Hina (Pajama) → Hina) or an entry in NPC_INFO; the rest only have their name.
"""
import json
import re
import urllib.request
from pathlib import Path

SCHALE = "https://schaledb.com"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "student-info.json"
UA = {"User-Agent": "ba-viewer-manifest"}
LANGS = ["en", "jp", "kr", "tw", "zh", "cn"]

# category: (students.min.json field, localization tables to take names from)
CATEGORIES = {
    "school": ("School", ["School", "SchoolLong"]),
    "club": ("Club", ["Club"]),
    "type": ("SquadType", ["SquadType"]),
    "role": ("TacticRole", ["TacticRole"]),
    "position": ("Position", []),
    "attack": ("BulletType", ["BulletType"]),
    "armor": ("ArmorType", ["ArmorType", "ArmorTypeLong"]),
    "weapon": ("WeaponType", []),
    "star": ("StarGrade", []),
}
# extra English words for some values
EXTRA_NAMES = {
    "role": {"DamageDealer": ["damage dealer", "dps"], "Tanker": ["tanker"], "Supporter": ["supporter"],
             "Vehicle": ["tactical support"]},
    "type": {"Main": ["main"], "Support": ["support"]},
    "school": {"RedWinter": ["redwinter"], "WildHunt": ["wild hunt"]},
    "weapon": {"HG": ["handgun", "pistol"], "AR": ["assault rifle"], "SR": ["sniper", "sniper rifle"],
               "SMG": ["submachine gun"], "SG": ["shotgun"], "MG": ["machine gun"], "GL": ["grenade launcher"],
               "RL": ["rocket launcher"], "RG": ["railgun"], "MT": ["mortar"], "FT": ["flamethrower"]},
    "star": {"1": ["1★"], "2": ["2★"], "3": ["3★"]},
}
SKIP = {("club", "EmptyClub")}  # "None": not a club
# Models SchaleDB has no student for: (school, club) codes, from the story
NPC_INFO = {
    "Trinity Mob": ("Trinity", None),
    "JTF Mob": ("Trinity", "Justice"),
    "Material Development Club Member": ("Millennium", None),
    "Genryumon Mob (AR)": ("Shanhaijing", "Genryumon"),
    "Genryumon Mob (HG)": ("Shanhaijing", "Genryumon"),
    "Genryumon Mob (MG)": ("Shanhaijing", "Genryumon"),
    "Ayame": ("Hyakkiyako", "Hyakkayouran"),
    "Ayame (Corrupted)": ("Hyakkiyako", "Hyakkayouran"),
    "Yukino": ("SRT", "FoxSquad"),
}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.loads(r.read())


def split_base(name):
    return re.sub(r"\s*\(.*$", "", name)


def main():
    models = json.loads((ROOT / "models.json").read_text(encoding="utf-8"))["models"]
    students = get(f"{SCHALE}/data/en/students.min.json")
    students = list(students.values()) if isinstance(students, dict) else students
    loc = {lang: get(f"{SCHALE}/data/{lang}/localization.min.json") for lang in LANGS}
    by_name = {s["Name"]: s for s in students}

    keys = list(CATEGORIES)
    used = {k: set() for k in keys}
    out_students = {}

    def record(sid, codes):
        codes = [None if c is None or (k, c) in SKIP else str(c) for k, c in zip(keys, codes)]
        for k, c in zip(keys, codes):
            if c is not None:
                used[k].add(c)
        out_students[str(sid)] = codes

    by_id = {s["Id"]: s for s in students}
    for m in models:
        icon = m["icon"]
        if isinstance(icon, int) and icon in by_id:
            s = by_id[icon]
            record(icon, [s.get(f) for f, _ in CATEGORIES.values()])

    npcs, missing = {}, []
    for m in models:
        if isinstance(m["icon"], int):
            continue
        name = m["name"]
        if name in NPC_INFO:
            school, club = NPC_INFO[name]
            key = f"npc:{name}"
            record(key, [school, club] + [None] * (len(keys) - 2))
            npcs[name] = key
        elif split_base(name) in by_name:
            sid = by_name[split_base(name)]["Id"]
            s = by_id[sid]
            record(sid, [s.get(f) for f, _ in CATEGORIES.values()])
            npcs[name] = str(sid)
        else:
            missing.append(name)

    values = {}
    for k, (_, tables) in CATEGORIES.items():
        values[k] = {}
        for code in sorted(used[k]):
            names = [code.lower()]
            for lang in LANGS:
                for t in tables:
                    v = loc[lang].get(t, {}).get(code)
                    if v:
                        names.append(v.lower())
            names += EXTRA_NAMES.get(k, {}).get(code, [])
            if k == "position":
                names.append(code.lower())
            values[k][code] = list(dict.fromkeys(names))

    OUT.write_text(json.dumps({"categories": keys, "values": values, "students": out_students, "npcs": npcs},
                              ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {OUT}: {len(out_students)} students, {OUT.stat().st_size // 1024} KB")
    print(f"{len(missing)} models without info: {', '.join(missing) or '-'}")


if __name__ == "__main__":
    main()

"""Write data/spells_test.csv (spell list format of spell.py) from data/test_spells.json.

The test spells are original spells, one per mechanic, shared with the Star and
Sceau web apps. In spell.py, open this CSV from the settings to browse them.

Usage: python tools_build_test_spells_csv.py
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "data" / "test_spells.json"
OUT = ROOT / "data" / "spells_test.csv"

COLUMNS = ["spell_name", "level", "school", "casting time", "duration", "range", "area", "attack",
           "ritual", "concentration", "vsm", "verbal", "somatic", "material", "Material*", "source",
           "description", "type", "tag", "multiple"]


def row(spell: dict) -> dict:
    casting = spell["castingTime"] + (" *" if "Reaction" in spell["castingTime"] else " ")
    if spell["attack"]:
        attack = spell["attack"]
    elif spell["save"]:
        attack = f"{spell['save']} Save"
    else:
        attack = "none"
    comp = spell["components"]
    return {
        "spell_name": spell["name"].lower(),
        "level": spell["level"],
        "school": spell["school"].capitalize(),
        "casting time": casting,
        "duration": spell["duration"],
        "range": spell["range"],
        "area": spell["area"] or "none",
        "attack": attack,
        "ritual": str(spell["ritual"]),
        "concentration": str(spell["concentration"]),
        "vsm": "none",
        "verbal": str(comp["v"]),
        "somatic": str(comp["s"]),
        "material": str(comp["m"]),
        "Material*": spell["material"],
        "source": "Test",
        "description": spell["description"],
        "type": spell["v6"]["type"],
        "tag": spell["v6"]["tag"],
        "multiple": str(spell["v6"]["multiple"]),
    }


def main() -> None:
    spells = json.loads(SRC.read_text(encoding="utf-8"))
    with OUT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, delimiter=";")
        writer.writeheader()
        for spell in spells:
            writer.writerow(row(spell))
    print(f"{len(spells)} test spells written to {OUT}")


if __name__ == "__main__":
    main()

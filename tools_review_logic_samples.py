from __future__ import annotations

import json
import pathlib
import random
import re
from typing import Any

import pandas as pd

import spell_logic_graph as logic


CSV_PATH = pathlib.Path("spells_with_descriptions.csv")
if not CSV_PATH.exists():
    CSV_PATH = pathlib.Path("data/spells_srd.csv")  # free SRD 5.1 spells
GOLDEN_PATH = pathlib.Path("external_data/golden_spell_graphs.json")
REPORT_PATH = pathlib.Path("external_data/spell_logic_sample_review.txt")

SEED = 260626
SAMPLE_SIZE = 20


def clean(value: Any) -> str:
    text = str(value if value is not None else "").strip()
    if text.casefold() in {"", "none", "nan", "null", "n/a", "-"}:
        return ""
    return re.sub(r"\s+", " ", text)


def norm(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value if value is not None else "").casefold()).strip()


def graph_lines(graph: logic.SpellLogicGraph) -> list[str]:
    lines: list[str] = []
    for vein in graph.veins:
        parent = f", parent={vein.parent_id}" if vein.parent_id else ""
        lines.append(f"  Vein {vein.id} ({vein.role}{parent})")
        if vein.organs:
            for organ in vein.organs:
                skin = " skin" if organ.skin else ""
                lines.append(f"    {organ.kind}: {organ.value}{skin}")
        else:
            lines.append("    <empty>")
    if graph.arteries:
        lines.append("  Arteries")
        for artery in graph.arteries:
            symbol = logic.OPERATOR_SYMBOLS.get(artery.operator, artery.operator)
            lines.append(f"    {artery.source} -- {symbol} -- {artery.target}")
    return lines


def flags_for_spell(spell: dict, graph: logic.SpellLogicGraph) -> list[str]:
    text = clean(spell.get("description", "")).casefold()
    flags: list[str] = []
    if re.search(r"\bcreate|created|creates|conjure|summon|wall|cloud|fog|web|grease|stone|ice|fire\b", text):
        flags.append("material_or_creation_text")
    if re.search(r"\bsummon|conjure\b", text):
        flags.append("summon_text")
    if re.search(r"\btransform|polymorph|becomes?|turns? into\b", text):
        flags.append("transform_text")
    if re.search(r"\bchoose|choice|chosen|your choice\b", text):
        flags.append("choice_text")
    if re.search(r"\bat the start of|at the end of|each turn|every\b", text):
        flags.append("loop_or_trigger_text")
    if any(organ.kind == "machimi" for vein in graph.veins for organ in vein.organs):
        flags.append("has_machimi")
    if any(vein.role == "summon" for vein in graph.veins):
        flags.append("has_summon_vein")
    if any(vein.role == "transform" for vein in graph.veins):
        flags.append("has_transform_vein")
    return flags


def choose_sample(df: pd.DataFrame, name_col: str) -> list[dict]:
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    golden_names = {norm(name) for name in golden}
    rows = [row.to_dict() for _, row in df.iterrows() if norm(row.get(name_col, "")) not in golden_names]

    rnd = random.Random(SEED)
    rnd.shuffle(rows)
    sample = rows[:SAMPLE_SIZE]

    # Add a few deterministic pressure cases when they did not land randomly.
    wanted = [
        "grease",
        "fog cloud",
        "cloudkill",
        "wall of stone",
        "wall of ice",
        "summon lesser demons",
        "polymorph",
        "major image",
    ]
    by_name = {norm(row.get(name_col, "")): row for row in rows}
    present = {norm(row.get(name_col, "")) for row in sample}
    for name in wanted:
        key = norm(name)
        if key in by_name and key not in present:
            sample.append(by_name[key])
            present.add(key)
    return sample


def main() -> None:
    df = pd.read_csv(CSV_PATH, sep=";", engine="python", encoding="utf-8-sig")
    name_col = "spell_name" if "spell_name" in df.columns else "name"
    sample = choose_sample(df, name_col)

    lines = [
        f"seed={SEED}",
        f"sample_size={len(sample)}",
        "",
    ]
    for index, spell in enumerate(sample, 1):
        name = clean(spell.get(name_col, ""))
        graph = logic.build_logic_graph(spell)
        desc = clean(spell.get("description", ""))[:420]
        lines.append(f"## {index}. {name}")
        lines.append(f"level={clean(spell.get('level', ''))} tag={clean(spell.get('tag', ''))} range={clean(spell.get('range', ''))} duration={clean(spell.get('duration', ''))}")
        flags = flags_for_spell(spell, graph)
        lines.append("flags=" + (", ".join(flags) if flags else "<none>"))
        lines.append("description=" + (desc or "<none>"))
        lines.extend(graph_lines(graph))
        lines.append("")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(REPORT_PATH)
    print("\n".join(lines[:80]))


if __name__ == "__main__":
    main()

from __future__ import annotations

import csv
import json
import pathlib
import re
from typing import Any

import pandas as pd

import spell_logic_graph as logic


CSV_PATH = pathlib.Path("spells_with_descriptions.csv")
if not CSV_PATH.exists():
    CSV_PATH = pathlib.Path("data/spells_srd.csv")  # free SRD 5.1 spells
GOLDEN_PATH = pathlib.Path("external_data/golden_spell_graphs.json")
REPORT_PATH = pathlib.Path("external_data/spell_golden_graphs_report.csv")
SUMMARY_PATH = pathlib.Path("external_data/spell_golden_graphs_summary.txt")


def norm(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value if value is not None else "").casefold()).strip()


def graph_shape(graph: logic.SpellLogicGraph) -> dict[str, Any]:
    return {
        "veins": [
            {
                "id": vein.id,
                "role": vein.role,
                **({"parent": vein.parent_id} if vein.parent_id else {}),
                "organs": [organ.value for organ in vein.organs],
            }
            for vein in graph.veins
        ],
        "arteries": [
            {
                "source": artery.source,
                "operator": artery.operator,
                "target": artery.target,
            }
            for artery in graph.arteries
        ],
    }


def add_issue(rows: list[dict[str, str]], spell: str, category: str, detail: str) -> None:
    rows.append({"spell": spell, "category": category, "detail": detail})


def compare_spell(spell_name: str, expected: dict[str, Any], actual: dict[str, Any]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    expected_veins = expected.get("veins", [])
    actual_veins = actual.get("veins", [])
    if expected_veins != actual_veins:
        add_issue(
            rows,
            spell_name,
            "veins_mismatch",
            f"expected={expected_veins} actual={actual_veins}",
        )

    expected_arteries = expected.get("arteries", [])
    actual_arteries = actual.get("arteries", [])
    if expected_arteries != actual_arteries:
        add_issue(
            rows,
            spell_name,
            "arteries_mismatch",
            f"expected={expected_arteries} actual={actual_arteries}",
        )
    return rows


def main() -> None:
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    df = pd.read_csv(CSV_PATH, sep=";", engine="python", encoding="utf-8-sig")
    by_name = {norm(row.get("spell_name", row.get("name", ""))): row.to_dict() for _, row in df.iterrows()}

    rows: list[dict[str, str]] = []
    for spell_name, expected in golden.items():
        spell = by_name.get(norm(spell_name))
        if spell is None:
            add_issue(rows, spell_name, "missing_spell", "Spell absent du CSV.")
            continue
        actual = graph_shape(logic.build_logic_graph(spell))
        rows.extend(compare_spell(spell_name, expected, actual))

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["spell", "category", "detail"], delimiter=";")
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        f"golden_spells={len(golden)}",
        f"issues={len(rows)}",
    ]
    if rows:
        lines.extend(["", "top issues:"])
        for row in rows[:40]:
            lines.append(f"{row['spell']};{row['category']};{row['detail']}")
    SUMMARY_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(SUMMARY_PATH)
    print(REPORT_PATH)
    print("\n".join(lines))


if __name__ == "__main__":
    main()

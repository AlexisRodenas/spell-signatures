from __future__ import annotations

import csv
import pathlib
import re
from collections import Counter, defaultdict
from typing import Any

import pandas as pd

import spell_logic_graph as logic


CSV_PATH = pathlib.Path("spells_with_descriptions.csv")
if not CSV_PATH.exists():
    CSV_PATH = pathlib.Path("data/spells_srd.csv")  # free SRD 5.1 spells
REPORT_PATH = pathlib.Path("external_data/spell_literal_coverage_report.csv")
BY_SPELL_PATH = pathlib.Path("external_data/spell_literal_coverage_by_spell.csv")
SUMMARY_PATH = pathlib.Path("external_data/spell_literal_coverage_summary.txt")

NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}


def clean(value: Any) -> str:
    text = str(value if value is not None else "").strip()
    if text.casefold() in {"", "none", "nan", "null", "n/a", "-"}:
        return ""
    return re.sub(r"\s+", " ", text)


def norm(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", clean(value).casefold())


def text_before_scaling(spell: dict[str, Any]) -> str:
    text = clean(spell.get("description", ""))
    text = logic._normalise_text_dice(text)
    return re.split(
        r"\bAt Higher Levels\b|"
        r"\bThis spell'?s damage increases\b|"
        r"\bThis spell creates more\b|"
        r"\bAt 5th level\b|"
        r"\bWhen you reach 5th level\b",
        text,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]


def graph_blob(graph: logic.SpellLogicGraph) -> str:
    values: list[str] = []
    for vein in graph.veins:
        values.extend([vein.id, vein.role])
        for organ in vein.organs:
            values.extend([organ.kind, str(organ.value)])
    for artery in graph.arteries:
        values.extend([artery.source, artery.operator, artery.target])
    return " ".join(norm(value) for value in values)


def graph_raw_values(graph: logic.SpellLogicGraph) -> list[str]:
    values: list[str] = []
    for vein in graph.veins:
        values.extend([vein.id, vein.role])
        for organ in vein.organs:
            values.append(str(organ.value))
    for artery in graph.arteries:
        values.extend([artery.source, artery.operator, artery.target])
    return values


def as_int_text(value: str) -> str:
    return str(int(str(value).replace(",", "")))


def feet_from_number(value: str, unit: str) -> str:
    number = float(str(value).replace(",", ""))
    unit = unit.casefold()
    if unit.startswith("mile"):
        number *= 5280
    return str(int(number)) if abs(number - round(number)) < 1e-9 else f"{number:.2f}".rstrip("0").rstrip(".")


def seconds_from_number(value: str, unit: str) -> str:
    number = float(str(value).replace(",", ""))
    unit = unit.casefold()
    multiplier = 1
    if unit.startswith("round"):
        multiplier = 6
    elif unit.startswith("minute"):
        multiplier = 60
    elif unit.startswith("hour"):
        multiplier = 3600
    elif unit.startswith("day"):
        multiplier = 86400
    elif unit.startswith("week"):
        multiplier = 604800
    elif unit.startswith("month"):
        multiplier = 2592000
    elif unit.startswith("year"):
        multiplier = 31536000
    seconds = number * multiplier
    return str(int(seconds)) if abs(seconds - round(seconds)) < 1e-9 else f"{seconds:.2f}".rstrip("0").rstrip(".")


def add_expected(rows: list[dict[str, str]], category: str, value: str, detail: str) -> None:
    key = (category, value, detail)
    if not any((row["category"], row["value"], row["detail"]) == key for row in rows):
        rows.append({"category": category, "value": value, "detail": detail})


def expected_literals(spell: dict[str, Any]) -> list[dict[str, str]]:
    text = text_before_scaling(spell)
    distance_text = re.sub(r"\bsuch\s+as\b[^\n]+", "", text, flags=re.IGNORECASE)
    rows: list[dict[str, str]] = []

    for match in re.finditer(r"\b(\d[\d,]*)\s*d\s*(\d+)\b", text, re.IGNORECASE):
        add_expected(rows, "dice", f"{as_int_text(match.group(1))}d{as_int_text(match.group(2))}", match.group(0))

    for match in re.finditer(r"\b(\d[\d,]*)\s*(feet|foot|ft|miles?|mile)\b|\b(\d[\d,]*)[- ](foot|feet)\b", distance_text, re.IGNORECASE):
        number = match.group(1) or match.group(3)
        unit = match.group(2) or match.group(4)
        ft = feet_from_number(number, unit)
        add_expected(rows, "distance", f"{ft}ft", match.group(0))

    for match in re.finditer(r"\b(\d[\d,]*)\s*(inches?|inch)\b", text, re.IGNORECASE):
        add_expected(rows, "inch", f"{as_int_text(match.group(1))}in", match.group(0))

    for match in re.finditer(r"\b(\d[\d,]*)\s*(rounds?|minutes?|hours?|days?|weeks?|months?|years?)\b", text, re.IGNORECASE):
        seconds = seconds_from_number(match.group(1), match.group(2))
        add_expected(rows, "duration", f"{seconds}time", match.group(0))

    for match in re.finditer(r"\b(\d[\d,]*)\s*gp\b", text, re.IGNORECASE):
        add_expected(rows, "cost", f"{as_int_text(match.group(1))}gp", match.group(0))

    for match in re.finditer(r"\b(\d[\d,]*)\s*percent\b|\b(\d[\d,]*)\s*%\b", text, re.IGNORECASE):
        number = match.group(1) or match.group(2)
        add_expected(rows, "percent", f"{as_int_text(number)}pct", match.group(0))

    for match in re.finditer(r"\b(?:up to|at least|no more than|more than|fewer than|or fewer|or less|or lower)\s+(\d[\d,]*)\b", text, re.IGNORECASE):
        add_expected(rows, "threshold", as_int_text(match.group(1)), match.group(0))

    for match in re.finditer(r"\b(?:up to|at least|no more than|more than|fewer than|or fewer|or less|or lower)\s+(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b", text, re.IGNORECASE):
        add_expected(rows, "threshold", str(NUMBER_WORDS[match.group(1).casefold()]), match.group(0))

    if re.search(r"\bwhich the spell consumes\b|\bwhich .* consumes\b|\bconsumed\b", text, re.IGNORECASE):
        add_expected(rows, "consumed", "CONSUME", "material consumed")

    return rows


def literal_present(graph: logic.SpellLogicGraph, expected: dict[str, str]) -> bool:
    blob = graph_blob(graph)
    value = expected["value"]
    compact = norm(value)
    category = expected["category"]
    if compact in blob:
        return True
    if category == "distance" and compact.endswith("ft"):
        number = compact[:-2]
        return any(number in norm(raw) and "ft" in norm(raw) for raw in graph_raw_values(graph))
    if category == "duration" and compact.endswith("time"):
        number = compact[:-4]
        return any(number in norm(raw) and ("time" in norm(raw) or "sec" in norm(raw)) for raw in graph_raw_values(graph))
    if category == "dice":
        return compact in blob
    return False


def audit() -> list[dict[str, str]]:
    df = pd.read_csv(CSV_PATH, sep=";", engine="python", encoding="utf-8-sig")
    rows: list[dict[str, str]] = []
    for _, row in df.iterrows():
        spell = row.to_dict()
        name = clean(spell.get("spell_name") or spell.get("name"))
        graph = logic.build_logic_graph(spell)
        for expected in expected_literals(spell):
            if literal_present(graph, expected):
                continue
            rows.append({
                "severity": "HIGH" if expected["category"] in {"dice", "distance", "duration"} else "MED",
                "category": expected["category"],
                "spell": name,
                "level": clean(spell.get("level")),
                "tag": clean(spell.get("tag")),
                "value": expected["value"],
                "detail": expected["detail"],
                "graph_roles": " ".join(vein.role for vein in graph.veins),
            })
    return rows


def write_reports(rows: list[dict[str, str]]) -> None:
    fields = ["severity", "category", "spell", "level", "tag", "value", "detail", "graph_roles"]
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)

    by_spell: dict[str, Counter[str]] = defaultdict(Counter)
    details: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        by_spell[row["spell"]][row["severity"]] += 1
        by_spell[row["spell"]][row["category"]] += 1
        details[row["spell"]].append(f"{row['category']}={row['value']} ({row['detail']})")

    by_spell_rows: list[dict[str, str]] = []
    for spell, counts in sorted(
        by_spell.items(),
        key=lambda item: (-(item[1].get("HIGH", 0) * 100 + item[1].get("MED", 0)), item[0]),
    ):
        by_spell_rows.append({
            "spell": spell,
            "high": str(counts.get("HIGH", 0)),
            "med": str(counts.get("MED", 0)),
            "missing": " | ".join(details[spell][:12]),
        })

    with BY_SPELL_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["spell", "high", "med", "missing"], delimiter=";")
        writer.writeheader()
        writer.writerows(by_spell_rows)

    severity_counts = Counter(row["severity"] for row in rows)
    category_counts = Counter(row["category"] for row in rows)
    lines = [
        f"spells_with_issues={len(by_spell)}",
        f"issues={len(rows)}",
        "",
        "severity_counts:",
    ]
    for severity, count in severity_counts.most_common():
        lines.append(f"{severity};{count}")
    lines.extend(["", "top_categories:"])
    for category, count in category_counts.most_common(30):
        lines.append(f"{category};{count}")
    lines.extend(["", "worst_spells:"])
    for row in by_spell_rows[:50]:
        lines.append(f"{row['spell']};HIGH={row['high']};MED={row['med']};{row['missing']}")
    SUMMARY_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    rows = audit()
    write_reports(rows)
    print(SUMMARY_PATH)
    print(REPORT_PATH)
    print(BY_SPELL_PATH)
    print(SUMMARY_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()

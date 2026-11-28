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
REPORT_PATH = pathlib.Path("external_data/spell_option_coverage_report.csv")
BY_SPELL_PATH = pathlib.Path("external_data/spell_option_coverage_by_spell.csv")
SUMMARY_PATH = pathlib.Path("external_data/spell_option_coverage_summary.txt")

KNOWN_NON_OPTIONS = {
    "at higher levels",
    "components",
    "duration",
    "ending the effect",
    "range",
    "material",
    "source",
    "special",
}

# Choices written as inline prose or bullet lists without headings cannot be
# recovered reliably by the generic heading parser.  Keeping this compact
# catalogue makes their absence an audit failure instead of a silent omission.
KNOWN_EXPECTED_OPTIONS = {
    "alarm": ("mental", "audible"),
    "animate dead": ("bones", "corpse"),
    "clairvoyance": ("seeing", "hearing"),
    "enlarge/reduce": ("enlarge", "reduce"),
    "gust": ("creature", "object", "sensory"),
    "magic circle": ("CEL", "ELM", "FEY", "FND", "UND", "inward", "outward"),
    "mold earth": ("excavate", "mark", "terrain"),
    "summon aberration": ("Beholderkin", "Slaad", "Star Spawn"),
    "summon beast": ("Air", "Land", "Water"),
    "summon celestial": ("Avenger", "Defender"),
    "summon fey": ("Fuming", "Mirthful", "Tricksy"),
    "summon fiend": ("Demon", "Devil", "Yugoloth"),
    "summon shadowspawn": ("Fury", "Despair", "Fear"),
    "summon undead": ("Ghostly", "Putrid", "Skeletal"),
    "tasha's mind whip": ("MV", "ACT", "BA"),
    "wish": ("duplicate", "object", "restore", "resistance", "immunity", "reroll", "free"),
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
    return re.split(r"\bAt Higher Levels\b", text, maxsplit=1, flags=re.IGNORECASE)[0]


def graph_values(graph: logic.SpellLogicGraph) -> list[str]:
    values: list[str] = []
    for vein in graph.veins:
        values.extend([vein.id, vein.role])
        for organ in vein.organs:
            values.append(str(organ.value))
    for artery in graph.arteries:
        values.extend([artery.source, artery.operator, artery.target])
    return values


def graph_norm_blob(graph: logic.SpellLogicGraph) -> str:
    return " ".join(norm(value) for value in graph_values(graph))


def option_token(value: str) -> str:
    return logic._short_choice_option(value)


def heading_options(text: str) -> list[str]:
    options: list[str] = []
    # D&D descriptions often use "Name. Effect" inside paragraphs or after line breaks.
    pattern = re.compile(
        r"(?:^|[\n\r]\s*|(?<=\.)\s+)"
        r"([A-Z][A-Za-z' -]{2,42})\.\s+"
        r"(?=[A-Z0-9])"
    )
    for match in pattern.finditer(text):
        value = clean(match.group(1))
        if not value:
            continue
        key = value.casefold()
        if key in KNOWN_NON_OPTIONS:
            continue
        if re.match(r"^(?:the|a|an|it|its|your|you|choose|make|when|if|after|on)\b", key):
            continue
        if value.lower().startswith(("round ", "stage ")):
            continue
        # Sentences like "The target." are not option headings.
        if key in {"the target", "a target", "the spell", "this spell"}:
            continue
        if value not in options:
            options.append(value)
    return options


def choose_list_options(text: str) -> list[str]:
    options: list[str] = []
    patterns = (
        r"\bchoose\s+(?:one\s+)?(?:of|from)\s+(?:any\s+of\s+)?(?:the\s+)?following[^:.\n]*[:.]?\s*(.{0,900})",
        r"\bchoose\s+the\s+effect\s+from\s+the\s+following\s+list[^.]*\.\s*(.{0,1200})",
    )
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if not match:
            continue
        chunk = re.split(
            r"\bAt Higher Levels\b|\bWhen the spell ends\b|\bAfter using\b",
            match.group(1),
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0]
        options.extend(heading_options(chunk))
    return list(dict.fromkeys(options))


def table_options(text: str) -> list[str]:
    options: list[str] = []
    # Capture common compact table rows: "1 Acid", "Red.", "Round 1.", etc.
    for match in re.finditer(r"(?:^|\n)\s*(?:\d+(?:-\d+)?|Red|Orange|Yellow|Green|Blue|Indigo|Violet)\s+([A-Z][A-Za-z' -]{2,36})", text):
        value = clean(match.group(1))
        if value and value not in options:
            options.append(value)
    return options


def expected_options(spell: dict[str, Any]) -> list[str]:
    text = text_before_scaling(spell)
    options = []
    spell_name = clean(spell.get("spell_name") or spell.get("name")).casefold()
    options.extend(KNOWN_EXPECTED_OPTIONS.get(spell_name, ()))
    options.extend(choose_list_options(text))
    headings = heading_options(text)
    # Only treat free headings as required when the spell has several; one-off
    # headings are often prose sections instead of real selectable branches.
    if len(headings) >= 3:
        options.extend(headings)
    options.extend(table_options(text))
    cleaned: list[str] = []
    for option in options:
        token = option_token(option)
        if not token or len(token) < 2:
            continue
        if option.casefold() in KNOWN_NON_OPTIONS:
            continue
        if option not in cleaned:
            cleaned.append(option)
    return cleaned


def option_present(graph: logic.SpellLogicGraph, option: str) -> bool:
    token = option_token(option)
    blob = graph_norm_blob(graph)
    return norm(option) in blob or norm(token) in blob


def option_is_branched(graph: logic.SpellLogicGraph, option: str) -> bool:
    wanted = norm(option_token(option))
    if not wanted:
        return False
    choices = [vein for vein in graph.veins if vein.role == "choice"]
    for choice in choices:
        if any(
            norm(option_token(organ.value)) == wanted and getattr(organ, "parent", "") == choice.id
            for organ in choice.organs
        ):
            return True
        for child in graph.veins:
            if child.parent_id != choice.id:
                continue
            if any(norm(option_token(organ.value)) == wanted for organ in child.organs if organ.kind == "option"):
                return True
    return False


def audit() -> list[dict[str, str]]:
    df = pd.read_csv(CSV_PATH, sep=";", engine="python", encoding="utf-8-sig")
    rows: list[dict[str, str]] = []
    for _, row in df.iterrows():
        spell = row.to_dict()
        name = clean(spell.get("spell_name") or spell.get("name"))
        graph = logic.build_logic_graph(spell)
        options = expected_options(spell)
        if len(options) < 2:
            continue
        missing = [option for option in options if not option_present(graph, option)]
        missing.extend(
            f"tree:{option}"
            for option in options
            if option_present(graph, option) and not option_is_branched(graph, option)
        )
        if not missing:
            continue
        rows.append({
            "severity": "HIGH" if len(missing) >= 3 else "MED",
            "spell": name,
            "level": clean(spell.get("level")),
            "tag": clean(spell.get("tag")),
            "expected_options": "|".join(options),
            "missing_options": "|".join(missing),
            "graph_roles": " ".join(vein.role for vein in graph.veins),
        })
    return rows


def write_reports(rows: list[dict[str, str]]) -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fields = ["severity", "spell", "level", "tag", "expected_options", "missing_options", "graph_roles"]
    with REPORT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)

    by_spell: list[dict[str, str]] = []
    for row in rows:
        missing = [value for value in row["missing_options"].split("|") if value]
        by_spell.append({
            "spell": row["spell"],
            "severity": row["severity"],
            "missing_count": str(len(missing)),
            "missing_options": row["missing_options"],
        })
    by_spell.sort(key=lambda r: (-int(r["missing_count"]), r["spell"]))
    with BY_SPELL_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["spell", "severity", "missing_count", "missing_options"], delimiter=";")
        writer.writeheader()
        writer.writerows(by_spell)

    severity_counts = Counter(row["severity"] for row in rows)
    lines = [
        f"spells_with_issues={len(rows)}",
        f"issues={sum(len(row['missing_options'].split('|')) for row in rows)}",
        "",
        "severity_counts:",
    ]
    for severity, count in severity_counts.most_common():
        lines.append(f"{severity};{count}")
    lines.extend(["", "worst_spells:"])
    for row in by_spell[:40]:
        lines.append(f"{row['spell']};{row['severity']};missing={row['missing_count']};{row['missing_options']}")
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

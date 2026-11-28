# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import pathlib
import re


ROOT = pathlib.Path("external_data/foundry_dnd5e_spells_yml")
OUT = pathlib.Path("external_data/foundry_dnd5e_spells_parsed.json")


def _first(pattern: str, text: str, default: str = "", flags: int = re.M) -> str:
    match = re.search(pattern, text, flags)
    if not match:
        return default
    return match.group(1).strip().strip("'\"")


def _top_block(name: str, text: str) -> str:
    match = re.search(rf"^  {re.escape(name)}:\n(?P<body>(?:    .+\n)+)", text, re.M)
    return match.group("body") if match else ""


def _activities(text: str) -> list[dict]:
    activities: list[dict] = []
    match = re.search(r"^  activities:\n(?P<body>(?:    .+\n|      .+\n|        .+\n|          .+\n|            .+\n|              .+\n|                .+\n)+)", text, re.M)
    if not match:
        return activities

    body = match.group("body")
    starts = list(re.finditer(r"^    ([A-Za-z0-9_-]+):\n", body, re.M))
    for idx, start in enumerate(starts):
        end = starts[idx + 1].start() if idx + 1 < len(starts) else len(body)
        block = body[start.end():end]
        typ = _first(r"^      type:\s*(.+)$", block)
        if not typ:
            continue
        activity = {"id": start.group(1), "type": typ}
        save = _first(r"^        ability:\s*(.+)$", block)
        if save:
            activity["save"] = save
        on_save = _first(r"^        onSave:\s*(.+)$", block)
        if on_save:
            activity["onSave"] = on_save

        damage_parts: list[dict] = []
        for part in re.finditer(
            r"^          - number:\s*([^\n]+)\n"
            r"\s+denomination:\s*([^\n]+)"
            r"(?P<rest>(?:\n\s+[^-][^\n]*){0,28})",
            block,
            re.M,
        ):
            rest = part.group("rest")
            types = [value.strip() for value in re.findall(r"^              -\s*([^\n]+)", rest, re.M)]
            scale_number = _first(r"^              number:\s*([^\n]+)", rest)
            damage_parts.append(
                {
                    "number": part.group(1).strip().strip("'\""),
                    "denomination": part.group(2).strip().strip("'\""),
                    "types": types,
                    "scale_number": scale_number,
                }
            )
        if damage_parts:
            activity["damage_parts"] = damage_parts

        activities.append(activity)
    return activities


def parse_file(path: pathlib.Path) -> dict:
    text = path.read_text(encoding="utf-8")
    target = _top_block("target", text)
    range_block = _top_block("range", text)
    duration = _top_block("duration", text)
    return {
        "name": _first(r"^name:\s*(.+)$", text, path.stem),
        "identifier": _first(r"^  identifier:\s*(.+)$", text, path.stem),
        "level": _first(r"^  level:\s*(.+)$", text),
        "range": {
            "value": _first(r"^    value:\s*([^\n]+)$", range_block),
            "units": _first(r"^    units:\s*([^\n]+)$", range_block),
        },
        "duration": {
            "value": _first(r"^    value:\s*([^\n]+)$", duration),
            "units": _first(r"^    units:\s*([^\n]+)$", duration),
        },
        "target": {
            "type": _first(r"^      type:\s*([^\n]+)$", target),
            "size": _first(r"^      size:\s*([^\n]+)$", target),
            "units": _first(r"^      units:\s*([^\n]+)$", target),
        },
        "activities": _activities(text),
        "file": path.name,
    }


def main() -> None:
    rows = [parse_file(path) for path in sorted(ROOT.glob("*.yml"))]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{OUT} {len(rows)}")
    for row in rows[:3]:
        print(row)


if __name__ == "__main__":
    main()

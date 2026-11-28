# -*- coding: utf-8 -*-
from __future__ import annotations

import os

import argparse
import json
import random
import re

import pandas as pd

import spell_logic_graph as logic


CSV_PATH = "spells_with_descriptions.csv"
if not os.path.exists(CSV_PATH):
    CSV_PATH = "data/spells_srd.csv"  # free SRD 5.1 spells
FOUNDRY_PATH = "external_data/foundry_dnd5e_spells_parsed.json"


def norm(value) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()


def foundry_damage_parts(foundry_spell: dict) -> list[str]:
    parts: list[str] = []
    for activity in foundry_spell.get("activities", []):
        for part in activity.get("damage_parts", []):
            number = str(part.get("number", "")).strip()
            denomination = str(part.get("denomination", "")).strip()
            if number and denomination:
                types = ",".join(part.get("types", []))
                suffix = f" {types}" if types else ""
                parts.append(f"{number}d{denomination}{suffix}")
    return parts


def our_damage_parts(graph: logic.SpellLogicGraph) -> list[str]:
    return [
        organ.value
        for vein in graph.veins
        if vein.role == "damage"
        for organ in vein.organs
        if organ.kind == "damage"
    ]


def print_our_graph(graph: logic.SpellLogicGraph) -> None:
    for vein in graph.veins:
        print(f"Vein {vein.id} ({vein.role})")
        for organ in vein.organs:
            skin = " skin" if organ.skin else ""
            print(f"  {organ.kind}: {organ.value}{skin}")
        print()
    for artery in graph.arteries:
        symbol = logic.OPERATOR_SYMBOLS.get(artery.operator, artery.operator)
        print(f"Artery {artery.source} -- {symbol} -- {artery.target}")


def print_foundry(foundry_spell: dict) -> None:
    print(f"Foundry name: {foundry_spell.get('name')}")
    print(f"level: {foundry_spell.get('level')}")
    print(f"range: {foundry_spell.get('range')}")
    print(f"target: {foundry_spell.get('target')}")
    print(f"duration: {foundry_spell.get('duration')}")
    print("activities:")
    for activity in foundry_spell.get("activities", []):
        bits = [activity.get("type", "?")]
        if activity.get("save"):
            bits.append(f"save={activity['save']}")
        if activity.get("onSave"):
            bits.append(f"onSave={activity['onSave']}")
        print("  - " + ", ".join(bits))
        for part in activity.get("damage_parts", []):
            print(
                "      damage "
                f"{part.get('number')}d{part.get('denomination')} "
                f"types={part.get('types', [])} "
                f"scale={part.get('scale_number', '')}"
            )


def compare_notes(graph: logic.SpellLogicGraph, foundry_spell: dict) -> list[str]:
    notes: list[str] = []
    our_roles = {vein.role for vein in graph.veins}
    foundry_types = [activity.get("type") for activity in foundry_spell.get("activities", [])]
    foundry_damage = foundry_damage_parts(foundry_spell)
    our_damage = our_damage_parts(graph)

    if "heal" in foundry_types and "heal" not in our_roles:
        notes.append("Foundry classe l'effet en heal, nous non.")
    if "summon" in foundry_types and "summon" not in our_roles:
        notes.append("Foundry classe l'effet en summon, nous non.")
    if "attack" in foundry_types:
        has_attack = any(
            organ.kind == "attack"
            for vein in graph.veins
            for organ in vein.organs
        )
        if not has_attack:
            notes.append("Foundry a une activite attack, notre cible n'a pas d'organe attack.")
    if len(foundry_damage) > len(our_damage):
        notes.append(f"Foundry a plus de paquets damage: {foundry_damage} vs {our_damage}.")
    if foundry_damage and not our_damage:
        notes.append(f"Foundry a du damage, notre graph non: {foundry_damage}.")
    foundry_saves = [
        activity.get("save")
        for activity in foundry_spell.get("activities", [])
        if activity.get("save")
    ]
    our_saves = [
        organ.value.casefold()
        for vein in graph.veins
        if vein.id == "save"
        for organ in vein.organs
        if organ.kind == "save"
    ]
    if foundry_saves and not our_saves:
        notes.append(f"Foundry a un save {foundry_saves}, notre graph non.")
    return notes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--spell", default="")
    parser.add_argument("--random", action="store_true")
    parser.add_argument("--diffs", action="store_true")
    args = parser.parse_args()

    df = pd.read_csv(CSV_PATH, sep=";", engine="python", encoding="utf-8-sig")
    foundry_rows = json.load(open(FOUNDRY_PATH, encoding="utf-8"))
    foundry_by_name = {norm(row.get("name")): row for row in foundry_rows}

    matched_rows = [
        row.to_dict()
        for _, row in df.iterrows()
        if norm(row.get("spell_name")) in foundry_by_name
    ]

    if args.diffs:
        diffs = []
        for spell in matched_rows:
            graph = logic.build_logic_graph(spell)
            foundry_spell = foundry_by_name[norm(spell["spell_name"])]
            notes = compare_notes(graph, foundry_spell)
            if notes:
                diffs.append((spell["spell_name"], notes))
        print(f"matches: {len(matched_rows)}")
        print(f"interesting diffs: {len(diffs)}")
        for name, notes in diffs[:120]:
            print(f"- {name}: {' | '.join(notes)}")
        return

    if args.spell:
        wanted = norm(args.spell)
        candidates = [row for row in matched_rows if norm(row.get("spell_name")) == wanted]
        if not candidates:
            raise SystemExit(f"Spell not found or not matched in Foundry: {args.spell}")
        spell = candidates[0]
    else:
        spell = random.choice(matched_rows)

    foundry_spell = foundry_by_name[norm(spell["spell_name"])]
    graph = logic.build_logic_graph(spell)
    print(f"SPELL: {spell['spell_name']}")
    print("\nNOTRE SYSTEME")
    print_our_graph(graph)
    print("\nFOUNDRY")
    print_foundry(foundry_spell)
    notes = compare_notes(graph, foundry_spell)
    print("\nNOTES")
    if notes:
        for note in notes:
            print(f"- {note}")
    else:
        print("- Pas de difference evidente detectee automatiquement.")


if __name__ == "__main__":
    main()

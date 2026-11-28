# -*- coding: utf-8 -*-
from __future__ import annotations

import os

import csv
import json
import pathlib
import re
from collections import Counter, defaultdict
from typing import Any

import pandas as pd

import machimi_v2 as machimi
import spell_logic_graph as logic


CSV_PATH = "spells_with_descriptions.csv"
if not os.path.exists(CSV_PATH):
    CSV_PATH = "data/spells_srd.csv"  # free SRD 5.1 spells
FOUNDRY_PATH = "external_data/foundry_dnd5e_spells_parsed.json"
GOLDEN_PATH = pathlib.Path("external_data/golden_spell_graphs.json")
REPORT_PATH = pathlib.Path("external_data/spell_castability_audit_report.csv")
BY_SPELL_PATH = pathlib.Path("external_data/spell_castability_by_spell.csv")
SUMMARY_PATH = pathlib.Path("external_data/spell_castability_audit_summary.txt")

ABILITY_SAVES = {"str", "dex", "con", "int", "wis", "cha"}
RESOLUTION_ROLES = {
    "effect",
    "damage",
    "heal",
    "summon",
    "transform",
    "condition",
    "status",
    "protect",
    "detect",
    "shape",
    "movement",
}
_GOLDEN_NAMES: set[str] | None = None


def norm(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()


def clean(value: Any) -> str:
    text = str(value if value is not None else "").strip()
    if text.casefold() in {"", "none", "nan", "null", "n/a", "-"}:
        return ""
    return re.sub(r"\s+", " ", text)


def description_before_scaling(spell: dict) -> str:
    text = clean(spell.get("description", ""))
    return logic._normalise_text_dice(
        re.split(r"\bAt Higher Levels\b", text, maxsplit=1, flags=re.IGNORECASE)[0]
    )


def load_foundry() -> dict[str, dict]:
    path = pathlib.Path(FOUNDRY_PATH)
    if not path.exists():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))
    return {norm(row.get("name")): row for row in rows if isinstance(row, dict)}


def golden_names() -> set[str]:
    global _GOLDEN_NAMES
    if _GOLDEN_NAMES is not None:
        return _GOLDEN_NAMES
    if not GOLDEN_PATH.exists():
        _GOLDEN_NAMES = set()
        return _GOLDEN_NAMES
    try:
        golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
        _GOLDEN_NAMES = {norm(name) for name in golden}
    except Exception:
        _GOLDEN_NAMES = set()
    return _GOLDEN_NAMES


def foundry_activities(foundry_spell: dict | None) -> list[dict]:
    if not foundry_spell:
        return []
    return [activity for activity in foundry_spell.get("activities", []) if isinstance(activity, dict)]


def foundry_damage_parts(foundry_spell: dict | None) -> list[str]:
    parts: list[str] = []
    for activity in foundry_activities(foundry_spell):
        for part in activity.get("damage_parts", []) or []:
            number = clean(part.get("number"))
            denomination = clean(part.get("denomination"))
            if not number or not denomination:
                continue
            if number.casefold() == "null" or denomination.casefold() == "null":
                continue
            types = [clean(value) for value in (part.get("types") or []) if clean(value)]
            parts.append(f"{number}d{denomination}" + (f" {'/'.join(types)}" if types else ""))
    return parts


def text_damage_formulas(spell: dict) -> list[str]:
    text = description_before_scaling(spell)
    formulas: list[str] = []
    patterns = (
        r"\b(\d+d\d+(?:\s*\+\s*(?:\d+d\d+|\d+|(?:your\s+)?spellcasting\s+ability\s+modifier|mod))*)\s+damage\b",
        r"\b(\d+d\d+(?:\s*\+\s*(?:\d+d\d+|\d+|(?:your\s+)?spellcasting\s+ability\s+modifier|mod))*)\s+[a-z]+\s+damage\b",
        r"\btakes?\s+(\d+d\d+(?:\s*\+\s*(?:\d+d\d+|\d+|(?:your\s+)?spellcasting\s+ability\s+modifier|mod))*)\b[^.]{0,55}\bdamage\b",
        r"\bdeals?\s+(\d+d\d+(?:\s*\+\s*(?:\d+d\d+|\d+|(?:your\s+)?spellcasting\s+ability\s+modifier|mod))*)\b[^.]{0,55}\bdamage\b",
        r"\btakes?\s+(\d+)\s+[a-z]+\s+damage\b",
        r"\bdeals?\s+(\d+)\s+[a-z]+\s+damage\b",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            formula = logic._normalise_damage_formula(match.group(1))
            if formula not in formulas:
                formulas.append(formula)
    if re.search(r"\bweapon'?s\s+damage\s+die\s+becomes\s+a\s+d(\d+)\b", text, re.IGNORECASE):
        die = re.search(r"\bweapon'?s\s+damage\s+die\s+becomes\s+a\s+d(\d+)\b", text, re.IGNORECASE)
        formula = f"1d{die.group(1)}"
        if formula not in formulas:
            formulas.append(formula)
    return formulas


def text_heal_formulas(spell: dict) -> list[str]:
    text = description_before_scaling(spell)
    formulas: list[str] = []
    patterns = (
        r"\bregains?\s+(\d+d\d+(?:\s*\+\s*(?:\d+d\d+|\d+))*)\b",
        r"\bheal(?:s|ing)?\s+(\d+d\d+(?:\s*\+\s*(?:\d+d\d+|\d+))*)\b",
        r"\b(\d+d\d+(?:\s*\+\s*(?:\d+d\d+|\d+))*)\s+(?:temporary\s+)?hit points?\b",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            formula = re.sub(r"\s+", "", match.group(1).casefold())
            if formula not in formulas:
                formulas.append(formula)
    return formulas


def expects_target_save_from_text(spell: dict) -> bool:
    text = description_before_scaling(spell).casefold()
    return bool(
        re.search(
            r"\b(?:target|creature|object|each creature|each target|that creature|the creature|a creature)"
            r"[^.]{0,90}\bmust\s+(?:make|succeed on)\s+(?:a|an)\s+"
            r"(?:strength|dexterity|constitution|intelligence|wisdom|charisma)\s+saving throw\b|"
            r"\bmake\s+(?:a|an)\s+"
            r"(?:strength|dexterity|constitution|intelligence|wisdom|charisma)\s+saving throw\b",
            text,
        )
    )


def half_damage_save_text(spell: dict) -> bool:
    text = description_before_scaling(spell).casefold()
    if not expects_target_save_from_text(spell):
        return False
    return bool(re.search(r"\bhalf (?:as much|damage)|takes half\b", text))


def text_damage_types(spell: dict) -> list[str]:
    text = description_before_scaling(spell).casefold()
    types = [
        "acid",
        "bludgeoning",
        "cold",
        "fire",
        "force",
        "lightning",
        "necrotic",
        "piercing",
        "poison",
        "psychic",
        "radiant",
        "slashing",
        "thunder",
    ]
    found: list[str] = []
    for damage_type in types:
        if re.search(rf"\b{re.escape(damage_type)}\s+damage\b", text):
            found.append(damage_type)
    return found


def graph_organs(graph: logic.SpellLogicGraph) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for vein in graph.veins:
        for organ in vein.organs:
            out.append((vein.id, organ.kind, organ.value))
    return out


def graph_roles(graph: logic.SpellLogicGraph) -> set[str]:
    return {vein.role for vein in graph.veins}


def graph_has_role(graph: logic.SpellLogicGraph, role: str) -> bool:
    return any(vein.role == role for vein in graph.veins)


def graph_has_resolution(graph: logic.SpellLogicGraph) -> bool:
    return any(vein.role in RESOLUTION_ROLES for vein in graph.veins)


def graph_values(graph: logic.SpellLogicGraph, *, kind: str | None = None, role: str | None = None, vein_id: str | None = None) -> list[str]:
    values: list[str] = []
    for vein in graph.veins:
        if role is not None and vein.role != role:
            continue
        if vein_id is not None and vein.id != vein_id:
            continue
        for organ in vein.organs:
            if kind is not None and organ.kind != kind:
                continue
            values.append(str(organ.value))
    return values


def graph_has_kind(graph: logic.SpellLogicGraph, kind: str) -> bool:
    return any(organ.kind == kind for vein in graph.veins for organ in vein.organs)


def graph_has_target_type(graph: logic.SpellLogicGraph) -> bool:
    return any(
        vein.role in {"target", "target_area"} and (
            not vein.organs
            or any(
            organ.kind == "target"
            or organ.kind in {"attack", "range", "vision", "area"}
            or (
                organ.kind == "count"
                and re.search(r"(CRE|OBJ|PT|SPC|CRP|WPN|TGT|AREA|PEB|FAM)$", str(organ.value))
            )
            for organ in vein.organs
            )
        )
        for vein in graph.veins
    )


def graph_damage_values(graph: logic.SpellLogicGraph) -> list[str]:
    values = graph_values(graph, kind="damage", role="damage")
    values.extend(
        str(organ.value)
        for vein in graph.veins
        for organ in vein.organs
        if organ.kind == "damage_mod"
    )
    for effect in graph_machimi_effects(graph):
        if effect.kind in {"damage", "burn"} and effect.dice != "0":
            values.append(effect.dice)
    return values


def graph_damage_has_type(graph: logic.SpellLogicGraph) -> bool:
    return any(
        vein.role == "damage" and organ.kind in {"type", "type_mode"}
        for vein in graph.veins
        for organ in vein.organs
    ) or any(
        vein.role == "choice" and any(organ.kind == "type" for organ in vein.organs)
        for vein in graph.veins
    ) or any(
        effect.kind in {"damage", "burn"} and bool(effect.dnd_type)
        for effect in graph_machimi_effects(graph)
    )


def graph_machimi_effects(graph: logic.SpellLogicGraph) -> list[machimi.ActiveEffect]:
    effects: list[machimi.ActiveEffect] = []
    for vein in graph.veins:
        for organ in vein.organs:
            if organ.kind != "machimi":
                continue
            try:
                resolved = machimi.resolve_recipe(str(organ.value))
            except Exception:
                continue
            effects.extend(resolved.active_effects)
    return effects


def graph_area_has_targets_from_text(spell: dict, graph: logic.SpellLogicGraph) -> bool:
    text = description_before_scaling(spell).casefold()
    if not re.search(r"\beach creature\b|\beach object\b", text):
        return False
    if not graph_values(graph, kind="area"):
        return False
    wanted = "CRE" if "each creature" in text else "OBJ"
    return any(
        value == wanted
        for _vein_id, kind, value in graph_organs(graph)
        if kind == "target"
    )


def choice_is_named_enough(vein) -> bool:
    organs = list(vein.organs)
    if any(organ.kind in {"type", "entity", "stat", "cr", "material", "element", "option", "form"} for organ in organs):
        return True
    if any(organ.kind == "choice_count" for organ in organs):
        return True
    # "3opt" alone says that options exist, not what they are.
    return not any(organ.kind == "options" for organ in organs)


def has_meaningful_choice_text(spell: dict) -> bool:
    text = description_before_scaling(spell).casefold()
    return bool(
        re.search(
            r"\bchoose\s+(?:one\s+)?(?:of|from)\s+(?:any\s+of\s+)?(?:the\s+)?following\b|"
            r"\bchoose\s+(?:a|an|one|the)\s+(?:damage type|element|option|effect|rite|benefit|material|form|creature type|nature)\b|"
            r"\bone damage type of your choice\b|\bform you choose\s*:|\bshape you choose\s*:|"
            r"\bchoose\s+(?:acid|cold|fire|lightning|poison|thunder|necrotic|radiant|psychic)",
            text,
        )
    )


def has_trigger_or_repeat_text(spell: dict) -> bool:
    text = description_before_scaling(spell).casefold()
    return bool(
        re.search(
            r"\bwhen triggered\b|\bwhen .* triggers?\b|\bat the start of\b|\bat the end of\b|"
            r"\bon each of your turns\b|\bon each turn\b|\bon a later turn\b|\bas an action on your turn\b|"
            r"\bthe first time\b|\blater\b|\bdelayed\b|\brepeat\b|\brecurring\b",
            text,
        )
    )


def caster_attack_text(text: str, mode_pattern: str) -> bool:
    quantifier = r"(?:a|an|one|two|three|four|five|\d+|up to\s+(?:one|two|three|four|five|\d+))"
    make_attack = rf"make\s+{quantifier}\s+{mode_pattern}s?"
    hit_attack = rf"hit\s+with\s+(?:a|an)\s+{mode_pattern}s?"
    patterns = (
        rf"(?:^|[.!?\n]\s*)(?:(?:when|as|on)\s+[^.!?\n]{{0,80}},\s*)?{make_attack}\b",
        rf"(?:^|[.!?\n]\s*)choose\s+[^.!?\n]{{0,120}}\band\s+(?:then\s+)?{make_attack}\b",
        rf"\byou\s+(?:can\s+|must\s+|may\s+)?{make_attack}\b",
        rf"\byou\s+can\s+use\s+[^.!?\n]{{0,80}}\bto\s+{make_attack}\b",
        rf"\byou\s+[^.!?\n]{{0,80}}\band\s+(?:then\s+)?{make_attack}\b",
        rf"\bthe\s+next\s+time\s+you\s+(?:{make_attack}|{hit_attack})\b",
    )
    return any(re.search(pattern, text) for pattern in patterns)


def expects_caster_attack(spell: dict) -> bool:
    text = description_before_scaling(spell).casefold()
    attack = clean(spell.get("attack", "")).casefold()
    return bool(
        attack in {"ranged", "melee"}
        or caster_attack_text(text, r"ranged\s+spell\s+attack")
        or caster_attack_text(text, r"melee\s+spell\s+attack")
        or caster_attack_text(text, r"ranged\s+(?:weapon\s+)?attack")
        or caster_attack_text(text, r"melee\s+(?:weapon\s+)?attack")
    )


def has_target_count_text(spell: dict) -> bool:
    text = description_before_scaling(spell).casefold()
    return bool(
        re.search(
            r"\bup to (?:one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+"
            r"(?:creatures?|objects?|targets?|points?|corpses?|pebbles?|familiars?)\b|"
            r"\bone (?:creature|object|target|point|corpse)\b|"
            r"\btwo (?:creatures|objects|targets|points)\b|"
            r"\bthree (?:creatures|objects|targets|points)\b|"
            r"\bany number of\b|\beach creature\b|\beach object\b",
            text,
        )
    )


def has_heal_amount_text(spell: dict) -> bool:
    text = description_before_scaling(spell).casefold()
    return bool(
        re.search(
            r"\bregains?\s+(?:\d+d\d+|\d+)\b|\bheal(?:s|ing)?\s+(?:\d+d\d+|\d+)\b|"
            r"\btemporary hit points?\b|\bhit point maximum\b|\bhit points? (?:increase|increases)\b",
            text,
        )
    )


def add_issue(rows: list[dict], spell_name: str, severity: str, category: str, detail: str) -> None:
    rows.append(
        {
            "spell_name": spell_name,
            "severity": severity,
            "category": category,
            "detail": detail,
        }
    )


def audit_spell(spell: dict, foundry_spell: dict | None) -> tuple[logic.SpellLogicGraph | None, list[dict]]:
    spell_name = clean(spell.get("spell_name", ""))
    is_golden = norm(spell_name) in golden_names()
    issues: list[dict] = []
    try:
        graph = logic.build_logic_graph(spell)
    except Exception as exc:
        add_issue(issues, spell_name, "CRIT", "graph_error", f"{type(exc).__name__}: {exc}")
        return None, issues

    if not graph.veins:
        add_issue(issues, spell_name, "CRIT", "graph_empty", "Aucun graphe logique.")
        return graph, issues

    roles = graph_roles(graph)
    if not graph_has_resolution(graph):
        add_issue(issues, spell_name, "HIGH", "missing_resolution", f"Aucune vein d'effet resolutif. roles={sorted(roles)}")

    text = description_before_scaling(spell)
    text_low = text.casefold()
    foundry = foundry_activities(foundry_spell)
    foundry_types = [activity.get("type") for activity in foundry]
    foundry_damage = foundry_damage_parts(foundry_spell)
    foundry_saves = [
        str(activity.get("save")).casefold()
        for activity in foundry
        if str(activity.get("save", "")).casefold() in ABILITY_SAVES
    ]
    our_damage = graph_damage_values(graph)
    text_damage = text_damage_formulas(spell)
    text_heal = text_heal_formulas(spell)
    attack = clean(spell.get("attack", ""))
    tag = clean(spell.get("tag", "")).casefold()
    area = clean(spell.get("area", ""))
    duration = clean(spell.get("duration", ""))

    expects_damage = bool(foundry_damage or text_damage)
    if expects_damage and not our_damage:
        add_issue(issues, spell_name, "HIGH", "missing_damage", f"Damage attendu. foundry={foundry_damage}, text={text_damage}, tag={tag}")
    elif foundry_damage and len(foundry_damage) > len(our_damage):
        add_issue(issues, spell_name, "MED", "missing_damage_part", f"Plusieurs damages Foundry {foundry_damage}, graphe {our_damage}.")
    elif len(text_damage) > len(our_damage) and not any("+" in value for value in our_damage):
        add_issue(issues, spell_name, "MED", "missing_damage_part_text", f"Plusieurs formules texte {text_damage}, graphe {our_damage}.")

    if our_damage and text_damage_types(spell) and not graph_damage_has_type(graph) and not any(vein.role == "choice" for vein in graph.veins):
        # Force, psychic etc. matter for resistance/immunity. Untyped damage is rare and should be explicit.
        add_issue(issues, spell_name, "MED", "missing_damage_type", f"Damage {our_damage} sans type ni choix de type.")

    expects_save = bool(foundry_saves or expects_target_save_from_text(spell) or " save" in attack.casefold())
    if expects_save and not graph_values(graph, kind="save", role="save"):
        add_issue(issues, spell_name, "HIGH", "missing_save", f"Save attendu. foundry={foundry_saves}, attack={attack}")
    external_success = ""
    try:
        external_success = logic._external_dc_success(spell)
    except Exception:
        external_success = ""
    if (external_success == "half" or half_damage_save_text(spell)) and graph_values(graph, kind="save", role="save"):
        has_half = any(artery.operator == "success_half" for artery in graph.arteries)
        if not has_half and graph_has_role(graph, "damage"):
            add_issue(issues, spell_name, "HIGH", "missing_success_half", "Le sort indique demi-degats sur save reussi, mais pas d'artery OK/2.")

    expects_attack = expects_caster_attack(spell)
    external_weapon_attack = bool(
        re.search(r"\branged\s+weapon\s+attack\b", text_low)
        and any(
            organ.kind == "trigger" and "ranged" in organ.value.casefold()
            for vein in graph.veins
            for organ in vein.organs
        )
    )
    if expects_attack and not is_golden and not graph_has_kind(graph, "attack") and not external_weapon_attack:
        add_issue(issues, spell_name, "MED", "missing_attack", "Attaque attendue mais pas d'organe attack.")

    area_is_object_dimension = bool(
        graph_values(graph, kind="size")
        and re.search(r"\bobject\b[^.]{0,100}\b(?:foot|feet)\b[^.]{0,30}\bon a side\b", text_low)
    )
    if area and area.casefold() != "none" and not graph_values(graph, kind="area") and not area_is_object_dimension:
        add_issue(issues, spell_name, "HIGH", "missing_area", f"Zone CSV={area}, mais pas d'organe area.")
    foundry_target = foundry_spell.get("target") if foundry_spell else {}
    if isinstance(foundry_target, dict) and clean(foundry_target.get("type")) and clean(foundry_target.get("size")) and not graph_values(graph, kind="area") and not area_is_object_dimension:
        add_issue(issues, spell_name, "MED", "missing_area_foundry", f"Zone Foundry={foundry_target}, mais pas d'organe area.")

    if duration and not duration.casefold().startswith("instant") and not graph_values(graph, kind="duration"):
        add_issue(issues, spell_name, "HIGH", "missing_duration", f"Duree CSV={duration}, mais pas de vein duration.")

    if not graph_has_target_type(graph):
        add_issue(issues, spell_name, "LOW", "target_type_unspecified", "Target/zone sans type explicite: CRE/PT/SELF/OBJ/etc.")
    if (
        has_target_count_text(spell)
        and not is_golden
        and not graph_area_has_targets_from_text(spell, graph)
        and not any(kind in {"count", "choice_count", "quantity", "limit"} for _vid, kind, _value in graph_organs(graph))
    ):
        add_issue(issues, spell_name, "LOW", "target_count_unspecified", "Le texte precise un nombre/limite de cibles, pas encode dans le graphe.")

    if has_meaningful_choice_text(spell) and not graph_has_role(graph, "choice"):
        add_issue(issues, spell_name, "HIGH", "missing_choice", "Choix significatif dans le texte, pas de vein choice.")
    for vein in graph.veins:
        if vein.role == "choice" and not choice_is_named_enough(vein):
            add_issue(issues, spell_name, "HIGH", "choice_options_not_named", "Choice encode seulement un nombre d'options, pas les options elles-memes.")

    if "heal" in foundry_types and not graph_has_role(graph, "heal"):
        add_issue(issues, spell_name, "MED", "heal_as_effect", "Foundry=heal, graphe pas role heal.")
    if (tag in {"healing", "heal", "buff"} or "heal" in foundry_types or text_heal) and has_heal_amount_text(spell):
        has_hp_amount = any(
            kind in {"hp", "heal", "temp_hp", "number", "damage"}
            for _vid, kind, _value in graph_organs(graph)
        )
        # kind=hp alone is usually a marker, not an amount, so still flag if no numeric-looking value.
        has_numeric_hp = any(
            re.search(r"\d", value)
            or value.casefold() in {"mod", "rest", "heal", "thp"}
            or value.casefold().startswith("up")
            for _vid, kind, value in graph_organs(graph)
            if kind in {"hp", "heal", "temp_hp", "number", "damage"}
        )
        if has_hp_amount and not has_numeric_hp:
            add_issue(issues, spell_name, "MED", "heal_amount_unspecified", "Healing/temp HP present mais montant non encode.")

    if "summon" in foundry_types and not graph_has_role(graph, "summon"):
        add_issue(issues, spell_name, "MED", "summon_as_effect", "Foundry=summon, graphe pas role summon.")
    for vein in graph.veins:
        if vein.role == "summon":
            has_detail = any(organ.kind in {"entity", "stat", "cr", "options"} for organ in vein.organs)
            if not has_detail:
                add_issue(issues, spell_name, "MED", "summon_details_missing", "Summon sans entity/stat/CR/options.")
        if vein.role == "transform":
            has_detail = any(organ.kind in {"entity", "stat", "cr", "hp", "options"} for organ in vein.organs)
            if not has_detail:
                add_issue(issues, spell_name, "MED", "transform_details_missing", "Transform sans forme/stat/hp/options.")

    if has_trigger_or_repeat_text(spell):
        has_timing = (
            graph_has_kind(graph, "trigger")
            or graph_has_kind(graph, "repeat")
            or any(
                organ.kind == "duration" and organ.value in {"6sec", "6time"}
                for vein in graph.veins
                for organ in vein.organs
            )
            or any(artery.operator == "repeat" for artery in graph.arteries)
        )
        if not has_timing:
            add_issue(issues, spell_name, "MED", "trigger_or_repeat_missing", "Timing/trigger/repetition dans le texte, pas encode dans le graphe.")

    return graph, issues


def status_from_issues(issues: list[dict]) -> str:
    severities = {issue["severity"] for issue in issues}
    if "CRIT" in severities:
        return "BROKEN"
    if "HIGH" in severities:
        return "INCOMPLETE"
    if "MED" in severities:
        return "PARTIAL"
    if "LOW" in severities:
        return "LOW_DETAIL"
    return "OK_CORE"


def main() -> None:
    df = pd.read_csv(CSV_PATH, sep=";", engine="python", encoding="utf-8-sig")
    foundry_by_name = load_foundry()
    issue_rows: list[dict] = []
    by_spell_rows: list[dict] = []

    for _, row in df.iterrows():
        spell = row.to_dict()
        spell_name = clean(spell.get("spell_name"))
        foundry_spell = foundry_by_name.get(norm(spell_name))
        _graph, issues = audit_spell(spell, foundry_spell)
        issue_rows.extend(issues)
        counts = Counter(issue["severity"] for issue in issues)
        by_spell_rows.append(
            {
                "spell_name": spell_name,
                "status": status_from_issues(issues),
                "crit": counts.get("CRIT", 0),
                "high": counts.get("HIGH", 0),
                "med": counts.get("MED", 0),
                "low": counts.get("LOW", 0),
                "issue_count": len(issues),
                "categories": ", ".join(sorted({issue["category"] for issue in issues})),
            }
        )

    severity_rank = {"CRIT": 0, "HIGH": 1, "MED": 2, "LOW": 3, "INFO": 4}
    status_rank = {"BROKEN": 0, "INCOMPLETE": 1, "PARTIAL": 2, "LOW_DETAIL": 3, "OK_CORE": 4}
    issue_rows.sort(key=lambda item: (severity_rank.get(item["severity"], 9), item["category"], item["spell_name"]))
    by_spell_rows.sort(key=lambda item: (status_rank.get(item["status"], 9), -int(item["issue_count"]), item["spell_name"]))

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["spell_name", "severity", "category", "detail"], delimiter=";")
        writer.writeheader()
        writer.writerows(issue_rows)
    with BY_SPELL_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["spell_name", "status", "crit", "high", "med", "low", "issue_count", "categories"],
            delimiter=";",
        )
        writer.writeheader()
        writer.writerows(by_spell_rows)

    status_counts = Counter(row["status"] for row in by_spell_rows)
    category_counts: dict[tuple[str, str], int] = defaultdict(int)
    for issue in issue_rows:
        category_counts[(issue["severity"], issue["category"])] += 1

    lines = [
        f"spells={len(df)}",
        f"issues={len(issue_rows)}",
        "",
        "status_counts:",
    ]
    for status in ["BROKEN", "INCOMPLETE", "PARTIAL", "LOW_DETAIL", "OK_CORE"]:
        lines.append(f"{status};{status_counts.get(status, 0)}")
    lines.extend(["", "category_counts:"])
    for (severity, category), count in sorted(category_counts.items(), key=lambda item: (severity_rank.get(item[0][0], 9), item[0][1])):
        lines.append(f"{severity};{category};{count}")
    lines.extend(["", "worst_spells:"])
    for row in by_spell_rows[:80]:
        lines.append(
            f"{row['status']};{row['spell_name']};high={row['high']};med={row['med']};low={row['low']};{row['categories']}"
        )
    lines.extend(["", "top_issues:"])
    for issue in issue_rows[:100]:
        lines.append(f"{issue['severity']};{issue['category']};{issue['spell_name']};{issue['detail']}")

    SUMMARY_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(SUMMARY_PATH)
    print(REPORT_PATH)
    print(BY_SPELL_PATH)
    print("\n".join(lines[:90]))


if __name__ == "__main__":
    main()

from __future__ import annotations

import csv
import pathlib
import re
from typing import Any

import pandas as pd

import spell_logic_graph as logic


CSV_PATH = pathlib.Path("spells_with_descriptions.csv")
if not CSV_PATH.exists():
    CSV_PATH = pathlib.Path("data/spells_srd.csv")  # free SRD 5.1 spells
REPORT_PATH = pathlib.Path("external_data/spell_causal_dependencies_report.csv")
SUMMARY_PATH = pathlib.Path("external_data/spell_causal_dependencies_summary.txt")


def clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value if value is not None else "").strip())


def graph_values(graph: logic.SpellLogicGraph) -> list[str]:
    return [str(organ.value).casefold() for vein in graph.veins for organ in vein.organs]


def has_value(graph: logic.SpellLogicGraph, *tokens: str) -> bool:
    values = graph_values(graph)
    return any(any(token.casefold() in value for token in tokens) for value in values)


def parent_chain(graph: logic.SpellLogicGraph, vein_id: str) -> list[str]:
    by_id = {vein.id: vein for vein in graph.veins}
    chain: list[str] = []
    seen: set[str] = set()
    current = by_id.get(vein_id)
    while current and current.parent_id and current.parent_id not in seen:
        chain.append(current.parent_id)
        seen.add(current.parent_id)
        current = by_id.get(current.parent_id)
    return chain


def dependency_roles(graph: logic.SpellLogicGraph, vein_id: str) -> set[str]:
    by_id = {vein.id: vein for vein in graph.veins}
    incoming: dict[str, set[str]] = {}
    for vein in graph.veins:
        if vein.parent_id:
            incoming.setdefault(vein.id, set()).add(vein.parent_id)
    for artery in graph.arteries:
        incoming.setdefault(artery.target, set()).add(artery.source)
    roles: set[str] = set()
    pending = list(incoming.get(vein_id, ()))
    seen: set[str] = set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        vein = by_id.get(current)
        if vein:
            roles.add(vein.role)
        pending.extend(incoming.get(current, ()))
    return roles


def damage_event_veins(
    graph: logic.SpellLogicGraph,
    organs: tuple[logic.OrganSpec, ...],
) -> list[logic.VeinSpec]:
    amount = next((organ.value.casefold() for organ in organs if organ.kind == "damage"), "")
    damage_type = next((organ.value.casefold() for organ in organs if organ.kind == "type"), "")
    matches: list[logic.VeinSpec] = []
    for vein in graph.veins:
        if vein.role != "damage":
            continue
        values = {(organ.kind, organ.value.casefold()) for organ in vein.organs}
        if amount and ("damage", amount) not in values:
            continue
        if damage_type and ("type", damage_type) not in values:
            continue
        matches.append(vein)
    return matches


def has_specific_timing(vein: logic.VeinSpec) -> bool:
    return any(
        organ.kind in {"trigger", "repeat"} and organ.value.casefold() not in {"", "trg", "6time"}
        for organ in vein.organs
    )


def preceding_body_attack(graph: logic.SpellLogicGraph, vein_id: str) -> bool:
    for vein in graph.veins:
        if vein.id == vein_id:
            return False
        if vein.parent_id is None and vein.role in {"attack", "body_marker", "target", "target_area"}:
            return any(
                organ.kind == "attack"
                and (
                    vein.role in {"body_marker", "target", "target_area"}
                    and organ.value.casefold() in {"ranged", "melee", "rangedmelee", "atk"}
                    or "=ok" in organ.value.casefold()
                )
                for organ in vein.organs
            )
    return False


def triggered_damage_clauses(text: str) -> list[tuple[str, str, str]]:
    damage_types = "acid|bludgeoning|cold|fire|force|lightning|necrotic|piercing|poison|psychic|radiant|slashing|thunder"
    clauses: list[tuple[str, str, str]] = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", logic._normalise_text_dice(text)):
        low = sentence.casefold()
        if not re.search(r"\b(?:enters?|moves?\s+(?:into|within|through)|starts?\s+(?:its|their)\s+turn|ends?\s+(?:its|their)\s+turn)\b", low):
            continue
        for match in re.finditer(rf"\b(\d+d\d+)\s+({damage_types})\s+damage\b", low):
            trigger = "enter" if re.search(r"\benters?\b", low) else "start" if re.search(r"\bstarts?\s+(?:its|their)\s+turn\b", low) else "end" if re.search(r"\bends?\s+(?:its|their)\s+turn\b", low) else "move"
            clauses.append((trigger, match.group(1), match.group(2)))
    return list(dict.fromkeys(clauses))


def issue(rows: list[dict[str, str]], spell: str, category: str, detail: str) -> None:
    rows.append({"severity": "HIGH", "category": category, "spell": spell, "detail": detail})


def audit() -> list[dict[str, str]]:
    df = pd.read_csv(CSV_PATH, sep=";", engine="python", encoding="utf-8-sig")
    rows: list[dict[str, str]] = []
    for _, raw in df.iterrows():
        spell = raw.to_dict()
        name = clean(spell.get("spell_name"))
        text = logic._description_before_scaling(spell)
        low = logic._normalise_text_dice(text).casefold()
        graph = logic.build_logic_graph(spell)
        damage_veins = [vein for vein in graph.veins if vein.role == "damage"]

        incoming_retaliation = re.search(r"\bhits?\s+you\s+with\s+a\s+melee\s+attack\b", low)
        if incoming_retaliation:
            if not damage_veins or not any("trigger" in dependency_roles(graph, vein.id) for vein in damage_veins):
                issue(rows, name, "retaliation_dependency", "Les degats de riposte ne dependent pas d'un trigger entrant.")

        future_hit = logic._is_next_hit_enhancement(spell) or logic._is_continuous_hit_enhancement(spell)
        if future_hit and damage_veins:
            if not any(any("trigger" in parent for parent in parent_chain(graph, vein.id)) for vein in damage_veins):
                issue(rows, name, "hit_damage_dependency", "Les degats d'attaque bonus ne dependent pas d'un hit trigger.")

        derived_heal = re.search(
            r"\b(?:re\s*gain|regains?)\b[^.]{0,45}\bhit\s+points\s+equal\s+to\s+(half|twice)\b[^.]{0,100}\bdamage\b",
            low,
        )
        if derived_heal:
            heal_veins = [vein for vein in graph.veins if vein.role == "heal"]
            ratio = derived_heal.group(1)
            expected_formula = "d/2" if ratio == "half" else "2d"
            has_formula = any(
                expected_formula in organ.value.casefold()
                for vein in heal_veins
                for organ in vein.organs
                if organ.kind in {"heal", "hp", "life"}
            )
            has_damage_parent = any("damage" in dependency_roles(graph, vein.id) for vein in heal_veins)
            if not heal_veins or not has_formula or not has_damage_parent:
                issue(rows, name, "damage_derived_heal", f"Soin {ratio} des degats absent ou non relie aux degats.")

        if re.search(r"\btotal\s+accumulated\s+damage\b", low):
            formula_blob = " ".join(graph_values(graph))
            if not all(token in formula_blob for token in ("12d6", "+1d6", "time=0", "6timecercle")):
                issue(rows, name, "accumulated_damage_formula", "Base, increment ou cadence de l'accumulateur absent.")

        if re.search(r"\bforce\s+damage\s+equal\s+to\s+twice\s+the\s+number\s+of\s+feet\b", low):
            if not damage_veins or not any(
                "movement" in dependency_roles(graph, vein.id) or "trigger" in dependency_roles(graph, vein.id)
                for vein in damage_veins
            ) or not has_value(graph, "2dft"):
                issue(rows, name, "movement_derived_damage", "Degats 2 x distance de deplacement absents ou non relies au shunt.")

        triggered_bonus_heal = re.search(
            r"\bwhenever\b[^.]{0,100}\bregains?\s+hit\s+points\b[^.]{0,100}\badditional\s+hit\s+points\b",
            low,
        )
        if triggered_bonus_heal:
            heal_veins = [vein for vein in graph.veins if vein.role == "heal"]
            if not heal_veins or not any("trigger" in dependency_roles(graph, vein.id) for vein in heal_veins):
                issue(rows, name, "triggered_bonus_heal", "Soin additionnel sans trigger de soin entrant.")

        if logic._is_hit_point_pool_spell(spell):
            if damage_veins or not has_value(graph, "pool+"):
                issue(rows, name, "hp_pool_as_damage", "Le pool de points de vie est encore represente comme damage.")

        break_on_damage = re.search(
            r"\b(?:spell|effect)\s+ends?[^.]{0,90}\b(?:takes?|take)\s+(?:any\s+)?damage\b|"
            r"\bif\s+(?:it|the\s+target|you|the\s+sleeper)\b[^.]{0,50}\btakes?\s+(?:any\s+)?damage\b[^.]{0,100}\b(?:spell|effect)\s+ends?\b",
            low,
        )
        if break_on_damage and not has_value(graph, "d+removee", "d+act:wake"):
            issue(rows, name, "damage_end_dependency", "La fin sur degats n'est pas reliee a la condition/duree.")

        clauses = triggered_damage_clauses(text)
        expected_triggers = {trigger for trigger, _amount, _type in clauses}
        for trigger in expected_triggers:
            token = "mv" if trigger == "move" else "time=0" if trigger == "end" else trigger
            if not has_value(graph, token) and not (trigger == "start" and has_value(graph, "6timecercle")):
                issue(rows, name, "timed_damage_trigger", f"Trigger {trigger} absent des degats/sauvegarde.")
        distinct_damage = {(amount, damage_type) for _trigger, amount, damage_type in clauses}
        if len(distinct_damage) > 1 and len(damage_veins) < len(distinct_damage):
            issue(rows, name, "merged_conditional_damage", f"{len(distinct_damage)} degats conditionnels distincts pour {len(damage_veins)} vein damage: {clauses}")

        all_damage_events = logic._damage_clause_events(spell)
        if len(all_damage_events) > 1 and len(damage_veins) < len(all_damage_events):
            issue(rows, name, "merged_damage_events", f"{len(all_damage_events)} phrases de degats pour {len(damage_veins)} vein damage.")

        for clause, organs in all_damage_events:
            clause_low = clause.casefold()
            candidates = damage_event_veins(graph, organs)
            if not candidates:
                continue
            if re.search(r"\bsaving\s+throw\b|\bfailed\s+save\b|\bsuccessful\s+save\b", clause_low):
                damage_pos = clause_low.find("damage")
                save_positions = [pos for pos in (clause_low.find("saving throw"), clause_low.find("save")) if pos >= 0]
                if save_positions and damage_pos >= 0 and damage_pos < min(save_positions):
                    continue
                if not any("save" in dependency_roles(graph, vein.id) for vein in candidates):
                    issue(rows, name, "save_damage_dependency", f"Degats de save sans dependance save: {clause[:120]}")
                continue
            conditional = re.search(
                r"\bon\s+a\s+hit\b|\bcritical\s+hit\b|\bwhen\b|\bwhenever\b|\bif\b|"
                r"\benters?\b|\bstarts?\s+(?:its|their)\s+turn\b|\bends?\s+(?:its|their)\s+turn\b|"
                r"\bon\s+each\s+of\s+your\s+turns\b|\buse\s+(?:your|a)\s+(?:action|bonus\s+action)\b",
                clause_low,
            )
            if conditional:
                accepted = {"trigger", "save", "attack", "condition", "status", "choice"}
                if not any(
                    dependency_roles(graph, vein.id) & accepted
                    or has_specific_timing(vein)
                    or preceding_body_attack(graph, vein.id)
                    for vein in candidates
                ):
                    issue(rows, name, "conditional_damage_dependency", f"Degats conditionnels sans branche causale: {clause[:120]}")

        if logic._damage_then_save(spell):
            damage_ids = {vein.id for vein in damage_veins}
            if any(artery.source == "save" and artery.target in damage_ids for artery in graph.arteries):
                issue(rows, name, "damage_save_inversion", "Les degats precedant la save dependent encore de la save.")
    return rows


def main() -> None:
    rows = audit()
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["severity", "category", "spell", "detail"], delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["category"]] = counts.get(row["category"], 0) + 1
    lines = [f"issues={len(rows)}", "", "counts:"]
    lines.extend(f"{category};{count}" for category, count in sorted(counts.items()))
    if not counts:
        lines.append("<none>")
    SUMMARY_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(SUMMARY_PATH)
    print(SUMMARY_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()

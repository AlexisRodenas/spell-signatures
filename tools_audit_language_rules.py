from __future__ import annotations

import os

import csv
import pathlib
import re
from typing import Any

import pandas as pd

import spell_logic_graph as logic
from signatures_wizard_V6 import _split_numeric_logic_tokens


CSV_PATH = "spells_with_descriptions.csv"
if not os.path.exists(CSV_PATH):
    CSV_PATH = "data/spells_srd.csv"  # free SRD 5.1 spells
REPORT_PATH = pathlib.Path("external_data/spell_language_rules_report.csv")
SUMMARY_PATH = pathlib.Path("external_data/spell_language_rules_summary.txt")

ROLE_ORDER = {
    "requirement": -3,
    "body_marker": -2,
    "attack": -1,
    "target": 0,
    "target_area": 0,
    "molecule": 1,
    "save": 1,
    "check": 2,
    "choice": 2,
    "damage": 3,
    "effect": 3,
    "heal": 3,
    "protect": 3,
    "movement": 3,
    "summon": 3,
    "transform": 3,
    "condition": 4,
    "status": 4,
    "duration": 5,
}


def _clean(value: Any) -> str:
    text = str(value if value is not None else "").strip()
    if text.casefold() in {"", "none", "nan", "null", "n/a", "-"}:
        return ""
    return re.sub(r"\s+", " ", text)


def _name_column(df: pd.DataFrame) -> str:
    return "spell_name" if "spell_name" in df.columns else "name"


def _number_values_from_tokens(tokens: list[tuple] | None) -> list[str]:
    if not tokens:
        return []
    values: list[str] = []
    for token in tokens:
        kind = token[0]
        if kind in {"number", "number_unit", "number_quantifier", "number_quantifier_unit"}:
            values.append(str(token[1]))
        elif kind == "number_chain":
            values.extend(str(chunk) for chunk in token[1])
        elif kind == "symbol_compare_number_symbol":
            values.append(str(token[3]))
        elif kind == "formula_chain":
            for item in token[1]:
                if item[0] == "number":
                    values.append(str(item[1]))
    return values


def audit() -> list[dict[str, str]]:
    df = pd.read_csv(CSV_PATH, sep=";", quotechar='"')
    name_col = _name_column(df)
    rows: list[dict[str, str]] = []

    for _, spell in df.iterrows():
        spell_dict = spell.to_dict()
        name = _clean(spell_dict.get(name_col, ""))
        graph = logic.build_logic_graph(spell_dict)
        vein_ids = {vein.id for vein in graph.veins}

        graph_veins = list(graph.veins)

        def has_ranged_distance(candidate) -> bool:
            return bool(
                candidate
                and candidate.role in {"target", "target_area"}
                and any(
                    organ.kind in {"range", "vision", "distance", "area"}
                    and (
                        re.search(r"\d+ft", organ.value, re.IGNORECASE)
                        or organ.value.casefold() == "wpnrange"
                    )
                    for organ in candidate.organs
                )
            )

        for vein_index, vein in enumerate(graph_veins):
            if vein.role == "attack":
                rows.append({
                    "severity": "HIGH",
                    "category": "attack_not_on_body",
                    "spell": name,
                    "vein": vein.id,
                    "detail": "spell attack mode must be a Body organ",
                })
            if vein.role == "body_marker":
                for organ in vein.organs:
                    if organ.kind == "attack" and organ.value.casefold() not in {"ranged", "melee", "rangedmelee", "atk"}:
                        rows.append({
                            "severity": "HIGH",
                            "category": "noncanonical_body_attack",
                            "spell": name,
                            "vein": vein.id,
                            "detail": organ.value,
                        })
            has_formula_operator = any(
                organ.value.strip() in {"+", "-", "=", "<", ">", "<=", ">="}
                for organ in vein.organs
            )
            if vein.parent_id and vein.parent_id not in vein_ids:
                rows.append({
                    "severity": "HIGH",
                    "category": "missing_parent_vein",
                    "spell": name,
                    "vein": vein.id,
                    "detail": f"parent={vein.parent_id}",
                })
            if vein.parent_id == vein.id:
                rows.append({
                    "severity": "HIGH",
                    "category": "self_parent_vein",
                    "spell": name,
                    "vein": vein.id,
                    "detail": f"parent={vein.parent_id}",
                })
            seen: set[tuple[str, str, bool, str]] = set()
            for organ_index, organ in enumerate(vein.organs):
                key = (
                    organ.kind.casefold(),
                    organ.value.casefold(),
                    bool(organ.skin),
                    organ.parent.casefold(),
                )
                if key in seen:
                    rows.append({
                        "severity": "MED",
                        "category": "duplicate_organ",
                        "spell": name,
                        "vein": vein.id,
                        "detail": f"{organ.kind}={organ.value}",
                    })
                seen.add(key)

                if organ.value.casefold() in {"removecarry", "notcarry"}:
                    rows.append({
                        "severity": "HIGH",
                        "category": "external_default_in_graph",
                        "spell": name,
                        "vein": vein.id,
                        "detail": organ.value,
                    })
                if organ.kind == "attack" and organ.value.casefold() == "ranged":
                    next_vein = next(
                        (
                            candidate for candidate in graph_veins[vein_index + 1:]
                            if candidate.role != "body_marker"
                        ),
                        None,
                    )
                    distance_is_attached = (
                        has_ranged_distance(vein)
                        or (vein.role == "body_marker" and has_ranged_distance(next_vein))
                    )
                    if not distance_is_attached:
                        rows.append({
                            "severity": "HIGH",
                            "category": "ranged_without_attached_distance",
                            "spell": name,
                            "vein": vein.id,
                            "detail": organ.value,
                        })

                value = organ.value.casefold()
                if organ.kind == "tag":
                    rows.append({
                        "severity": "MED",
                        "category": "redundant_effect_tag",
                        "spell": name,
                        "vein": vein.id,
                        "detail": organ.value,
                    })
                if organ.kind in {"hp", "life", "armor", "temp_hp"} and value in {"hp", "life", "ac", "tlife"}:
                    rows.append({
                        "severity": "MED",
                        "category": "redundant_role_marker",
                        "spell": name,
                        "vein": vein.id,
                        "detail": f"{organ.kind}={organ.value}",
                    })
                if vein.role == "heal" and organ.kind == "heal" and value.startswith("life+"):
                    rows.append({
                        "severity": "MED",
                        "category": "redundant_role_marker",
                        "spell": name,
                        "vein": vein.id,
                        "detail": organ.value,
                    })
                if organ.kind in {"roll_mod", "roll_rule"} and ("adv" in value or "dis" in value):
                    if not value.startswith(("adv", "invadv")) or ":" in value or "+" in value:
                        rows.append({
                            "severity": "HIGH",
                            "category": "noncanonical_roll_modifier",
                            "spell": name,
                            "vein": vein.id,
                            "detail": organ.value,
                        })
                    elif value not in {"adv", "invadv"}:
                        tokens = _split_numeric_logic_tokens(organ.value)
                        if tokens and tokens[0][0] == "symbol_unit":
                            atoms = [tokens[0][1], tokens[0][2]]
                        elif tokens and tokens[0][0] == "formula_chain":
                            atoms = [item[1] for item in tokens[0][1] if item[0] == "symbol"]
                        else:
                            atoms = []
                        valid_prefix = (
                            atoms[:1] == ["ADV"]
                            or atoms[:2] == ["INV", "ADV"]
                        )
                        if len(atoms) < 2 or not valid_prefix:
                            rows.append({
                                "severity": "HIGH",
                                "category": "roll_modifier_not_composed",
                                "spell": name,
                                "vein": vein.id,
                                "detail": f"{organ.value} -> {tokens}",
                            })
                legacy_match = re.match(
                    r"^(?:ALL|BLD|DFN|END|VUL|EXT|ENMY|NOMAG|NOTCARRY|UNW)(?=$|[+:|])",
                    organ.value,
                    re.IGNORECASE,
                )
                legacy_all = re.match(r"^ALL(?:LANG|F(?:$|[+:|]))", organ.value, re.IGNORECASE)
                if legacy_match or legacy_all or (organ.kind == "condition" and organ.value == "INV"):
                    rows.append({
                        "severity": "HIGH",
                        "category": "derived_symbol_not_composed",
                        "spell": name,
                        "vein": vein.id,
                        "detail": organ.value,
                    })
                if organ.kind == "target" and vein.role in logic._TARGETED_EFFECT_ROLES:
                    rows.append({
                        "severity": "HIGH",
                        "category": "target_inside_effect",
                        "spell": name,
                        "vein": vein.id,
                        "detail": organ.value,
                    })
                if organ.kind in {"count", "target"} and re.match(r"^(?:up\d|any$)", value):
                    rows.append({
                        "severity": "HIGH",
                        "category": "noncanonical_target_count",
                        "spell": name,
                        "vein": vein.id,
                        "detail": organ.value,
                    })
                if organ.kind in {"count", "target"} and re.match(r"^00(?:[a-z]+)?$", value):
                    tokens = _split_numeric_logic_tokens(organ.value)
                    items = tokens[0][1] if tokens and tokens[0][0] == "formula_chain" else ()
                    if len(items) < 2 or items[0] != ("number", "0") or items[1] != ("number", "0"):
                        rows.append({
                            "severity": "HIGH",
                            "category": "bad_infinite_target_count",
                            "spell": name,
                            "vein": vein.id,
                            "detail": f"{organ.value} -> {tokens}",
                        })
                role_symbol = logic.ROLE_SYMBOLS.get(vein.role, "").casefold()
                if organ.kind == "symbol" and role_symbol and value == role_symbol:
                    rows.append({
                        "severity": "MED",
                        "category": "redundant_role_symbol",
                        "spell": name,
                        "vein": vein.id,
                        "detail": organ.value,
                    })
                if value in {"ft", "time", "sec", "gp", "lb", "lvl", "sv", "chk", "lang", "stat"} or (
                    value in {"ac", "life", "tlife"} and not has_formula_operator
                ):
                    rows.append({
                        "severity": "HIGH",
                        "category": "unit_without_value",
                        "spell": name,
                        "vein": vein.id,
                        "detail": f"{organ.kind}={organ.value}",
                    })
                if value.endswith("=") or value.startswith("="):
                    rows.append({
                        "severity": "HIGH",
                        "category": "equals_without_value",
                        "spell": name,
                        "vein": vein.id,
                        "detail": f"{organ.kind}={organ.value}",
                    })
                if organ.kind in {"temp_life", "pool"} and "=" in value:
                    rows.append({
                        "severity": "MED",
                        "category": "creation_uses_equals",
                        "spell": name,
                        "vein": vein.id,
                        "detail": f"{organ.kind}={organ.value}",
                    })
                if organ.kind == "duration" and not (
                    re.fullmatch(r"\d+(?:sec|time)", value)
                    or re.fullmatch(r"\d+d\d+x\d+time", value)
                    or value in {"spec", "disp"}
                ):
                    rows.append({
                        "severity": "MED",
                        "category": "bad_duration_unit",
                        "spell": name,
                        "vein": vein.id,
                        "detail": organ.value,
                    })

                if organ.kind == "range" and not (
                    re.fullmatch(r"\d+ft", value)
                    or re.fullmatch(r"vis\d+ft", value)
                    or re.fullmatch(r"vision\d+ft", value)
                    or value in {"self", "touch", "sight", "unlim"}
                ):
                    rows.append({
                        "severity": "MED",
                        "category": "bad_distance_unit",
                        "spell": name,
                        "vein": vein.id,
                        "detail": f"range={organ.value}",
                    })

                if organ.kind == "area" and not re.fullmatch(r"[a-z]{1,5}\d+ft", value):
                    rows.append({
                        "severity": "MED",
                        "category": "bad_distance_unit",
                        "spell": name,
                        "vein": vein.id,
                        "detail": f"area={organ.value}",
                    })
                if organ.kind == "area" and re.fullmatch(r"[a-z]{1,5}\d+ft", value):
                    tokens = _split_numeric_logic_tokens(organ.value)
                    items = tokens[0][1] if tokens and tokens[0][0] == "formula_chain" else ()
                    if not (
                        len(items) >= 3
                        and any(item[0] == "symbol" for item in items[:-2])
                        and items[-2][0] == "number"
                        and items[-1] == ("symbol", "ft")
                    ):
                        rows.append({
                            "severity": "HIGH",
                            "category": "bad_nested_unit_chain",
                            "spell": name,
                            "vein": vein.id,
                            "detail": f"{organ.value} must resolve as shape + number + ft",
                        })

                for number_value in _number_values_from_tokens(
                    _split_numeric_logic_tokens(organ.value)
                ):
                    if len(number_value) > 4:
                        rows.append({
                            "severity": "MED",
                            "category": "number_not_chunked",
                            "spell": name,
                            "vein": vein.id,
                            "detail": f"{organ.value} produced {number_value}",
                        })

            count_positions = [index for index, organ in enumerate(vein.organs) if organ.kind == "count"]
            target_positions = [index for index, organ in enumerate(vein.organs) if organ.kind == "target"]
            target_values = {
                organ.value.upper() for organ in vein.organs
                if organ.kind == "target"
            }
            if {"CRE", "OBJ"} <= target_values:
                rows.append({
                    "severity": "MED",
                    "category": "redundant_default_target_types",
                    "spell": name,
                    "vein": vein.id,
                    "detail": "CRE + OBJ is the implicit target domain",
                })
            if count_positions and target_positions and max(count_positions) > min(target_positions):
                rows.append({
                    "severity": "HIGH",
                    "category": "target_count_after_target",
                    "spell": name,
                    "vein": vein.id,
                    "detail": "count must be read before target",
                })

        description = _clean(spell_dict.get("description", "")).casefold()
        has_fire_damage = any(
            vein.role == "damage"
            and any(organ.kind == "type" and organ.value.casefold() == "fire" for organ in vein.organs)
            for vein in graph.veins
        )
        if has_fire_damage and any(
            vein.role != "status"
            and organ.kind == "ignite"
            and organ.value.casefold() in {"ign", "ignite", "1ign"}
            for vein in graph.veins
            for organ in vein.organs
        ):
            rows.append({
                "severity": "MED",
                "category": "redundant_external_default",
                "spell": name,
                "vein": "",
                "detail": "fire already implies IGN",
            })

        for vein in graph.veins:
            if vein.role != "damage":
                continue
            damage_organs = [organ for organ in vein.organs if organ.kind == "damage"]
            type_organs = [organ for organ in vein.organs if organ.kind == "type"]
            if len(type_organs) <= 1:
                continue
            damage_parents = {organ.parent for organ in damage_organs if organ.parent}
            type_parents = {organ.parent for organ in type_organs if organ.parent}
            choice_amounts = [
                organ for organ in damage_organs
                if organ.parent == "damage_type_choice"
            ]
            is_type_choice = (
                len(choice_amounts) == 1
                and all(organ.parent == "damage_type_choice" for organ in type_organs)
                and all(
                    organ is choice_amounts[0] or organ.value.startswith(("+", "-"))
                    for organ in damage_organs
                )
            )
            if not is_type_choice and (
                len(damage_organs) != len(type_organs)
                or damage_parents != type_parents
            ):
                rows.append({
                    "severity": "HIGH",
                    "category": "unpaired_damage_type",
                    "spell": name,
                    "vein": vein.id,
                    "detail": f"damage={len(damage_organs)} type={len(type_organs)}",
                })

        if "any number of" in description and not any(
            organ.kind in {"count", "target"} and organ.value.startswith("00")
            for vein in graph.veins
            for organ in vein.organs
        ):
            rows.append({
                "severity": "HIGH",
                "category": "missing_infinite_target_count",
                "spell": name,
                "vein": "",
                "detail": "any number must be Number(0) + Number(0)",
            })

        body_order_veins = [
            vein for vein in graph.veins
            if not vein.parent_id and vein.role != "body_marker"
        ]

        def body_role_order(vein) -> float:
            if vein.role == "body_marker":
                if any(organ.kind == "attack" for organ in vein.organs):
                    return ROLE_ORDER["body_marker"]
                if any(organ.kind == "count" for organ in vein.organs):
                    return ROLE_ORDER["body_marker"] - 1.0
                return 1.0
            return float(ROLE_ORDER.get(vein.role, 99))

        order = [body_role_order(vein) for vein in body_order_veins]
        if order != sorted(order) and not logic._damage_then_save(spell_dict):
            rows.append({
                "severity": "MED",
                "category": "bad_role_order",
                "spell": name,
                "vein": "",
                "detail": " > ".join(vein.role for vein in body_order_veins),
            })
        body_positions = {vein.id: index for index, vein in enumerate(body_order_veins)}
        for artery in graph.arteries:
            if artery.source not in body_positions or artery.target not in body_positions:
                continue
            if body_positions[artery.source] < body_positions[artery.target]:
                continue
            rows.append({
                "severity": "HIGH",
                "category": "backward_body_artery",
                "spell": name,
                "vein": artery.target,
                "detail": f"{artery.source} --{artery.operator}--> {artery.target}",
            })

    return rows


def main() -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    rows = audit()
    with REPORT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["severity", "category", "spell", "vein", "detail"],
            delimiter=";",
        )
        writer.writeheader()
        writer.writerows(rows)

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["category"]] = counts.get(row["category"], 0) + 1

    lines = [
        str(REPORT_PATH),
        f"issues={len(rows)}",
        "",
        "counts:",
    ]
    if counts:
        lines.extend(f"{category};{count}" for category, count in sorted(counts.items()))
    else:
        lines.append("<none>")
    SUMMARY_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(SUMMARY_PATH)
    print("\n".join(lines))


if __name__ == "__main__":
    main()

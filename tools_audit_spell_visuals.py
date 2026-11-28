# -*- coding: utf-8 -*-
from __future__ import annotations

import os

import csv
import json
import math
import pathlib
import re
from typing import Any

import pandas as pd

import signatures_wizard_V6 as wiz
import spell_logic_graph as logic


CSV_PATH = "spells_with_descriptions.csv"
if not os.path.exists(CSV_PATH):
    CSV_PATH = "data/spells_srd.csv"  # free SRD 5.1 spells
FOUNDRY_PATH = "external_data/foundry_dnd5e_spells_parsed.json"
REPORT_PATH = pathlib.Path("external_data/spell_visual_audit_report.csv")
SUMMARY_PATH = pathlib.Path("external_data/spell_visual_audit_summary.txt")


def norm(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()


def foundry_damage_parts(foundry_spell: dict | None) -> list[str]:
    if not foundry_spell:
        return []
    parts: list[str] = []
    for activity in foundry_spell.get("activities", []):
        for part in activity.get("damage_parts", []):
            number = str(part.get("number", "")).strip()
            denomination = str(part.get("denomination", "")).strip()
            if not number or not denomination:
                continue
            if number.lower() in {"null", "none"} or denomination.lower() in {"null", "none"}:
                continue
            types = ",".join(part.get("types", []))
            parts.append(f"{number}d{denomination}" + (f" {types}" if types else ""))
    return parts


def graph_damage_parts(graph: logic.SpellLogicGraph) -> list[str]:
    return [
        organ.value
        for vein in graph.veins
        for organ in vein.organs
        if organ.kind in {"damage", "damage_mod"}
        and (vein.role == "damage" or organ.kind == "damage_mod")
    ]


def graph_has_role(graph: logic.SpellLogicGraph, role: str) -> bool:
    return any(vein.role == role for vein in graph.veins)


TARGET_MARKERS = {"CRE", "OBJ", "PT", "SELF", "SPC", "CRP", "WPN", "TGT", "AREA", "PEB", "FAM"}


def organ_has_target_marker(organ: logic.OrganSpec) -> bool:
    if organ.kind == "target" or organ.kind in {"attack", "range", "vision", "area"}:
        return True
    value = str(organ.value)
    if organ.kind == "count" and re.search(r"(CRE|OBJ|PT|SPC|CRP|WPN|TGT|AREA|PEB|FAM)$", value):
        return True
    parts = [part.strip().upper() for part in re.split(r"x|[+\-/=<>]|\s+", value)]
    return any(part in TARGET_MARKERS for part in parts)


def graph_target_has_type(graph: logic.SpellLogicGraph) -> bool:
    target_vein_has_type = any(
        vein.role in {"target", "target_area"} and (
            not vein.organs
            or any(organ_has_target_marker(organ) for organ in vein.organs)
        )
        for vein in graph.veins
    )
    if target_vein_has_type:
        return True
    return any(organ_has_target_marker(organ) for vein in graph.veins for organ in vein.organs)


def graph_has_attack(graph: logic.SpellLogicGraph) -> bool:
    return any(organ.kind == "attack" for vein in graph.veins for organ in vein.organs)


def graph_save_values(graph: logic.SpellLogicGraph) -> list[str]:
    return [
        organ.value.casefold()
        for vein in graph.veins
        if vein.role == "save"
        for organ in vein.organs
        if organ.kind == "save"
    ]


def issue(rows: list[dict], spell_name: str, severity: str, category: str, detail: str) -> None:
    rows.append(
        {
            "spell_name": spell_name,
            "severity": severity,
            "category": category,
            "detail": detail,
        }
    )


def _segment_circle_distance(p1, p2, c) -> tuple[float, float]:
    vx = p2[0] - p1[0]
    vy = p2[1] - p1[1]
    wx = c[0] - p1[0]
    wy = c[1] - p1[1]
    denom = vx * vx + vy * vy
    if denom <= 1e-9:
        return math.hypot(c[0] - p1[0], c[1] - p1[1]), 0.0
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / denom))
    closest = (p1[0] + vx * t, p1[1] + vy * t)
    return math.hypot(c[0] - closest[0], c[1] - closest[1]), t


def _edge_to_edge(c1, r1, c2, r2):
    dx = c2[0] - c1[0]
    dy = c2[1] - c1[1]
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    return (c1[0] + ux * r1, c1[1] + uy * r1), (c2[0] - ux * r2, c2[1] - uy * r2)


def compute_layout(graph: logic.SpellLogicGraph, body_center=(0.0, 0.0), body_r=2.55):
    veins = list(graph.veins or [])
    arteries = list(graph.arteries or [])
    connected = {tuple(sorted((artery.source, artery.target))) for artery in arteries}
    relation_operator_by_pair = {
        tuple(sorted((artery.source, artery.target))): logic.OPERATOR_SYMBOLS.get(artery.operator, "?")
        for artery in arteries
    }
    vein_ids = {vein.id for vein in veins}

    def is_dependent(vein_spec):
        parent_id = getattr(vein_spec, "parent_id", None)
        return bool(parent_id and parent_id in vein_ids and parent_id != vein_spec.id)

    detached_veins = [vein for vein in veins if wiz._logic_vein_needs_detach(vein) and not is_dependent(vein)]
    detached_ids = {vein.id for vein in detached_veins}
    body_sequence = [vein for vein in veins if not is_dependent(vein)]
    body_veins = [vein for vein in body_sequence if vein.id not in detached_ids]
    dependent_veins = [vein for vein in veins if is_dependent(vein) and vein.id not in detached_ids]

    fallback_angles = [25, 315, 220, 145, 70, 350, 275, 200]
    if len(veins) <= 4:
        vein_r = body_r * 0.18
    elif len(veins) <= 6:
        vein_r = body_r * 0.145
    else:
        vein_r = body_r * 0.125
    dep_vein_r = vein_r * 0.82
    body_marker_r = vein_r * 0.68
    detached_base_r = max(vein_r * 1.48, body_r * 0.19)
    centers: dict[str, tuple[float, float]] = {}
    radii: dict[str, float] = {}
    body_ids: set[str] = set()
    body_angles: dict[str, float] = {}
    detached_angles: dict[str, float] = {}

    def clockwise_body_angle(index, count):
        if count <= 4:
            return math.radians(fallback_angles[index % len(fallback_angles)])
        step = 360.0 / max(1, count)
        return math.radians(25.0 - step * index)

    preferred_angles = [clockwise_body_angle(i, len(body_veins)) for i, _ in enumerate(body_veins)]
    body_relation_nerve_r = vein_r * 0.36
    body_min_sep = 2.0 * math.asin(
        min(
            0.85,
            ((vein_r * 2.0) + max(body_r * 0.08, body_relation_nerve_r * 2.35))
            / max(body_r * 2.0, 1e-6),
        )
    )
    eye_angle = math.pi / 2.0
    for _ in range(18):
        for i in range(len(preferred_angles)):
            eye_delta = wiz._signed_shortest_delta(eye_angle, preferred_angles[i])
            if abs(eye_delta) < body_min_sep:
                direction = 1.0 if eye_delta >= 0 else -1.0
                preferred_angles[i] = eye_angle + direction * body_min_sep
        for i in range(len(preferred_angles)):
            for j in range(i + 1, len(preferred_angles)):
                delta = wiz._signed_shortest_delta(preferred_angles[i], preferred_angles[j])
                if abs(delta) < body_min_sep:
                    push = (body_min_sep - abs(delta)) / 2.0
                    direction = 1.0 if delta >= 0 else -1.0
                    preferred_angles[i] -= direction * push
                    preferred_angles[j] += direction * push

    attached_angles = {
        vein_spec.id: theta
        for vein_spec, theta in zip(body_veins, preferred_angles)
    }

    for vein_spec in detached_veins:
        anchor = getattr(vein_spec, "anchor_deg", None)
        if anchor is not None:
            detached_angles[vein_spec.id] = math.radians(float(anchor))

    for vein_spec in body_veins:
        theta = attached_angles[vein_spec.id]
        base_r = body_marker_r if getattr(vein_spec, "role", "") == "body_marker" else vein_r
        current_r = wiz._logic_scaled_vein_radius(base_r, vein_spec, attached=True)
        centers[vein_spec.id] = wiz.place_vein_on_body(body_center, body_r, theta, current_r)
        radii[vein_spec.id] = current_r
        body_ids.add(vein_spec.id)
        body_angles[vein_spec.id] = theta

    def detached_radius(vein_spec):
        raw_count, token_count = wiz._logic_vein_visual_load(vein_spec)
        load = max(raw_count, token_count)
        load_scale = 1.58 + min(0.78, max(0, load - 6) * 0.095)
        fit_radius = (
            (body_r * 0.068)
            * max(1.0, load)
            / (math.pi * wiz.ORGAN_RING_FIT_RATIO)
        )
        return max(detached_base_r, vein_r * load_scale, fit_radius)

    def dependent_radius(vein_spec):
        raw_count, token_count = wiz._logic_vein_visual_load(vein_spec)
        load = max(raw_count, token_count)
        if load <= 5:
            return dep_vein_r
        load_scale = 1.25 + min(0.70, max(0, load - 5) * 0.09)
        fit_radius = (
            (body_r * 0.058)
            * max(1.0, load)
            / (math.pi * wiz.ORGAN_RING_FIT_RATIO)
        )
        return max(dep_vein_r, vein_r * load_scale, fit_radius)

    def place_detached_vein(vein_spec, theta, radius):
        occupied_centers = list(centers.values()) + [(body_center[0], body_center[1] + body_r)]
        occupied_radii = list(radii.values()) + [body_r * 0.12]
        angle_candidates = [theta]
        for deg in (12, 24, 36, 54, 72, 96, 128, 160):
            angle_candidates.extend((theta + math.radians(deg), theta - math.radians(deg)))

        gap = max(body_r * 0.12, radius * 0.30)
        base_dist = body_r + radius + gap
        for extra_step in range(9):
            dist = base_dist + radius * 0.58 * extra_step
            for candidate_angle in angle_candidates:
                candidate = (body_center[0] + math.cos(candidate_angle) * dist, body_center[1] + math.sin(candidate_angle) * dist)
                if not wiz._circles_collide(candidate, radius, occupied_centers, occupied_radii, margin=body_r * 0.045):
                    return candidate, candidate_angle

        dist = base_dist + radius * 5.2
        return (body_center[0] + math.cos(theta) * dist, body_center[1] + math.sin(theta) * dist), theta

    detached_fallback_count = max(1, len(body_sequence) + len(detached_veins))
    for index, vein_spec in enumerate(detached_veins):
        theta = detached_angles.get(vein_spec.id)
        if theta is None:
            parent_id = getattr(vein_spec, "parent_id", None)
            if parent_id in centers:
                parent_center = centers[parent_id]
                theta = math.atan2(parent_center[1] - body_center[1], parent_center[0] - body_center[0])
            else:
                theta = clockwise_body_angle(index, detached_fallback_count)
        radius = detached_radius(vein_spec)
        centers[vein_spec.id], theta = place_detached_vein(vein_spec, theta, radius)
        radii[vein_spec.id] = radius
        detached_angles[vein_spec.id] = theta

    dependent_groups: dict[str | None, list] = {}
    for vein_spec in dependent_veins:
        dependent_groups.setdefault(getattr(vein_spec, "parent_id", None), []).append(vein_spec)

    dependency_segments = []
    for parent_id, group in dependent_groups.items():
        if parent_id not in centers:
            continue
        parent_center = centers[parent_id]
        parent_r = radii[parent_id]
        base_angle = math.atan2(parent_center[1] - body_center[1], parent_center[0] - body_center[0])
        occupied_centers = list(centers.values()) + [(body_center[0], body_center[1] + body_r)]
        occupied_radii = list(radii.values()) + [body_r * 0.12]
        for j, vein_spec in enumerate(group):
            current_dep_r = dependent_radius(vein_spec)
            preferred_offset = math.radians((j - (len(group) - 1) / 2.0) * 46.0)
            offset_candidates = [preferred_offset]
            for deg in (18, 36, 54, 72, 96, 128, 160):
                offset_candidates.extend((preferred_offset + math.radians(deg), preferred_offset - math.radians(deg)))
            center = None
            relation_symbol = relation_operator_by_pair.get(tuple(sorted((str(parent_id), str(vein_spec.id)))), "")
            relation_nerve_r = max(parent_r, current_dep_r) * 0.46
            label_room = wiz._relation_operator_visual_length(relation_symbol, relation_nerve_r)
            gap = max(body_r * 0.12, relation_nerve_r * 3.1, label_room * 1.22)
            base_dist = parent_r + current_dep_r + gap
            for extra_step in range(7):
                dist = base_dist + current_dep_r * 0.62 * extra_step
                for offset in offset_candidates:
                    theta = base_angle + offset
                    candidate = (parent_center[0] + math.cos(theta) * dist, parent_center[1] + math.sin(theta) * dist)
                    if not wiz._circles_collide(
                        candidate,
                        current_dep_r,
                        occupied_centers,
                        occupied_radii,
                        margin=body_r * 0.035,
                    ) and wiz._dependency_path_is_clear(
                        parent_center,
                        parent_r,
                        candidate,
                        current_dep_r,
                        occupied_centers,
                        occupied_radii,
                    ) and wiz._dependency_path_avoids_core(
                        parent_center,
                        parent_r,
                        candidate,
                        current_dep_r,
                        body_center,
                        body_r / 1.70,
                    ) and wiz._circle_is_clear_of_segments(
                        candidate,
                        current_dep_r,
                        dependency_segments,
                    ):
                        center = candidate
                        break
                if center is not None:
                    break
            if center is None:
                theta = base_angle + preferred_offset
                dist = base_dist + current_dep_r * 4.5
                center = (parent_center[0] + math.cos(theta) * dist, parent_center[1] + math.sin(theta) * dist)
            centers[vein_spec.id] = center
            radii[vein_spec.id] = current_dep_r
            dependency_segments.append(
                wiz._edge_to_edge(parent_center, parent_r, center, current_dep_r)
            )
            occupied_centers.append(center)
            occupied_radii.append(current_dep_r)

    return {
        "veins": veins,
        "centers": centers,
        "radii": radii,
        "body_ids": body_ids,
        "body_angles": body_angles,
        "detached_ids": detached_ids,
        "detached_angles": detached_angles,
        "body_r": body_r,
        "body_center": body_center,
    }


def visual_token_count(vein) -> tuple[int, int]:
    raw_count = len(list(getattr(vein, "organs", ()) or []))
    top_level_count = len(
        wiz._logic_visual_tokens_for_vein(
            vein,
            organ_limit=wiz._logic_organ_limit(vein),
            token_limit=None,
        )
    )
    return raw_count, top_level_count


def add_geometry_issues(rows: list[dict], spell_name: str, graph: logic.SpellLogicGraph) -> None:
    layout = compute_layout(graph)
    centers = layout["centers"]
    radii = layout["radii"]
    body_ids = layout["body_ids"]
    body_angles = layout["body_angles"]
    detached_angles = layout["detached_angles"]
    body_center = layout["body_center"]
    body_r = layout["body_r"]
    core_r = body_r / 1.70
    parent_by_id = {vein.id: getattr(vein, "parent_id", None) for vein in layout["veins"]}

    all_ids = [vein.id for vein in layout["veins"] if vein.id in centers]
    for i, id1 in enumerate(all_ids):
        for id2 in all_ids[i + 1:]:
            dx = centers[id1][0] - centers[id2][0]
            dy = centers[id1][1] - centers[id2][1]
            dist = math.hypot(dx, dy)
            if dist < radii[id1] + radii[id2] + body_r * 0.02:
                issue(rows, spell_name, "HIGH", "visual_overlap", f"Veins {id1} et {id2} se touchent/se chevauchent.")

    rendered_ids = set(all_ids)
    connected_pairs = {
        tuple(sorted((artery.source, artery.target)))
        for artery in graph.arteries
    }
    for artery in graph.arteries:
        if artery.source not in rendered_ids or artery.target not in rendered_ids:
            issue(rows, spell_name, "HIGH", "visual_missing_artery", f"Artery {artery.source}->{artery.target} non rendue car une vein est tronquee/absente.")
            continue
        if artery.operator in {"branch", "choose"}:
            # Branches are routed by the renderer through connector points and,
            # when crowded, through an outer elbow.  Auditing them as direct
            # edge-to-edge segments reports false crossings on choice trees.
            continue

        route_angles = dict(body_angles)
        route_angles.update(detached_angles)
        for vein in layout["veins"]:
            if vein.id in centers and parent_by_id.get(vein.id):
                route_angles[vein.id] = math.atan2(
                    centers[vein.id][1] - body_center[1],
                    centers[vein.id][0] - body_center[0],
                )

        is_parent_relation = (
            parent_by_id.get(artery.source) == artery.target
            or parent_by_id.get(artery.target) == artery.source
        )
        if artery.source in route_angles and artery.target in route_angles and not is_parent_relation:
            blocker_angles = [angle for id_, angle in body_angles.items() if id_ not in (artery.source, artery.target)]
            blocker_angles.append(math.pi / 2.0)
            if (
                artery.source in body_ids
                and artery.target in body_ids
                and not wiz._body_arc_is_clear(body_angles[artery.source], body_angles[artery.target], blocker_angles)
            ):
                # The renderer routes these through draw_outer_body_arc_artery.
                # Keep the audit focused on routes that are actually unresolved.
                pass
            continue

        p1, p2 = _edge_to_edge(centers[artery.source], radii[artery.source], centers[artery.target], radii[artery.target])
        length = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        operator_symbol = logic.OPERATOR_SYMBOLS.get(artery.operator, "?")
        operator_weight = wiz._relation_operator_visual_weight(operator_symbol)
        if length > body_r * 3.35 and operator_weight <= 1.0:
            issue(rows, spell_name, "MED", "visual_long_direct_artery", f"Artery directe {artery.source}->{artery.target} longue ({length:.2f}).")

        dist_core, t_core = _segment_circle_distance(p1, p2, body_center)
        if 0.05 < t_core < 0.95 and dist_core < core_r * 0.92:
            issue(rows, spell_name, "HIGH", "visual_cross_core", f"Artery directe {artery.source}->{artery.target} traverse le Core.")

        for other_id in all_ids:
            if other_id in {artery.source, artery.target}:
                continue
            dist, t = _segment_circle_distance(p1, p2, centers[other_id])
            if 0.05 < t < 0.95 and dist < radii[other_id] * 1.05:
                issue(rows, spell_name, "HIGH", "visual_cross_vein", f"Artery directe {artery.source}->{artery.target} passe sur vein {other_id}.")

    for vein in layout["veins"]:
        parent_id = parent_by_id.get(vein.id)
        if not parent_id or parent_id not in rendered_ids or vein.id not in rendered_ids:
            continue
        if tuple(sorted((parent_id, vein.id))) in connected_pairs:
            continue
        p1, p2 = _edge_to_edge(
            centers[parent_id], radii[parent_id], centers[vein.id], radii[vein.id]
        )
        dist_core, t_core = _segment_circle_distance(p1, p2, body_center)
        if 0.05 < t_core < 0.95 and dist_core < core_r * 0.92:
            issue(rows, spell_name, "HIGH", "visual_dependency_cross_core", f"Dependance {parent_id}->{vein.id} traverse le Core.")
        for other_id in all_ids:
            if other_id in {parent_id, vein.id}:
                continue
            dist, t = _segment_circle_distance(p1, p2, centers[other_id])
            if 0.05 < t < 0.95 and dist < radii[other_id] * 1.05:
                issue(rows, spell_name, "HIGH", "visual_dependency_cross_vein", f"Dependance {parent_id}->{vein.id} passe sur vein {other_id}.")


def main() -> None:
    df = pd.read_csv(CSV_PATH, sep=";", engine="python", encoding="utf-8-sig")
    foundry_by_name: dict[str, dict] = {}
    foundry_path = pathlib.Path(FOUNDRY_PATH)
    if foundry_path.exists():
        foundry_rows = json.loads(foundry_path.read_text(encoding="utf-8"))
        foundry_by_name = {norm(row.get("name")): row for row in foundry_rows}

    rows: list[dict] = []
    for _, csv_row in df.iterrows():
        spell = csv_row.to_dict()
        spell_name = str(spell.get("spell_name", ""))
        try:
            graph = logic.build_logic_graph(spell)
        except Exception as exc:
            issue(rows, spell_name, "CRIT", "graph_error", f"{type(exc).__name__}: {exc}")
            continue

        if not graph.veins:
            issue(rows, spell_name, "CRIT", "graph_empty", "Aucune vein produite.")

        rendered_ids = {vein.id for vein in graph.veins}
        for artery in graph.arteries:
            if artery.source not in rendered_ids or artery.target not in rendered_ids:
                issue(rows, spell_name, "HIGH", "visual_truncated_relation", f"{artery.source}->{artery.target} reference une vein non visible.")

        for vein in graph.veins:
            raw_count, token_count = visual_token_count(vein)
            organ_limit = wiz._logic_organ_limit(vein)
            if raw_count > organ_limit:
                issue(rows, spell_name, "MED", "visual_hidden_organs", f"Vein {vein.id} a {raw_count} organs, limite visible {organ_limit}.")
            if token_count > 10:
                issue(rows, spell_name, "MED", "visual_dense_vein", f"Vein {vein.id} produit {token_count} tokens visuels, limite visible 10.")

        if not graph_target_has_type(graph):
            issue(rows, spell_name, "LOW", "logic_target_unspecified", "Target/zone sans type de cible explicite (CRE/PT/SELF/etc.).")

        foundry_spell = foundry_by_name.get(norm(spell_name))
        if foundry_spell:
            foundry_types = [activity.get("type") for activity in foundry_spell.get("activities", [])]
            foundry_damage = foundry_damage_parts(foundry_spell)
            our_damage = graph_damage_parts(graph)
            if foundry_damage and not our_damage:
                issue(rows, spell_name, "HIGH", "logic_missing_damage", f"Foundry damage {foundry_damage}, nous aucun.")
            elif len(foundry_damage) > len(our_damage):
                issue(rows, spell_name, "MED", "logic_missing_damage_part", f"Foundry damage {foundry_damage}, nous {our_damage}.")
            if "heal" in foundry_types and not graph_has_role(graph, "heal"):
                issue(rows, spell_name, "MED", "logic_heal_as_effect", "Foundry activity heal, notre role n'est pas heal.")
            if "summon" in foundry_types and not graph_has_role(graph, "summon"):
                issue(rows, spell_name, "MED", "logic_summon_as_effect", "Foundry activity summon, notre role n'est pas summon.")
            if "attack" in foundry_types and not graph_has_attack(graph):
                issue(rows, spell_name, "MED", "logic_missing_attack", "Foundry activity attack, notre target n'a pas attack.")
            foundry_saves = [
                activity.get("save")
                for activity in foundry_spell.get("activities", [])
                if str(activity.get("save", "")).casefold() in {"str", "dex", "con", "int", "wis", "cha"}
            ]
            if foundry_saves and not graph_save_values(graph):
                issue(rows, spell_name, "HIGH", "logic_missing_save", f"Foundry save {foundry_saves}, nous aucun.")

        add_geometry_issues(rows, spell_name, graph)

    severity_rank = {"CRIT": 0, "HIGH": 1, "MED": 2, "LOW": 3, "INFO": 4}
    rows.sort(key=lambda row: (severity_rank.get(row["severity"], 99), row["category"], row["spell_name"]))

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["spell_name", "severity", "category", "detail"], delimiter=";")
        writer.writeheader()
        writer.writerows(rows)

    counts: dict[tuple[str, str], int] = {}
    for row in rows:
        key = (row["severity"], row["category"])
        counts[key] = counts.get(key, 0) + 1

    lines = [
        f"spells={len(df)}",
        f"issues={len(rows)}",
        "",
        "counts:",
    ]
    for (severity, category), count in sorted(counts.items(), key=lambda item: (severity_rank.get(item[0][0], 99), item[0][1])):
        lines.append(f"{severity};{category};{count}")
    lines.extend(["", "top issues:"])
    for row in rows[:80]:
        lines.append(f"{row['severity']};{row['category']};{row['spell_name']};{row['detail']}")
    SUMMARY_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(SUMMARY_PATH)
    print(REPORT_PATH)
    print("\n".join(lines[:60]))


if __name__ == "__main__":
    main()

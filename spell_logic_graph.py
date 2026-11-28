# -*- coding: utf-8 -*-
"""
Semantic logic graph for spell signatures.

This module is intentionally separate from the Matplotlib renderer.  It only
turns a spell row into Vein/Organ/Artery/Nerve data.  The renderer decides how
to draw that data inside the Body.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
import re
from typing import Any

import machimi_v2 as machimi
import spell_external_logic as external_logic
from spell_symbols import OPERATOR_SYMBOLS, ROLE_SYMBOLS, get_symbol


@dataclass(frozen=True)
class OrganSpec:
    """A datum carried by a Vein."""

    kind: str
    value: str
    skin: bool = False
    parent: str = ""


@dataclass(frozen=True)
class VeinSpec:
    """A logical block placed in the Body."""

    id: str
    role: str
    organs: tuple[OrganSpec, ...] = field(default_factory=tuple)
    anchor_deg: float | None = None
    parent_id: str | None = None


@dataclass(frozen=True)
class ArterySpec:
    """A causal relation between two Veins.  The operator becomes a Nerve."""

    source: str
    target: str
    operator: str = "apply"


@dataclass(frozen=True)
class SpellLogicGraph:
    veins: tuple[VeinSpec, ...] = field(default_factory=tuple)
    arteries: tuple[ArterySpec, ...] = field(default_factory=tuple)


def _get(spell: Any, *names: str, default: str = "") -> str:
    for name in names:
        try:
            if isinstance(spell, dict):
                value = spell.get(name, default)
            else:
                value = getattr(spell, name, default)
        except Exception:
            value = default
        if value is not None and str(value).strip():
            return str(value).strip()
    return default


def _clean(value: Any) -> str:
    s = str(value if value is not None else "").strip()
    if s.lower() in {"", "none", "nan", "null", "n/a", "-"}:
        return ""
    return re.sub(r"\s+", " ", s)


_EXTERNAL_SPELL_INDEX: dict[str, dict[str, Any]] | None = None
_FOUNDRY_SPELL_INDEX: dict[str, dict[str, Any]] | None = None


def _norm_spell_name(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value if value is not None else "").casefold()).strip()


def _load_external_spell_index() -> dict[str, dict[str, Any]]:
    global _EXTERNAL_SPELL_INDEX
    if _EXTERNAL_SPELL_INDEX is not None:
        return _EXTERNAL_SPELL_INDEX

    path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "external_data",
        "dnd5eapi_spells_2014.json",
    )
    index: dict[str, dict[str, Any]] = {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            rows = json.load(f)
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict):
                    name = _norm_spell_name(row.get("name", ""))
                    if name:
                        index[name] = row
    except Exception:
        index = {}
    _EXTERNAL_SPELL_INDEX = index
    return index


def _external_spell(spell: Any) -> dict[str, Any] | None:
    name = _norm_spell_name(_get(spell, "spell_name", "name"))
    if not name:
        return None
    return _load_external_spell_index().get(name)


def _load_foundry_spell_index() -> dict[str, dict[str, Any]]:
    global _FOUNDRY_SPELL_INDEX
    if _FOUNDRY_SPELL_INDEX is not None:
        return _FOUNDRY_SPELL_INDEX

    path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "external_data",
        "foundry_dnd5e_spells_parsed.json",
    )
    index: dict[str, dict[str, Any]] = {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            rows = json.load(f)
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict):
                    name = _norm_spell_name(row.get("name", ""))
                    if name:
                        index[name] = row
    except Exception:
        index = {}
    _FOUNDRY_SPELL_INDEX = index
    return index


def _foundry_spell(spell: Any) -> dict[str, Any] | None:
    name = _norm_spell_name(_get(spell, "spell_name", "name"))
    if not name:
        return None
    return _load_foundry_spell_index().get(name)


def _foundry_first_damage(spell: Any) -> tuple[str, str]:
    raw = _foundry_spell(spell)
    if not raw:
        return "", ""
    for activity in raw.get("activities", []) or []:
        for part in activity.get("damage_parts", []) or []:
            number = _clean(part.get("number"))
            denomination = _clean(part.get("denomination"))
            if not number or not denomination:
                continue
            if number.casefold() == "null" or denomination.casefold() == "null":
                continue
            damage_type = ""
            types = part.get("types") or []
            if isinstance(types, list) and types:
                damage_type = _clean(types[0]).casefold()
            return f"{number}d{denomination}", damage_type
    return "", ""


def _external_save(spell: Any) -> str:
    raw = _external_spell(spell)
    dc = raw.get("dc") if raw else None
    if not isinstance(dc, dict):
        return ""
    dc_type = dc.get("dc_type") or {}
    if not isinstance(dc_type, dict):
        return ""
    return _clean(dc_type.get("index") or dc_type.get("name")).upper()


def _external_dc_success(spell: Any) -> str:
    raw = _external_spell(spell)
    dc = raw.get("dc") if raw else None
    if not isinstance(dc, dict):
        return ""
    return _clean(dc.get("dc_success")).casefold()


def _external_damage_formula(spell: Any) -> str:
    raw = _external_spell(spell)
    damage = raw.get("damage") if raw else None
    if not isinstance(damage, dict):
        foundry_damage, _foundry_type = _foundry_first_damage(spell)
        return foundry_damage

    def first_numeric_value(values: dict[str, Any]) -> str:
        if not isinstance(values, dict) or not values:
            return ""
        keys = sorted(values.keys(), key=lambda k: int(k) if str(k).isdigit() else 999)
        return _clean(values.get(keys[0]))

    slot_damage = damage.get("damage_at_slot_level")
    if isinstance(slot_damage, dict) and slot_damage:
        level = _clean(_get(spell, "level"))
        raw_level = raw.get("level")
        for key in (level, str(raw_level)):
            value = _clean(slot_damage.get(key))
            if value:
                return re.sub(r"\s+", "", value)
        return re.sub(r"\s+", "", first_numeric_value(slot_damage))

    character_damage = damage.get("damage_at_character_level")
    if isinstance(character_damage, dict) and character_damage:
        return re.sub(r"\s+", "", first_numeric_value(character_damage))
    foundry_damage, _foundry_type = _foundry_first_damage(spell)
    return foundry_damage


def _external_damage_type(spell: Any) -> str:
    raw = _external_spell(spell)
    damage = raw.get("damage") if raw else None
    if not isinstance(damage, dict):
        _foundry_damage, foundry_type = _foundry_first_damage(spell)
        return foundry_type
    damage_type = damage.get("damage_type") or {}
    if not isinstance(damage_type, dict):
        _foundry_damage, foundry_type = _foundry_first_damage(spell)
        return foundry_type
    value = _clean(damage_type.get("index") or damage_type.get("name")).casefold()
    if value:
        return value
    _foundry_damage, foundry_type = _foundry_first_damage(spell)
    return foundry_type


def _external_area_text(spell: Any) -> str:
    raw = _external_spell(spell)
    area = raw.get("area_of_effect") if raw else None
    if not isinstance(area, dict):
        return ""
    shape = _clean(area.get("type")).casefold()
    size = _clean(area.get("size"))
    if not shape or not size:
        return ""

    text = _description(spell).casefold()
    name = _get(spell, "spell_name", "name").casefold()
    if re.search(r"\btarget can be a creature, an object\b|\bcreature targeted by this spell\b", text):
        return ""
    if "wall" in name and shape in {"line", "sphere", "cube"}:
        return f"{shape} {size} ft"
    if shape == "line" and re.search(r"\bline\b", text[:900]):
        return f"{shape} {size} ft"
    if re.search(rf"\b{re.escape(shape)}\b|\b{re.escape(size)}[- ]foot\b|\bradius\b|\barea\b", text[:900]):
        return f"{shape} {size} ft"
    return ""


def _foundry_area_text(spell: Any) -> str:
    raw = _foundry_spell(spell)
    target = raw.get("target") if raw else None
    if not isinstance(target, dict):
        return ""
    shape = _clean(target.get("type")).casefold()
    size = _clean(target.get("size"))
    units = _clean(target.get("units")).casefold()
    if not shape or not size:
        return ""
    if units in {"ft", "feet", "foot"}:
        return f"{shape} {size} ft"
    return f"{shape} {size} {units}".strip()


def _format_whole_number(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _short_duration(value: str) -> str:
    s = _clean(value)
    if not s:
        return ""
    low = s.lower()
    if low.startswith("instant"):
        return ""
    if low.startswith("special"):
        return "spec"
    if "until dispel" in low:
        return "disp"
    seconds_by_unit = [
        ("round", 6),
        ("minute", 60),
        ("hour", 3600),
        ("day", 86400),
        ("week", 604800),
        ("month", 2592000),
        ("year", 31536000),
    ]
    m = re.search(r"(\d+(?:\.\d+)?)\s*([a-zA-Z]+)", low)
    if m:
        number, unit = float(m.group(1)), m.group(2)
        for word, seconds in seconds_by_unit:
            if unit.startswith(word):
                return f"{_format_whole_number(number * seconds)}time"
    return s[:8]


def _distance_to_ft_text(value: str) -> str:
    low = _clean(value).casefold()
    if not low:
        return ""
    m = re.search(r"(\d[\d,\.]*)\s*(?:ft|feet|foot)\b", low)
    if not m:
        m = re.search(r"(\d[\d,\.]*)[- ](?:foot|feet)\b", low)
    if m:
        return _format_whole_number(float(m.group(1).replace(",", "")))
    m = re.search(r"(\d[\d,\.]*)\s*miles?\b", low)
    if m:
        return _format_whole_number(float(m.group(1).replace(",", "")) * 5280)
    return ""


def _short_range(value: str) -> str:
    s = _clean(value)
    if not s:
        return ""
    low = s.lower()
    if low == "self":
        return "self"
    if low == "touch":
        return "touch"
    if low == "sight":
        return "sight"
    if low == "unlimited":
        return "unlim"
    distance = _distance_to_ft_text(low)
    if distance:
        return f"{distance}ft"
    return s[:8]


def _short_area(value: str) -> str:
    s = _clean(value)
    if not s:
        return ""
    low = s.lower()
    if low == "none":
        return ""
    shape = ""
    for candidate, symbol in (
        ("cube", "cube"),
        ("sphere", "sph"),
        ("cone", "cone"),
        ("line", "line"),
        ("wall", "wall"),
        ("radius", "rad"),
        ("square", "sq"),
        ("cylinder", "cyl"),
    ):
        if candidate in low:
            shape = symbol
            break
    distance = _distance_to_ft_text(low)
    if shape and distance:
        return f"{shape}{distance}ft"
    if distance:
        return f"area{distance}ft"
    return s[:8]


def _area_is_atomic(value: str) -> bool:
    return bool(re.fullmatch(r"[a-z]{1,5}\d+ft", _clean(value).casefold()))


def _split_values(value: str) -> list[str]:
    s = _clean(value)
    if not s:
        return []
    parts = re.split(r"\s*(?:/|,|\+|&| and | et )\s*", s, flags=re.IGNORECASE)
    out: list[str] = []
    for part in parts:
        p = _clean(part)
        if p and p.lower() not in {"none", "null", "n/a", "-"} and p not in out:
            out.append(p)
    return out


def _type_organs(spell: Any, limit: int = 4) -> tuple[OrganSpec, ...]:
    text = _normalise_text_dice(_description_before_scaling(spell)).casefold()
    bound_types: list[str] = []
    for match in re.finditer(r"\b\d+d\d+\b[^.?!]{0,140}?\bdamage\b", text):
        clause = match.group(0)
        for damage_type in _DAMAGE_TYPE_WORDS:
            if re.search(rf"\b{re.escape(damage_type)}\b", clause) and damage_type not in bound_types:
                bound_types.append(damage_type)
    if bound_types:
        return tuple(OrganSpec("type", value, skin=True) for value in bound_types[:limit])

    values: list[str] = []
    seen: set[str] = set()

    def add(value: str) -> None:
        value = _clean(value)
        if not value:
            return
        key = value.casefold()
        if key != "none" and key not in seen:
            seen.add(key)
            values.append(key)

    external_type = _external_damage_type(spell)
    if external_type:
        add(external_type)
    for col in ["type", *[f"type{i}" for i in range(1, 12)]]:
        for value in _split_values(_get(spell, col)):
            add(value)
    for value in _DAMAGE_TYPE_WORDS:
        if re.search(rf"\b{re.escape(value)}\s+damage\b", text) or re.search(rf"\b{re.escape(value)}\b[^.?!]{{0,80}}\bdamage\b", text):
            add(value)
    return tuple(OrganSpec("type", v, skin=True) for v in values[:limit])


_SAVE_WORDS = {
    "strength": "STR",
    "dexterity": "DEX",
    "constitution": "CON",
    "intelligence": "INT",
    "wisdom": "WIS",
    "charisma": "CHA",
}

_CONDITION_WORDS = (
    "charmed",
    "frightened",
    "restrained",
    "stunned",
    "paralyzed",
    "poisoned",
    "blinded",
    "deafened",
    "prone",
    "invisible",
    "incapacitated",
    "unconscious",
    "exhaustion",
)

_ENTITY_WORDS = (
    "aberration",
    "aberrant",
    "beast",
    "celestial",
    "construct",
    "dragon",
    "elemental",
    "fey",
    "fiend",
    "humanoid",
    "monstrosity",
    "plant",
    "shadow",
    "undead",
    "spirit",
)

_ENTITY_NORMALIZE = {
    "aberrant": "aberration",
}

_DAMAGE_TYPE_WORDS = (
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
)


def _description(spell: Any) -> str:
    return _clean(_get(spell, "description", "_desc"))


def _description_before_scaling(spell: Any) -> str:
    return re.split(
        r"\bAt Higher Levels\b|"
        r"\bThis spell'?s damage increases\b|"
        r"\bThis spell creates more\b|"
        r"\bAt 5th level\b|"
        r"\bWhen you reach 5th level\b",
        _description(spell),
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]


def _normalise_text_dice(text: str) -> str:
    """Repair common OCR mistakes from the source spell text: ld6 -> 1d6."""

    def clean_faces(value: str) -> str:
        return re.sub(r"[^0-9]", "", value.replace("l", "1").replace("I", "1"))

    s = str(text if text is not None else "")
    s = re.sub(
        r"\b(\d+)\s*d\s*[lI]\s*(\d)\b",
        lambda m: f"{m.group(1)}d1{m.group(2)}",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(
        r"\b[lI]\s*d\s*([0-9lI](?:\s*[0-9])?)\b",
        lambda m: f"1d{clean_faces(m.group(1))}",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"\b(\d+)\s*d\s+(\d+)\b", r"\1d\2", s, flags=re.IGNORECASE)
    s = re.sub(r"(?<=\d)\s+d\s+(?=\d)", "d", s, flags=re.IGNORECASE)
    return s


def _boolish(value: str) -> bool:
    return _clean(value).casefold() in {"true", "1", "yes", "y", "vrai"}


def _short_save(spell: Any) -> str:
    external = _external_save(spell)
    if external:
        return external

    attack = _clean(_get(spell, "attack"))
    m = re.search(r"\b(STR|DEX|CON|INT|WIS|CHA)\s+Save\b", attack, re.IGNORECASE)
    if m:
        return m.group(1).upper()

    text = _description(spell)
    low = text.casefold()
    for word, symbol in _SAVE_WORDS.items():
        if re.search(rf"\b{word}\s+saving throw\b", low):
            return symbol
    return ""


def _has_save(spell: Any) -> bool:
    return bool(_short_save(spell))


def _has_half_success(spell: Any) -> bool:
    external_success = _external_dc_success(spell)
    if external_success == "half":
        return True

    text = _description(spell).casefold()
    return bool(re.search(r"\bhalf (?:as much|damage)|takes half\b", text))


def _damage_then_save(spell: Any) -> bool:
    text = _normalise_text_dice(_description_before_scaling(spell))
    return bool(
        re.search(
            r"\b(?:target|creature)\s+takes?\s+[^.]{0,90}\bdamage\b\s+and\s+"
            r"must\s+make\s+(?:a|an)\s+\w+\s+saving\s+throw\b",
            text,
            re.IGNORECASE,
        )
    )


def _foundry_damage_parts(spell: Any, limit: int = 4) -> tuple[str, ...]:
    raw = _foundry_spell(spell)
    if not raw:
        return ()
    parts: list[str] = []
    for activity in raw.get("activities", []) or []:
        for part in activity.get("damage_parts", []) or []:
            number = _clean(part.get("number"))
            denomination = _clean(part.get("denomination"))
            if not number or not denomination:
                continue
            if number.casefold() == "null" or denomination.casefold() == "null":
                continue
            value = f"{number}d{denomination}"
            if value not in parts:
                parts.append(value)
            if len(parts) >= limit:
                return tuple(parts)
    return tuple(parts)


def _normalise_damage_formula(value: str) -> str:
    s = _normalise_text_dice(value).casefold()
    s = re.sub(r"\byour\s+spellcasting\s+ability\s+modifier\b", "mod", s)
    s = re.sub(r"\bspellcasting\s+ability\s+modifier\b", "mod", s)
    s = re.sub(r"\s+", "", s)
    return s


def _append_damage_value(values: list[str], value: str) -> None:
    value = _normalise_damage_formula(value)
    if value and value not in values:
        values.append(value)


def _extract_damage_values(spell: Any, limit: int = 4) -> tuple[str, ...]:
    values: list[str] = []

    for value in _foundry_damage_parts(spell, limit=limit):
        _append_damage_value(values, value)

    external = _external_damage_formula(spell)
    if external:
        _append_damage_value(values, external)
        if len(values) >= limit:
            return tuple(values[:limit])

    text = _normalise_text_dice(_description_before_scaling(spell))
    low = text.casefold()

    combo = re.search(
        r"\b(\d+d\d+)\s+\w+\s+damage,\s+as\s+well\s+as\s+(\d+d\d+)\s+[\w\s]+?damage\b",
        low,
        re.IGNORECASE,
    )
    if combo:
        _append_damage_value(values, f"{combo.group(1)}+{combo.group(2)}")

    patterns = (
        r"\btakes?\s+(\d+d\d+(?:\s*\+\s*(?:\d+d\d+|\d+|(?:your\s+)?spellcasting\s+ability\s+modifier|mod))*)\b[^.]{0,55}\bdamage\b",
        r"\bdeals?\s+(\d+d\d+(?:\s*\+\s*(?:\d+d\d+|\d+|(?:your\s+)?spellcasting\s+ability\s+modifier|mod))*)\b[^.]{0,55}\bdamage\b",
        r"\bextra\s+(\d+d\d+)\s+\w+\s+damage\b",
        r"\b(\d+d\d+(?:\s*\+\s*(?:\d+d\d+|\d+|(?:your\s+)?spellcasting\s+ability\s+modifier|mod))*)\s+\w+\s+damage\b",
        r"\b(\d+d\d+(?:\s*\+\s*(?:\d+d\d+|\d+|(?:your\s+)?spellcasting\s+ability\s+modifier|mod))*)\s+damage\b",
        r"\btakes?\s+(\d+)\s+\w+\s+damage\b",
        r"\bdeals?\s+(\d+)\s+\w+\s+damage\b",
        r"\bextra\s+(\d+)\s+\w+\s+damage\b",
        r"\b(\d+)\s+\w+\s+damage\b",
    )
    for pat in patterns:
        for m in re.finditer(pat, text, re.IGNORECASE):
            _append_damage_value(values, m.group(1))
            if len(values) >= limit:
                return tuple(values[:limit])

    m = re.search(r"\bdamage\s+equal\s+to\s+(\d+d\d+)\s*\+\s*(?:your\s+)?spellcasting\s+ability\s+modifier\b", low)
    if m:
        _append_damage_value(values, f"{m.group(1)}+mod")

    m = re.search(r"\bweapon'?s\s+damage\s+die\s+becomes\s+a\s+d(\d+)\b", low)
    if m:
        _append_damage_value(values, f"1d{m.group(1)}")

    m = re.search(r"\+(\d+)\s+bonus\s+to\s+(?:the\s+)?(?:attack\s+rolls?\s+and\s+damage\s+rolls?|attack\s+and\s+damage\s+rolls?)\b", low)
    if m:
        _append_damage_value(values, f"+{m.group(1)}")

    return tuple(values[:limit])


def _extract_damage_dice(spell: Any) -> str:
    values = _extract_damage_values(spell, limit=1)
    return values[0] if values else ""


def _condition_organs(spell: Any, limit: int = 3) -> tuple[OrganSpec, ...]:
    text = _description(spell).casefold()
    found: list[str] = []
    for condition in _CONDITION_WORDS:
        condition_match = re.search(rf"\b{re.escape(condition)}\b", text)
        if not condition_match:
            continue
        context = text[max(0, condition_match.start() - 18):condition_match.start()]
        if re.search(r"\b(?:isn't|is not|aren't|are not|can't|cannot|not)(?:\s+\w+){0,2}\s*$", context):
            continue
        if condition not in found:
            found.append(condition)
    organs = [
        OrganSpec("condition", get_symbol("condition", condition, condition[:4].upper()))
        for condition in found[:limit]
    ]
    return tuple(organs)


def _choice_damage_types(spell: Any) -> tuple[str, ...]:
    text = _description(spell)
    damage_types = "|".join(_DAMAGE_TYPE_WORDS)
    patterns = (
        rf"\b(?:you\s+)?choose\s+((?:{damage_types})(?:\s*,\s*(?:{damage_types}))*"
        rf"(?:\s*,?\s*(?:or|and)\s+(?:{damage_types}))?)\b",
        rf"\bchoose\s+(?:one\s+of\s+the\s+following\s+)?damage\s+types?\s*:\s*"
        rf"(.{{0,180}}?)(?:\.|$)",
        rf"\bchoose\s+a\s+damage\s+type\s*:\s*(.{{0,180}}?)(?:\.|$)",
        rf"\bone\s+damage\s+type\s+of\s+your\s+choice\s*:\s*(.{{0,180}}?)(?:\.|$)",
        rf"\b\d+d\d+\s+((?:{damage_types})(?:\s*,\s*(?:{damage_types}))*"
        rf"(?:\s*,?\s*(?:or|and)\s+(?:{damage_types}))?)\s+damage\b[^.]*\byour choice\b",
    )

    best: list[tuple[int, str]] = []
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            option_text = match.group(1)
            found: list[tuple[int, str]] = []
            for type_match in re.finditer(rf"\b(?:{damage_types})\b", option_text, re.IGNORECASE):
                value = type_match.group(0).casefold()
                if value not in [v for _pos, v in found]:
                    found.append((type_match.start(), value))
            if len(found) > len(best):
                best = found
    return tuple(value for _pos, value in sorted(best))


def _variable_damage_type_marker(spell: Any) -> str:
    low = _description(spell).casefold()
    if "triggering damage type" in low:
        return "TRG"
    if re.search(r"\bdetermines?\s+(?:the\s+)?(?:attack'?s\s+)?damage\s+type\b", low):
        return "ROLL"
    if re.search(r"\bdamage type is the same as\b", low):
        return "SAME"
    return ""


def _short_choice_option(value: str) -> str:
    text = _clean(value)
    if not text:
        return ""
    words = re.findall(r"[A-Za-z0-9/]+", text)
    if not words:
        return ""
    if len(words) == 1:
        return words[0][:8]
    initials = "".join(word[0] for word in words[:3] if word)
    return initials.upper()[:8]


_NON_OPTION_HEADINGS = {
    "at higher levels",
    "components",
    "duration",
    "range",
    "material",
    "source",
    "special",
}


def _heading_choice_options(text: str) -> tuple[str, ...]:
    options: list[str] = []
    pattern = re.compile(
        r"(?:^|[\n\r]\s*|(?<=\.)\s+)"
        r"([A-Z][A-Za-z' -]{2,42})\.\s+"
        r"(?=[A-Z0-9])"
    )
    for match in pattern.finditer(text):
        value = _clean(match.group(1))
        if not value:
            continue
        key = value.casefold()
        if key in _NON_OPTION_HEADINGS:
            continue
        if re.match(r"^(?:the|a|an|it|its|your|you|choose|make|when|if|after|on)\b", key):
            continue
        if value.lower().startswith(("round ", "stage ")):
            continue
        token = _short_choice_option(value)
        if token and token not in options:
            options.append(token)
    return tuple(options)


def _named_choice_options(spell: Any, limit: int = 18) -> tuple[OrganSpec, ...]:
    text = _description_before_scaling(spell)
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
        options.extend(_heading_choice_options(chunk))

    headings = _heading_choice_options(text)
    if len(headings) >= 3:
        options.extend(headings)

    for match in re.finditer(
        r"(?:^|\n)\s*(?:\d+(?:-\d+)?|Red|Orange|Yellow|Green|Blue|Indigo|Violet)\s+([A-Z][A-Za-z' -]{2,36})",
        text,
    ):
        token = _short_choice_option(match.group(1))
        if token:
            options.append(token)

    organs: list[OrganSpec] = []
    seen: set[str] = set()
    for option in options:
        if option and option not in seen:
            seen.add(option)
            organs.append(OrganSpec("option", option))
    return tuple(organs[:limit])


def _choice_named_options(spell: Any, limit: int = 6) -> tuple[OrganSpec, ...]:
    text = _description_before_scaling(spell)
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add_option(value: str) -> None:
        short = _short_choice_option(value)
        if short and not any(organ.value.casefold() == short.casefold() for organ in organs):
            organs.append(OrganSpec("option", short))

    m = re.search(r"\bchoose\s+a\s+material\s*:\s*(.{0,80}?)(?:\.|$)", text, re.IGNORECASE)
    if m:
        for value in re.findall(r"\b(clay|metal|stone)\b", m.group(1), re.IGNORECASE):
            add_option(value)

    m = re.search(r"\bchoose\s+an?\s+element\s*:\s*(.{0,80}?)(?:\.|$)", text, re.IGNORECASE)
    if m:
        for value in re.findall(r"\b(air|earth|fire|water)\b", m.group(1), re.IGNORECASE):
            organs.append(OrganSpec("element", value.casefold()))

    m = re.search(r"\bforms?\s+to\s+assume\s*:\s*(.{0,120}?)(?:\.|$)", text, re.IGNORECASE)
    if m:
        for value in re.split(r"\s*(?:,|\bor\b|\band\b)\s*", m.group(1), flags=re.IGNORECASE):
            add_option(value)

    for count, entity, cr in re.findall(
        r"\b(one|two|four|eight)\s+([a-z ]{0,24}?(?:elementals?|fey creatures?))\s+of\s+challenge\s+rating\s+(\d+(?:/\d+)?)\s+or\s+lower\b",
        low,
        re.IGNORECASE,
    ):
        count_value = {
            "one": "1",
            "two": "2",
            "four": "4",
            "eight": "8",
        }.get(count.casefold(), count)
        add_option(f"{count_value}CR{cr}")
        if "elemental" in entity and not any(o.kind == "entity" and o.value == "ELM" for o in organs):
            organs.append(OrganSpec("entity", _entity_symbol("elemental")))
        if "fey" in entity and not any(o.kind == "entity" and o.value == "FEY" for o in organs):
            organs.append(OrganSpec("entity", _entity_symbol("fey")))

    if "false aura" in low and re.search(r"\bmask\b", low):
        add_option("False Aura")
        add_option("Mask")

    if "suppress any effect causing a target to be charmed or frightened" in low:
        add_option("suppress")
        add_option("indifferent")

    if "new, illusory appearance" in low and "choose a form" in low:
        add_option("appearance")
        add_option("same body")

    if "aquatic adaptation" in low and "change appearance" in low and "natural weapons" in low:
        add_option("Aquatic Adaptation")
        add_option("Change Appearance")
        add_option("Natural Weapons")

    return tuple(organs[:limit])


def _choice_organs(spell: Any) -> tuple[OrganSpec, ...]:
    text = _description(spell)
    low = text.casefold()
    damage_types = "|".join(_DAMAGE_TYPE_WORDS)
    chosen_damage_types = _choice_damage_types(spell)
    broad_named_options = _named_choice_options(spell)
    meaningful_choice = bool(chosen_damage_types) or bool(broad_named_options) or bool(
        re.search(
            r"\bchoose\s+(?:one\s+)?(?:of|from)\s+(?:any\s+of\s+)?(?:the\s+)?following\s+"
            r"(?:(?:one|two|three|four)\s+)?(?:options?|effects?|rites?|benefits?|forms?)\b|"
            r"\byou\s+choose\s+one\s+the\s+following\s+options?\b|"
            r"\bchoose\s+(?:a|an|one|the)\s+"
            r"(?:damage\s+type|element|option|effect|rite|benefit|material|creature\s+type|nature|form)\b|"
            rf"\bchoose\s+(?:{damage_types})(?:\s*,|\s+or\b|\s+and\b)|"
            r"\b(?:form|shape)\s+you\s+choose\s*:",
            low,
        )
    )
    if not meaningful_choice:
        return ()

    if chosen_damage_types:
        return (
            OrganSpec("symbol", ROLE_SYMBOLS.get("choice", "CH")),
            OrganSpec("choice_count", "1"),
            *(
                OrganSpec("type", value, skin=True)
                for value in chosen_damage_types
            ),
        )

    organs = [OrganSpec("symbol", ROLE_SYMBOLS.get("choice", "CH"))]
    if re.search(r"\bchoose\s+(?:a|one|the)\s+damage\s+type\b|\bone\s+damage\s+type\s+of\s+your\s+choice\b", low):
        organs.append(OrganSpec("choice_count", "1"))
        organs.append(OrganSpec("type", "DMGTYPE", skin=True))
        organs.extend(broad_named_options[:5])
        return tuple(_dedupe_organs(organs)[:8])

    named_options = _choice_named_options(spell)
    if named_options or broad_named_options:
        organs.extend(named_options)
        organs.extend(broad_named_options)
        return tuple(_dedupe_organs(organs)[:8])

    if re.search(r"\bone\s+or\s+both\s+of\s+the\s+following\b", text, re.IGNORECASE):
        organs.append(OrganSpec("choice_count", "1-2"))
        return tuple(organs[:4])

    option_text = ""
    m = re.search(
        r"\bchoose\s+(?:(?:a|an|one|the)\s+)?"
        r"(?:damage\s+type|element|material|creature\s+type)?\s*:?\s*"
        r"(.{0,180}?)(?:\.|$)",
        text,
        re.IGNORECASE,
    )
    if m:
        option_text = m.group(1)

    split_options = [
        p.strip(" :;")
        for p in re.split(r"\s*(?:,|\bor\b|\band\b)\s*", option_text, flags=re.IGNORECASE)
        if p.strip(" :;")
    ]
    damage_matches = [
        word for word in _DAMAGE_TYPE_WORDS
        if re.search(rf"\b{re.escape(word)}\b", option_text, re.IGNORECASE)
    ]
    if 2 <= len(damage_matches) <= 9:
        organs.extend(OrganSpec("type", word, skin=True) for word in damage_matches)
    elif 2 <= len(split_options) <= 9 and ":" in text[max(0, m.start() if m else 0):m.end() if m else 0]:
        for option in split_options:
            short = _short_choice_option(option)
            if short:
                organs.append(OrganSpec("option", short))
    return tuple(_dedupe_organs(organs)[:8])


def _append_unique_organ(organs: list[OrganSpec], organ: OrganSpec) -> None:
    key = (organ.kind.casefold(), organ.value.casefold(), bool(organ.skin), organ.parent.casefold())
    if key not in {
        (o.kind.casefold(), o.value.casefold(), bool(o.skin), o.parent.casefold())
        for o in organs
    }:
        organs.append(organ)


def _dedupe_organs(organs: list[OrganSpec] | tuple[OrganSpec, ...]) -> tuple[OrganSpec, ...]:
    out: list[OrganSpec] = []
    seen: set[tuple[str, str, bool, str]] = set()
    for organ in organs:
        key = (organ.kind.casefold(), organ.value.casefold(), bool(organ.skin), organ.parent.casefold())
        if key in seen:
            continue
        seen.add(key)
        out.append(organ)
    return tuple(out)


def _order_veins_for_reading(
    veins: list[VeinSpec],
    read_order: list[str],
) -> list[VeinSpec]:
    vein_by_id = {vein.id: vein for vein in veins}
    ordered_ids: list[str] = []
    seen: set[str] = set()
    for vein_id in read_order:
        if vein_id and vein_id in vein_by_id and vein_id not in seen:
            ordered_ids.append(vein_id)
            seen.add(vein_id)
    for vein in veins:
        if vein.id not in seen:
            ordered_ids.append(vein.id)
            seen.add(vein.id)
    return [vein_by_id[vein_id] for vein_id in ordered_ids]


def _has_organ_value(organs: list[OrganSpec] | tuple[OrganSpec, ...], value: str) -> bool:
    wanted = value.casefold()
    return any(organ.value.casefold() == wanted for organ in organs)


_NUMBER_WORDS = {
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
}


def _target_unit_for_word(value: str) -> str:
    key = str(value if value is not None else "").casefold().strip()
    if key.startswith("creature") or key.startswith("humanoid"):
        return get_symbol("entity", "creature", "CRE")
    if key.startswith("object"):
        return get_symbol("entity", "object", "OBJ")
    if key.startswith("point"):
        return get_symbol("entity", "point", "PT")
    if key.startswith("corpse"):
        return get_symbol("entity", "corpse", "CRP")
    if key.startswith("weapon"):
        return get_symbol("entity", "weapon", "WPN")
    if key.startswith("pebble"):
        return "PEB"
    if key.startswith("familiar"):
        return "FAM"
    if key.startswith("target"):
        return get_symbol("entity", "generic_target", "TGT")
    return get_symbol("entity", "generic_target", "TGT")


def _target_count_organs(spell: Any) -> tuple[OrganSpec, ...]:
    context = _target_context(_description(spell)).casefold()
    full_text = _description_before_scaling(spell).casefold()
    organs: list[OrganSpec] = []

    def add(value: str) -> None:
        if value and not any(organ.value == value for organ in organs):
            organs.append(OrganSpec("count", value))

    def scan(text: str) -> None:
        m = re.search(
            r"\bup to (one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+"
            r"(creatures?|objects?|targets?|points?|corpses?|pebbles?|familiars?)\b",
            text,
        )
        if m:
            number = _NUMBER_WORDS.get(m.group(1), m.group(1))
            add(f"UP{number}{_target_unit_for_word(m.group(2))}")
        if re.search(r"\bany number of\b", text):
            add("ANY")
        if re.search(r"\beach\s+(?:creature|object|target|humanoid|corpse)\b|\bevery\s+(?:creature|object|target)\b", text):
            add("EACH")
        m = re.search(r"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+(creatures?|objects?|targets?|points?|corpses?|pebbles?)\b", text)
        if m:
            number = _NUMBER_WORDS.get(m.group(1), m.group(1))
            add(f"{number}{_target_unit_for_word(m.group(2))}")

    scan(context)
    if not organs:
        scan(full_text)
    return tuple(organs[:2])


def _compact_counted_target_units(organs: list[OrganSpec]) -> list[OrganSpec]:
    normalized: list[OrganSpec] = []
    for organ in organs:
        value = re.sub(
            r"^UP(\d+)(CRE|OBJ|PT|SPC|CRP|WPN|TGT|AREA|PEB|FAM|ROLL)$",
            r"<=\1\2",
            organ.value,
            flags=re.IGNORECASE,
        )
        normalized.append(OrganSpec(organ.kind, value, organ.skin, organ.parent))

    target_unit = next(
        (
            organ.value.upper()
            for organ in normalized
            if organ.kind == "target"
            and re.fullmatch(r"CRE|OBJ|PT|SPC|CRP|WPN|TGT|AREA|PEB|FAM|ROLL", organ.value, re.IGNORECASE)
        ),
        "TGT",
    )
    normalized = [
        OrganSpec(organ.kind, f"00{target_unit}", organ.skin, organ.parent)
        if organ.kind == "count" and organ.value.casefold() == "any"
        else organ
        for organ in normalized
    ]
    count_values = {
        organ.value.upper()
        for organ in normalized
        if organ.kind == "count"
    }
    bounded_counts = {
        match.group(1)
        for value in count_values
        for match in [re.fullmatch(r"<=(\d+(?:CRE|OBJ|PT|SPC|CRP|WPN|TGT|AREA|PEB|FAM|ROLL))", value)]
        if match
    }
    has_numeric_count = any(value != "EACH" for value in count_values)
    normalized = [
        organ for organ in normalized
        if not (
            organ.kind == "count"
            and (
                organ.value.upper() in bounded_counts
                or organ.value.upper() == "EACH" and has_numeric_count
            )
        )
    ]

    unit_values: set[str] = set()
    for organ in normalized:
        if organ.kind != "count":
            continue
        m = re.search(r"(CRE|OBJ|PT|SPC|CRP|WPN|TGT|AREA|PEB|FAM|ROLL)$", organ.value, re.IGNORECASE)
        if m:
            unit_values.add(m.group(1).upper())
    if not unit_values:
        counts = [organ for organ in normalized if organ.kind == "count"]
        others = [organ for organ in normalized if organ.kind != "count"]
        return [*counts, *others]

    compacted: list[OrganSpec] = []
    removed_units: set[str] = set()
    for organ in normalized:
        target_value = organ.value.upper()
        if organ.kind == "target" and target_value in unit_values and target_value not in removed_units:
            removed_units.add(target_value)
            continue
        compacted.append(organ)
    counts = [organ for organ in compacted if organ.kind == "count"]
    others = [organ for organ in compacted if organ.kind != "count"]
    return [*counts, *others]


def _target_context(text: str) -> str:
    clean = _clean(text)
    if not clean:
        return ""
    clean = re.split(r"\bAt Higher Levels\b", clean, maxsplit=1, flags=re.IGNORECASE)[0]
    sentences = re.split(r"(?<=[.!?])\s+", clean)
    picked: list[str] = []
    for sentence in sentences[:5]:
        if re.search(
            r"\b(?:target|choose|touch|within range|you can see|unoccupied spaces?|"
            r"each creature|each object|one creature|one object|any number of|up to \w+ creatures?)\b",
            sentence,
            re.IGNORECASE,
        ):
            picked.append(sentence)
    if not picked:
        picked = sentences[:2]
    return " ".join(picked)[:700]


def _extract_target_entity(text: str) -> str:
    context = _target_context(text).casefold()
    for word in _ENTITY_WORDS:
        key = _ENTITY_NORMALIZE.get(word, word)
        if re.search(
            rf"\b(?:one|a|an|the|any|each|friendly|hostile|willing|unwilling|tiny|small|medium|large|huge|gargantuan|"
            rf"up\s+to\s+\w+)?(?:\s+\w+){{0,3}}\s+{re.escape(word)}s?\s+"
            rf"(?:you\s+(?:can\s+)?see|within\s+range|you\s+touch|that\s+you\s+touch|"
            rf"of\s+your\s+choice|that\s+(?:is|are|can)|which\s+(?:is|are|can))\b",
            context,
        ):
            return key
        if re.search(
            rf"\b{re.escape(word)}s?\s+(?:you\s+touch|that\s+you\s+can\s+see|within\s+range)\b",
            context,
        ):
            return key
    return ""


def _target_detail_organs(spell: Any, has_area: bool, limit: int = 8) -> tuple[OrganSpec, ...]:
    text = _description(spell)
    context = _target_context(text)
    low = context.casefold()
    range_value = _clean(_get(spell, "range")).casefold()
    tag = _clean(_get(spell, "tag")).casefold()
    organs: list[OrganSpec] = []

    def add_entity(key: str, fallback: str | None = None) -> None:
        _append_unique_organ(
            organs,
            OrganSpec("target", get_symbol("entity", key, fallback or key[:5].upper())),
        )

    def has(pattern: str) -> bool:
        return bool(re.search(pattern, low, re.IGNORECASE))

    point_pattern = (
        r"\b(?:a|the|that|chosen)?\s*point\s+(?:you\s+choose|you\s+can\s+see|within\s+range|of\s+your\s+choice)\b|"
        r"\bcentered\s+on\s+(?:a|the|that)\s+point\b|"
        r"\bchoose\s+(?:a|one|two)\s+points?\b|"
        r"\bpoint\s+within\s+range\b"
    )
    if has(point_pattern):
        add_entity("point", "PT")
        if not has_area:
            return tuple(organs[:limit])

    if range_value == "self":
        add_entity("self", "SELF")
        return tuple(organs[:limit])

    if has_area:
        if has(r"\bcreatures?\b|\bhumanoids?\b|\benem(?:y|ies)\b|\bnonhostile\b|\bhostile\b"):
            add_entity("creature", "CRE")
        if has(r"\bobjects?\b|\bdoors?\b|\bwindows?\b|\bweapons?\b"):
            add_entity("object", "OBJ")
        if has(r"\bspaces?\b|\bunoccupied\s+spaces?\b|\barea\b"):
            add_entity("space", "SPC")
        return tuple(organs[:limit])

    if tag in {"summoning", "shapechanging"} and has(r"\bunoccupied\s+spaces?\b"):
        add_entity("space", "SPC")
        return tuple(organs[:limit])

    objectish_target = bool(
        has(r"\bcorpses?\b")
        or has(r"\b(?:object|objects|door|window|gate|chest|entryway)\b")
        or has(r"\bmagical\s+effects?\b")
        or has(r"\b(?:weapon|weapons)\b")
        or has(r"\b(?:surface|surfaces)\b")
        or has(r"\bunoccupied\s+spaces?\b")
    )
    mixed_creature_target = bool(
        has(r"\bcreatures?\s*(?:,|or)\s*(?:an?\s+)?(?:objects?|magical\s+effects?)\b")
        or has(r"\bobjects?\s*(?:,|or)\s*(?:an?\s+)?creatures?\b")
        or has(r"\bwilling\s+creatures?\b")
        or has(r"\bunwilling\s+creatures?\b")
    )

    entity = _extract_target_entity(text)
    if entity:
        add_entity(entity)
    elif has(r"\bcreatures?\b") and (not objectish_target or mixed_creature_target):
        add_entity("creature", "CRE")

    if has(r"\bwilling\s+creatures?\b"):
        add_entity("willing", "WIL")
    if has(r"\bunwilling\s+creatures?\b"):
        add_entity("unwilling", "UNW")

    if has(r"\bcorpses?\b"):
        add_entity("corpse", "CRP")
    if has(r"\b(?:object|objects|door|window|gate|chest|entryway)\b"):
        add_entity("object", "OBJ")
    if has(r"\bmagical\s+effects?\b"):
        add_entity("magical_effect", "FX")
    if has(r"\b(?:weapon|weapons)\b"):
        add_entity("weapon", "WPN")
    if has(r"\b(?:surface|surfaces)\b"):
        add_entity("surface", "SURF")
    if has(r"\bunoccupied\s+spaces?\b"):
        add_entity("space", "SPC")
    if not organs and has(r"\btarget\b"):
        add_entity("generic_target", "TGT")

    return tuple(organs[:limit])


def _ft_numbers(text: str) -> list[str]:
    values: list[str] = []
    for match in re.finditer(
        r"\b(\d[\d,]*)\s*(?:feet|foot|ft)\b|\b(\d[\d,]*)[- ]foot\b",
        text,
        re.IGNORECASE,
    ):
        value = (match.group(1) or match.group(2) or "").replace(",", "")
        if value and value not in values:
            values.append(value)
    return values


def _first_ft(text: str) -> str:
    values = _ft_numbers(text)
    return values[0] if values else ""


def _target_constraint_organs(spell: Any, range_value: str, limit: int = 10) -> tuple[OrganSpec, ...]:
    text = _description_before_scaling(spell)
    context = _target_context(text)
    low = context.casefold()
    full_low = text.casefold()
    organs: list[OrganSpec] = []

    def add(kind: str, value: str, skin: bool = False) -> None:
        _append_unique_organ(organs, OrganSpec(kind, value, skin=skin))

    if re.search(
        r"\b(?:you|caster)\s+can\s+see\b|\bthat\s+you\s+can\s+see\b|\bwithin\s+(?:line\s+of\s+)?sight\b",
        low,
    ) or re.search(
        r"\b(?:target|targets|choose|creature|object|point|space|area)\b[^.]{0,120}\byou\s+can\s+see\b",
        full_low,
    ):
        if range_value and re.fullmatch(r"\d+ft", range_value.casefold()):
            add("vision", f"vision{range_value}")
        else:
            add("vision", "vision")
    if re.search(r"\bcan\s+hear\s+you\b|\bthat\s+can\s+hear\b|\bif\s+.*\bhear\b", full_low):
        add("sense", "HEAR")
    if re.search(r"\bwilling\s+creatures?\b|\bwilling\s+target\b", full_low):
        add("target", get_symbol("entity", "willing", "WIL"))
    if re.search(r"\bunwilling\s+creatures?\b|\bunwilling\s+target\b", full_low):
        add("target", get_symbol("entity", "unwilling", "UNW"))
    if re.search(r"\bfriendly\s+to\s+you\b", low):
        add("target", "FRIEND")
    if re.search(r"\bcharmed\s+by\s+you\b", low):
        add("condition", get_symbol("condition", "charmed", "CHM"))
    if re.search(r"\bnot\s+(?:being\s+)?worn\s+or\s+carried\b|\bisn't\s+being\s+worn\s+or\s+carried\b", full_low):
        if re.search(r"\bobjects?\b", full_low):
            add("target", get_symbol("entity", "object", "OBJ"))
        if re.search(r"\bweapons?\b", full_low):
            add("target", get_symbol("entity", "weapon", "WPN"))
        add("constraint", "NOTCARRY")
    if re.search(r"\bnonmagical\b", full_low):
        if re.search(r"\bobjects?\b", full_low):
            add("target", get_symbol("entity", "object", "OBJ"))
        if re.search(r"\bweapons?\b", full_low):
            add("target", get_symbol("entity", "weapon", "WPN"))
        add("constraint", "NOMAG")

    size_order = {
        "tiny": "Tiny",
        "small": "Small",
        "medium": "Medium",
        "large": "Large",
        "huge": "Huge",
        "gargantuan": "Garg",
    }
    m = re.search(r"\b(tiny|small|medium|large|huge|gargantuan)\s+or\s+smaller\b", full_low)
    if m:
        add("size", f"SZ<={size_order[m.group(1)]}")
    m = re.search(r"\bsize\s+(large|huge|medium)\b", full_low)
    if m:
        add("size", f"SZ={size_order[m.group(1)]}")
    if re.search(r"\bliving\s+creature\b", low):
        add("constraint", "LIVING")
    if re.search(r"\bdead\b|\bcorpse\b", low):
        add("constraint", "DEAD")
    return tuple(organs[:limit])


def _damage_types_in_text(text: str) -> list[str]:
    found: list[str] = []
    low = text.casefold()
    for damage_type in _DAMAGE_TYPE_WORDS:
        if re.search(rf"\b{re.escape(damage_type)}\b", low):
            found.append(damage_type)
    return found


def _typed_property_organs(text: str, keyword_pattern: str, kind: str, prefix: str, limit: int = 4) -> list[OrganSpec]:
    organs: list[OrganSpec] = []
    for match in re.finditer(keyword_pattern, text, re.IGNORECASE):
        window = text[match.start():match.start() + 180]
        types = _damage_types_in_text(window)
        if not types:
            types = _damage_types_in_text(text[max(0, match.start() - 80):match.start() + 120])
        if types:
            for damage_type in types[:3]:
                organs.append(OrganSpec(kind, f"{prefix}:{damage_type}"))
        else:
            organs.append(OrganSpec(kind, prefix))
        if len(organs) >= limit:
            break
    return organs[:limit]


def _roll_modifier_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(value: str) -> None:
        if not any(organ.value == value for organ in organs):
            organs.append(OrganSpec("roll_mod", value))

    def suffix(window: str) -> str:
        bits: list[str] = []
        if re.search(r"\battack rolls?\b|\bweapon attacks?\b|\bspell attacks?\b", window):
            bits.append("ATK")
        if re.search(r"\bsaving throws?\b|\bsaves?\b", window):
            bits.append("SV")
        if re.search(r"\bability checks?\b|\bchecks?\b", window):
            bits.append("CHK")
        for word, symbol in (
            ("strength", "STR"),
            ("dexterity", "DEX"),
            ("constitution", "CON"),
            ("intelligence", "INT"),
            ("wisdom", "WIS"),
            ("charisma", "CHA"),
        ):
            if re.search(rf"\b{word}\b[^.{{}}]{{0,24}}\b(?:saving throws?|saves?|checks?)\b", window):
                bits.append(symbol)
        if not bits:
            return ""
        return ":" + "+".join(bits)

    for word, prefix in (("advantage", "ADV"), ("disadvantage", "DIS")):
        for match in re.finditer(rf"\b{word}\b", low):
            window = low[max(0, match.start() - 80):match.start() + 120]
            add(prefix + suffix(window))
            break
    return organs


def _movement_detail_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(value: str) -> None:
        _append_unique_organ(organs, OrganSpec("move", value))

    if "difficult terrain" in low:
        _append_unique_organ(organs, OrganSpec("terrain", "DT"))
    if re.search(r"\bflying\s+speed\b|\bfly\s+speed\b|\bgains?\s+.*\bfly\b", low):
        add("FLY")
    if re.search(r"\bswimming\s+speed\b|\bswim\s+speed\b", low):
        add("SWIM")
    if re.search(r"\bswimming\s+speed\s+equal\s+to\s+(?:your\s+)?walking\s+speed\b", low):
        add("SWIM=WALK")
    if re.search(r"\bclimbing\s+speed\b|\bclimb\s+speed\b", low):
        add("CLIMB")
    if re.search(r"\bclimbing\s+speed\s+equal\s+to\s+(?:your\s+)?walking\s+speed\b", low):
        add("CLIMB=WALK")
    if re.search(r"\bflying\s+speed\s+equal\s+to\s+(?:your\s+)?walking\s+speed\b", low):
        add("FLY=WALK")
    if re.search(r"\bburrowing\s+speed\b|\bburrow\s+speed\b", low):
        add("BURROW")

    patterns = (
        (r"\bspeed\s+(?:is\s+)?(?:reduced|decreased)\s+by\s+(\d+)\s*(?:feet|foot|ft)\b", "MV-{}ft"),
        (r"\bspeed\s+(?:is\s+)?(?:increased|increases)\s+by\s+(\d+)\s*(?:feet|foot|ft)\b", "MV+{}ft"),
        (r"\b(?:flying|swimming|climbing|walking|burrowing)\s+speed\s+of\s+(\d+)\s*(?:feet|foot|ft)\b", "MV={}ft"),
        (r"\bhas\s+a\s+speed\s+of\s+(\d+)\s*(?:feet|foot|ft)\b", "MV={}ft"),
        (r"\bspeed\s+can\s+be\s+no\s+higher\s+than\s+(\d+)\s*(?:feet|foot|ft)\b", "MV<={}ft"),
        (r"\bspeed[^.]{0,50}\bno\s+higher\s+than\s+(\d+)\s*(?:feet|foot|ft)\b", "MV<={}ft"),
        (r"\bpushed?\s+(?:up\s+to\s+)?(\d+)\s*(?:feet|foot|ft)\b", "push{}ft"),
        (r"\bpulled?\s+(?:up\s+to\s+)?(\d+)\s*(?:feet|foot|ft)\b", "pull{}ft"),
        (r"\bpull\s+[^.]{0,60}?\s+up\s+to\s+(\d+)\s*(?:feet|foot|ft)\b", "pull{}ft"),
        (r"\bmove\s+[^.]{0,60}?\s+up\s+to\s+(\d+)\s*(?:feet|foot|ft)\b", "MV{}ft"),
        (r"\bmove\s+[^.]{0,100}?\bwithin\s+(\d+)\s*(?:feet|foot|ft)\b", "MV{}ft"),
        (r"\btoward\s+[^.]{0,100}?\bwithin\s+(\d+)\s*(?:feet|foot|ft)\b", "MV{}ft"),
        (r"\buse\s+(\d+)\s*(?:feet|foot|ft)\s+of\s+movement\b", "MV{}ft"),
        (r"\bmove\s+at\s+least\s+(\d+)\s*(?:feet|foot|ft)\b", "MV>={}ft"),
        (r"\bmoves?\s+(\d+)\s*(?:feet|foot|ft)\b", "MV{}ft"),
        (r"\bmoves?\s+within\s+(\d+)\s*(?:feet|foot|ft)\b", "MV{}ft"),
    )
    for pattern, template in patterns:
        for match in re.finditer(pattern, low):
            add(template.format(match.group(1)))
    if re.search(r"\bspeed\s+is\s+halved\b|\bspeed\s+halved\b", low):
        add("MV/2")
    if not organs and re.search(r"\bspeed\b|\bmove(?:s|ment)?\b|\bpushed?\b|\bpulled?\b", low):
        add("MV")
    return organs[:8]


def _light_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(value: str) -> None:
        _append_unique_organ(organs, OrganSpec("light", value))

    for match in re.finditer(r"\bbright\s+light\b[^.]{0,80}?(\d+)\s*(?:feet|foot|ft)\b", low):
        add(f"bright{match.group(1)}ft")
    for match in re.finditer(r"\bdim\s+light\b[^.]{0,80}?(\d+)\s*(?:feet|foot|ft)\b", low):
        add(f"dim{match.group(1)}ft")
    if not organs and re.search(r"\bbright\s+light\b|\bdim\s+light\b|\bsheds?\s+light\b", low):
        add("LIGHT")
    return organs[:4]


def _sense_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(value: str) -> None:
        _append_unique_organ(organs, OrganSpec("sense", value))

    for sense, token in (
        ("darkvision", "darkvision"),
        ("blindsight", "blindsight"),
        ("truesight", "truesight"),
        ("tremorsense", "tremorsense"),
    ):
        if sense in low:
            m = re.search(rf"\b{sense}\b[^.]{{0,80}}?(\d+)\s*(?:feet|foot|ft)\b", low)
            add(f"{token}{m.group(1)}ft" if m else token)
    if re.search(r"\bsee\s+invisible\b|\bsee\s+invisibility\b", low):
        add("SEEINV")
    if re.search(r"\bsee\s+through\b|\blook\s+through\b|\bthrough\s+.*\beyes\b", low):
        add("SHAREVISION")
    return organs[:5]


def _barrier_and_environment_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        _append_unique_organ(organs, OrganSpec(kind, value))

    if re.search(r"\bheavily\s+obscured\b", low):
        add("obscure", "HOBSC")
    if re.search(r"\blightly\s+obscured\b", low):
        add("obscure", "LOBSC")
    if re.search(r"\bobscures?\b", low) and not any(o.kind == "obscure" for o in organs):
        add("obscure", "OBSC")
    if re.search(r"\bcover\b", low):
        add("cover", "COVER")
    if re.search(r"\bbarrier\b", low):
        add("barrier", "BAR")
    if re.search(r"\bwall\b", low):
        add("barrier", "WALL")
    if re.search(r"\bblocked\b|\bblocks\b|\bcan't\s+pass\s+through\b|\bcannot\s+pass\s+through\b", low):
        add("barrier", "BLOCK")
    if re.search(r"\bpass\s+through\b|\bpasses?\s+through\b|\bmove\s+through\b", low):
        add("barrier", "PASS")
    if re.search(r"\bsilence\b|\bsilent\b|\bno\s+sound\b", low):
        add("sound", "SIL")
    if re.search(r"\bignite(?:s|d)?\b|\bflammable\b|\bcatches?\s+fire\b", low):
        add("ignite", "IGNITE")
    if re.search(r"\bextinguish(?:es|ed)?\b|\bput\s+out\s+fire\b", low):
        add("extinguish", "EXT")
    return organs[:8]


def _teleport_and_language_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        _append_unique_organ(organs, OrganSpec(kind, value))

    if re.search(r"\bteleport\b|\btransported?\b", low):
        add("teleport", "TP")
    if re.search(r"\benter\s+a\s+tree\b|\bmove\s+from\s+inside\s+it\s+to\s+inside\s+another\s+tree\b", low):
        add("teleport", "TP")
        m = re.search(r"\banother\s+tree\b[^.]{0,80}\bwithin\s+(\d+)\s*(?:feet|foot|ft)\b", low)
        if m:
            add("teleport", f"TP{m.group(1)}ft")
    if re.search(r"\bplane\s+of\s+existence\b|\banother\s+plane\b", low):
        add("plane", "PLANE")
    if re.search(r"\bportal\b|\bgate\b", low):
        add("teleport", "PORTAL")
    if re.search(r"\bbanish(?:ed|es)?\b|\bdemiplane\b", low):
        add("teleport", "BANISH")
    positive_speak = bool(re.search(r"\bspeak\b", low)) and not bool(
        re.search(r"\b(?:can'?t|cannot)\b[^.]{0,100}\bspeak\b", low)
    )
    positive_understand = bool(re.search(r"\bunderstand\b", low)) and not bool(
        re.search(r"\b(?:can'?t|cannot)\b[^.]{0,100}\bunderstand\b", low)
    )
    positive_read = bool(re.search(r"\bread\b|\bwriting\b|\bscript\b", low)) and not bool(
        re.search(r"\b(?:can'?t|cannot)\b[^.]{0,100}\bread\b", low)
    )
    if re.search(r"\blanguage\b", low) and (positive_speak or positive_understand or positive_read):
        add("lang", "LANG")
    if positive_speak:
        add("lang", "SPEAK")
    if positive_understand:
        add("lang", "UNDER")
    if positive_read:
        add("lang", "READ")
    if re.search(r"\btelepathic(?:ally)?\b|\btelepathy\b", low):
        add("telepathy", "TELE")
    if re.search(r"\bmessage\b", low):
        add("communication", "MSG")
    return organs[:8]


def _command_and_end_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        _append_unique_organ(organs, OrganSpec(kind, value))

    if re.search(r"\bobey\b", low):
        add("command", "OBEY")
    if re.search(r"\bcommand\b|\bverbal\s+command\b|\bmentally\s+command\b", low):
        add("command", "CMD")
    if re.search(r"\bcontrol\b", low):
        add("control", "CONTROL")
    if re.search(r"\bspell\s+ends?\s+if\b|\bends?\s+early\b", low):
        add("end", "END")
    for match in re.finditer(r"\b(?:move|moved)\s+more\s+than\s+(\d+)\s*(?:feet|foot|ft)\b", low):
        add("end", f"END>{match.group(1)}ft")
    for match in re.finditer(r"\bmove\s+to\s+a\s+place\s+more\s+than\s+(\d[\d,]*)\s*(?:feet|foot|ft)\b", low):
        add("end", f"END>{match.group(1).replace(',', '')}ft")
    if re.search(r"\bdestroyed\b|\bdrops?\s+to\s+0\s+hit\s+points\b", low):
        add("end", "DESTROY")
    if re.search(r"\buntil\s+you\b|\buntil\s+the\s+target\b", low):
        add("end", "UNTIL")
    return organs[:6]


def _entity_rule_symbols(window: str) -> list[str]:
    low = window.casefold()
    symbols: list[str] = []

    def add(value: str) -> None:
        if value and value not in symbols:
            symbols.append(value)

    if re.search(r"\bshapechangers?\b", low):
        add("SHCH")
    if re.search(r"\bmagic items?\b|\bmagical items?\b", low):
        add("MAGITEM")
    if re.search(r"\bcreatures?\s+with\s+0\s+hit\s+points?\b|\b0\s+hit\s+points?\b", low):
        add("0LIFE")
    if re.search(r"\btarget\b", low):
        add(get_symbol("entity", "generic_target", "TGT"))
    if re.search(r"\bindividuals?\b|\bcreatures?\s+you\s+specify\b", low):
        add("SPEC")
    if re.search(r"\bwater\s+elementals?\b", low):
        add(_entity_symbol("elemental"))
    for word in _ENTITY_WORDS:
        if re.search(rf"\b{re.escape(word)}s?\b", low):
            add(_entity_symbol(word))
    if not symbols and re.search(r"\bcreatures?\b", low):
        add(get_symbol("entity", "creature", "CRE"))
    if not symbols and re.search(r"\bobjects?\b", low):
        add(get_symbol("entity", "object", "OBJ"))
    if not symbols and re.search(r"\bitems?\b", low):
        add(get_symbol("entity", "object", "OBJ"))
    return symbols


def _clause_before(sentence: str, index: int) -> str:
    prefix = sentence[:max(0, index)]
    parts = re.split(r"[,;:]|\bbut\b", prefix, flags=re.IGNORECASE)
    return parts[-1] if parts else prefix


def _clause_after(sentence: str, index: int) -> str:
    suffix = sentence[max(0, index):]
    parts = re.split(r"[,;:]|\bbut\b", suffix, maxsplit=1, flags=re.IGNORECASE)
    return parts[0] if parts else suffix


def _no_effect_symbols(sentence: str) -> list[str]:
    if re.search(r"\bcan'?t\s+understand\b|\bcannot\s+understand\b", sentence, re.IGNORECASE):
        return ["NO_UNDER"]
    if re.search(r"\bimmune\s+to\s+being\s+charmed\b", sentence, re.IGNORECASE):
        symbols = _entity_rule_symbols(sentence)
        return [*symbols, "IMMCHM"]
    for match in re.finditer(r"\b(?:has no effect on|no effect on)\b", sentence, re.IGNORECASE):
        symbols = _entity_rule_symbols(_clause_after(sentence, match.end()))
        if symbols:
            return symbols
    for match in re.finditer(r"\b(?:aren'?t affected|isn'?t affected|unaffected)\b", sentence, re.IGNORECASE):
        symbols = _entity_rule_symbols(_clause_before(sentence, match.start()))
        if symbols:
            return symbols
    return _entity_rule_symbols(sentence)


def _roll_clause_symbols(sentence: str, index: int) -> list[str]:
    clause = _clause_before(sentence, index)
    symbols = _entity_rule_symbols(clause)
    if symbols:
        return symbols
    return _entity_rule_symbols(sentence[max(0, index - 100):index + 40])


def _action_code(window: str) -> str:
    low = window.casefold()
    if re.search(r"\bbonus\s+action\b", low):
        return "BA"
    if re.search(r"\breaction\b", low):
        return "REA"
    if re.search(r"\baction\b", low):
        return "ACT"
    return "ACT"


def _action_payload(window: str) -> str:
    low = window.casefold()
    payloads: list[str] = []
    checks = (
        (r"\bcommand\b|\border\b", "CMD"),
        (r"\bmove\b|\bmovement\b|\bspeed\b", "MV"),
        (r"\battack\b|\bhit\b", "ATK"),
        (r"\bcheck\b|\bcontest\b", "CHK"),
        (r"\bsaving throw\b|\bsave\b", "SV"),
        (r"\bdismiss\b|\bend this spell\b|\bend the spell\b", "DISMISS"),
        (r"\brevert\b|\breturn\b", "REVERT"),
        (r"\btransform\b|\bchange\b", "TR"),
        (r"\bheal\b|\bregain\b|\brestore\b", "HEAL"),
        (r"\bdamage\b", "D"),
        (r"\binteract\b|\buse\b", "USE"),
    )
    for pattern, token in checks:
        if re.search(pattern, low) and token not in payloads:
            payloads.append(token)
    return "+".join(payloads[:3]) if payloads else "USE"


def _mechanic_clause_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        _append_unique_organ(organs, OrganSpec(kind, value))

    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text)
        if sentence.strip()
    ]

    for sentence in sentences:
        slow = sentence.casefold()
        if re.search(r"\baren'?t affected\b|\bisn'?t affected\b|\bcan'?t be affected\b|\bcannot be affected\b|\bunaffected\b|\bhas no effect on\b|\bno effect on\b", slow):
            symbols = _no_effect_symbols(sentence)
            if not symbols:
                symbols = ["NOFX"]
            for symbol in symbols:
                add("exception", f"NOFX:{symbol}")
        if re.search(r"\bspell has no effect\b|\bthe spell has no effect\b", slow):
            add("exception", "NOFX")
        if re.search(r"\bspell fails\b|\bcasting is (?:wasted|lost)\b|\bthe casting is (?:wasted|lost)\b", slow):
            add("exception", "FAIL")
        if re.search(r"\bdoesn'?t make a saving throw\b|\bdoes not make a saving throw\b|\bwithout a saving throw\b", slow):
            add("save_rule", "NOSV")

        dis_match = re.search(r"\bwith disadvantage\b|\bhas disadvantage\b|\bmake[s]? .*? with disadvantage\b", slow)
        if dis_match:
            prefix = "+".join(_roll_clause_symbols(sentence, dis_match.start())[:3])
            suffix = "SV" if re.search(r"\bsaving throw\b|\bsave\b", slow) else "ATK" if re.search(r"\battack\b", slow) else "CHK" if re.search(r"\bcheck\b", slow) else ""
            add("roll_rule", f"{prefix + ':' if prefix else ''}DIS{suffix}")
        adv_match = re.search(r"\bwith advantage\b|\bhas advantage\b|\bmake[s]? .*? with advantage\b", slow)
        if adv_match:
            prefix = "+".join(_roll_clause_symbols(sentence, adv_match.start())[:3])
            suffix = "SV" if re.search(r"\bsaving throw\b|\bsave\b", slow) else "ATK" if re.search(r"\battack\b", slow) else "CHK" if re.search(r"\bcheck\b", slow) else ""
            add("roll_rule", f"{prefix + ':' if prefix else ''}ADV{suffix}")

        if re.search(r"\bcan'?t take reactions?\b|\bcannot take reactions?\b", slow):
            add("action_rule", "NO:REA")
        if re.search(r"\bcan'?t cast spells?\b|\bcannot cast spells?\b", slow):
            add("action_rule", "NO:CST")
        if re.search(r"\bspells?\s+can'?t\s+be\s+cast\b|\bspells?\s+cannot\s+be\s+cast\b", slow):
            add("action_rule", "NO:CST")
        if re.search(r"\bcan'?t speak\b|\bcannot speak\b", slow):
            add("action_rule", "NO:SPEAK")
        if re.search(r"\bcan'?t move\b|\bcannot move\b", slow):
            add("action_rule", "NO:MV")
        if re.search(r"\bcan'?t activate magic items?\b|\bcannot activate magic items?\b", slow):
            add("action_rule", "NO:MAGITEM")
        if re.search(r"\bcan'?t understand language\b|\bcannot understand language\b", slow):
            add("action_rule", "NO:UNDER")
        if re.search(r"\bcan'?t communicate\b|\bcannot communicate\b", slow):
            add("action_rule", "NO:COMM")
        if re.search(r"\b(?:can'?t|cannot)\b", slow):
            if re.search(r"\bactivate\s+magic\s+items?\b", slow):
                add("action_rule", "NO:MAGITEM")
            if re.search(r"\bunderstand\s+language\b", slow):
                add("action_rule", "NO:UNDER")
            if re.search(r"\bcommunicate\b", slow):
                add("action_rule", "NO:COMM")
        if re.search(r"\bcan'?t become diseased\b|\bcannot become diseased\b", slow):
            add("immunity", "IMM:DISEASE")
        if re.search(r"\bcan\s+understand\s+you\b|\bthat\s+understands?\s+you\b", slow):
            add("target_constraint", "UNDER")
        if re.search(r"\bcommunicate\b[^.]{0,80}\bdon'?t\s+share\s+a\s+common\s+language\b|\bcommunicate\b[^.]{0,80}\bwithout\s+sharing\s+a\s+language\b", slow):
            add("communication_rule", "COMM:NO_LANG")
        if re.search(r"\bdoesn'?t need food\b|\bdoes not need food\b", slow):
            add("need_rule", "NO:FOOD")
        if re.search(r"\bdoesn'?t need .*air\b|\bdoes not need .*air\b|\bdoesn'?t need to breathe\b", slow):
            add("need_rule", "NO:AIR")
        if re.search(r"\bbreathe underwater\b|\bcan breathe water\b|\bcan breathe both air and water\b", slow):
            add("need_rule", "BREATHE:WATER")
        if re.search(r"\bdoesn'?t age\b|\bdoes not age\b", slow):
            add("need_rule", "NO:AGE")

        if re.search(r"\buse (?:your|its|an|a) (?:bonus action|reaction|action)\b|\bas (?:a|an) (?:bonus action|reaction|action)\b", slow):
            add("action", f"{_action_code(sentence)}:{_action_payload(sentence)}")
        if re.search(r"\bmust use (?:its|their|your)?\s*(?:action|movement|reaction)\b", slow):
            if "movement" in slow:
                add("action", "MUST:MV")
            elif "reaction" in slow:
                add("action", "MUST:REA")
            else:
                add("action", "MUST:ACT")
        if re.search(r"\bmust choose\b[^.]{0,120}\b(?:move|action|bonus action|reaction)\b", slow):
            parts: list[str] = []
            if re.search(r"\bmove\b|\bmovement\b", slow):
                parts.append("MV")
            if re.search(r"\baction\b", slow):
                parts.append("ACT")
            if re.search(r"\bbonus action\b", slow):
                parts.append("BA")
            if re.search(r"\breaction\b", slow):
                parts.append("REA")
            if parts:
                add("action", "CH:" + "+".join(dict.fromkeys(parts)))

    for match in re.finditer(r"\bcritical hit if[^.]{0,80}?\bd20\b[^.]{0,40}?\b(\d+)\s+or higher\b", low):
        add("crit", f"CRIT>={match.group(1)}")
    for match in re.finditer(r"\bnumber on the d20 is\s+(\d+)\s+or higher\b", low):
        add("crit", f"CRIT>={match.group(1)}")
    if re.search(r"\bautomatically miss(?:es)?\b|\bautomatically fails?\b", low):
        add("auto", "AUTOF")
    if re.search(r"\bautomatically hit(?:s)?\b|\bautomatically succeeds?\b", low):
        add("auto", "AUTOS")
    if re.search(r"\bmaximum damage\b|\bdeals maximum damage\b", low):
        add("amount_rule", "MAXD")
    if re.search(r"\bmaximum number of hit points\b|\bmaximum hit points possible\b", low):
        add("amount_rule", "MAXHEAL")
    if re.search(r"\bsame damage is dealt\b|\bsame amount of damage\b", low):
        add("link", "LINK:D")
    if re.search(r"\bsame number of hit points\b|\bsame amount of hit points\b", low):
        add("link", "LINK:LIFE")
    if re.search(r"\bforcing a reroll\b|\bforce the reroll\b|\breroll\b", low):
        add("roll_rule", "REROLL")
    if re.search(r"\bchoose whether to use the reroll or the original roll\b", low):
        add("choice_rule", "CH:REROLL")
    if re.search(r"\bexcess damage carries over\b", low):
        add("damage_rule", "EXCESSD")
    if re.search(r"\bassumes? the hit points of\b|\bhit points of its new form\b", low):
        add("hp_rule", "LIFE=FORM")
    if re.search(r"\bgame statistics\b[^.]{0,80}\breplaced\b|\bstatistics are replaced\b", low):
        add("stat_rule", "STAT=FORM")
    if re.search(r"\bretains? (?:its|their) alignment\b|\bretains? .* mental ability scores\b", low):
        add("stat_rule", "RET:MENTAL")
    if re.search(r"\bmust obey\b|\bobeys? your verbal commands?\b", low):
        add("command", "OBEY")
    if re.search(r"\bweapon is magic\b|\bweapon counts as magical\b|\bnatural weapon is magic\b|\bbecomes?\s+(?:a\s+)?magic\s+weapon\b", low):
        add("weapon_rule", "WPN:MAGIC")
    if re.search(r"\bproficient with\b|\bproficiency with\b", low):
        add("prof_rule", "PROF")
    if re.search(r"\bif you issue no commands\b", low):
        add("command", "NOCMD")
    if re.search(r"\bcontinues? to follow\b|\buntil its task is complete\b", low):
        add("command", "CMD:CONT")
    if re.search(r"\beither creature can willingly fail\b|\bcan willingly fail\b", low):
        add("save_rule", "WILFAILSV")
    if re.search(r"\bif either save succeeds\b[^.]{0,80}\bno effect\b", low):
        add("save_rule", "ANYS:NOFX")
    if re.search(r"\bif both saves fail\b", low):
        add("save_rule", "ALLF")
    for dc_match in re.finditer(r"\bDC\s*(\d+)\s+(?:Strength|Dexterity|Constitution|Intelligence|Wisdom|Charisma)\s+saving\s+throw\b", text, re.IGNORECASE):
        add("save_rule", f"DC{dc_match.group(1)}")

    return organs


def _rule_amount(value: str) -> str:
    value = _normalise_text_dice(_clean(value)).casefold()
    replacements = (
        (r"\byour\s+spellcasting\s+ability\s+modifier\b", "MOD"),
        (r"\bspellcasting\s+ability\s+modifier\b", "MOD"),
        (r"\byour\s+proficiency\s+bonus\b", "PROF"),
        (r"\bproficiency\s+bonus\b", "PROF"),
        (r"\byour\s+hit\s+point\s+maximum\b", "MAXLIFE"),
        (r"\bhit\s+point\s+maximum\b", "MAXLIFE"),
        (r"\bthe\s+damage\s+taken\b", "D"),
        (r"\bthe\s+damage\s+dealt\b", "D"),
        (r"\bthe\s+total\b", "TOTAL"),
        (r"\bhalf\b", "1/2"),
    )
    for pattern, replacement in replacements:
        value = re.sub(pattern, replacement, value, flags=re.IGNORECASE)
    value = re.sub(r"\s+", "", value)
    value = re.sub(r"[^a-zA-Z0-9+\-*/=]", "", value)
    return value.upper()[:28]


def _health_rule_organs(text: str) -> list[OrganSpec]:
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        _append_unique_organ(organs, OrganSpec(kind, value))

    amount = r"(?:\d+d\d+(?:\s*[+]\s*(?:\d+|(?:your\s+)?spellcasting\s+ability\s+modifier))?|\d+|the\s+total|your\s+spellcasting\s+ability\s+modifier)"
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        slow = sentence.casefold()
        if re.search(r"\btemporary\s+hit\s+points?\s+equal\s+to\s+the\s+hit\s+points?\s+of\s+its\s+new\s+form\b", slow):
            add("temp_life", "TLIFE+FORM:LIFE")
            continue
        if re.search(r"\bgains?\s+half\s+the\s+total\s+as\s+temporary\s+hit\s+points?\b", slow):
            add("temp_life", "TLIFE+D/2")
            continue
        temp = re.search(rf"\b(?:gain|gains|have|has|receives?)\s+({amount})\s+temporary\s+hit\s+points?\b", sentence, re.IGNORECASE)
        if not temp:
            temp = re.search(rf"\btemporary\s+hit\s+points?\s+equal\s+to\s+({amount})\b", sentence, re.IGNORECASE)
        if temp:
            add("temp_life", f"TLIFE={_rule_amount(temp.group(1))}")
        elif "temporary hit point" in slow:
            add("temp_life", "TLIFE")

        increase = re.search(rf"\bhit\s+point\s+maximum\s+and\s+current\s+hit\s+points?\s+increase\s+by\s+({amount})\b", sentence, re.IGNORECASE)
        if increase:
            value = _rule_amount(increase.group(1))
            add("max_life", f"MAXLIFE+{value}")
            add("life", f"LIFE+{value}")
        max_increase = re.search(rf"\bhit\s+point\s+maximum\s+(?:also\s+)?increases?\s+by\s+({amount})\b", sentence, re.IGNORECASE)
        if max_increase and not increase:
            add("max_life", f"MAXLIFE+{_rule_amount(max_increase.group(1))}")
        reduced = re.search(r"\bhit\s+point\s+maximum\s+(?:is\s+)?reduced(?:\s+for\s+[^,.]{1,28})?\s+by\s+([^,.;]{1,48})", sentence, re.IGNORECASE)
        if reduced:
            add("max_life", f"MAXLIFE-{_rule_amount(reduced.group(1)) or 'D'}")
        restored = re.search(r"\bhit\s+point\s+maximum\s+(?:is\s+)?(?:restored|increases?)\s+by\s+([^,.;]{1,48})", sentence, re.IGNORECASE)
        if restored and not increase:
            add("max_life", f"MAXLIFE+{_rule_amount(restored.group(1))}")

        if re.search(r"\bhit\s+point\s+maximum\s+can'?t\s+be\s+reduced\b|\bhit\s+point\s+maximum\s+cannot\s+be\s+reduced\b", slow):
            add("max_life", "NO:MAXLIFE-")
        if re.search(r"\beffect\s+reducing\s+(?:the\s+target'?s\s+)?hit\s+point\s+maximum\b", slow):
            add("max_life", "REMOVE:MAXLIFE-")
        if re.search(r"\bhit\s+point\s+maximum\s+(?:to\s+)?return\s+to\s+normal\b", slow):
            add("max_life", "MAXLIFE=NORMAL")
        if re.search(r"\brestored\s+to\s+(?:its|their|the)\s+hit\s+point\s+maximum\b", slow):
            add("life", "LIFE=MAXLIFE")
        if re.search(r"\bhit\s+points?\s+equal\s+to\s+(?:your|its|their|the)\s+hit\s+point\s+maximum\b", slow):
            add("life", "LIFE=MAXLIFE")
        if re.search(r"\bhalf\s+(?:the|its|their)\s+(?:creature'?s\s+)?hit\s+point\s+maximum\b", slow):
            add("max_life", "MAXLIFE=TARGET/2")
        if re.search(r"\bcan'?t\s+regain\s+hit\s+points?\b|\bcannot\s+regain\s+hit\s+points?\b", slow):
            add("heal_rule", "NO:HEAL")
        return_life = re.search(r"\breturns?\s+to\s+life\s+with\s+(\d+)\s+hit\s+points?\b", slow)
        if return_life:
            add("life", f"LIFE={return_life.group(1)}")
        if re.search(r"\bno\s+lower\s+than\s+1\s+hit\s+point\b|\bminimum\s+of\s+1\s+hit\s+point\b", slow):
            add("life", "LIFE>=1")
        if re.search(r"\bhit\s+point\s+maximum\s+and\s+current\s+hit\s+points?\s+are\s+both\s+increased\s+by\s+it\b", slow):
            add("max_life", "MAXLIFE+SAME")
            add("life", "LIFE+SAME")
        if re.search(r"\bstabiliz(?:e|es|ed)\b", slow):
            add("life_state", "STABLE")
        if re.search(r"\breturns?\s+to\s+life\b|\braise(?:s|d)?\s+from\s+the\s+dead\b", slow):
            add("life_state", "REVIVE")
        if re.search(r"\bdrops?\s+to\s+0\s+hit\s+points?\b|\breduced\s+to\s+0\s+hit\s+points?\b|\bleaves?\s+(?:it|the\s+target|the\s+creature)\s+with\s+0\s+hit\s+points?\b", slow):
            add("life_trigger", "LIFE=0")
        if re.search(r"\b(?:touch|target)\s+(?:a\s+)?(?:living\s+)?creature\s+(?:that\s+)?has\s+0\s+hit\s+points?\b", slow):
            add("target_constraint", "TGT:LIFE=0")
        if re.search(r"\bdies?\s+if\s+you\s+die\b|\bif\s+you\s+die[^.]{0,40}\bdies?\b", slow):
            add("life_link", "LINK:DIE")
    return organs


def _damage_rule_organs(text: str) -> list[OrganSpec]:
    organs: list[OrganSpec] = []

    def add(value: str) -> None:
        _append_unique_organ(organs, OrganSpec("damage_rule", value))

    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        slow = sentence.casefold()
        if re.search(r"\btakes?\s+no\s+damage\b|\bprevent(?:s|ed)?\s+(?:all\s+)?(?:the\s+)?damage\b", slow):
            add("D=0")
        reduction = re.search(r"\breduc(?:e|es|ed|ing)\s+(?:the\s+)?damage(?:\s+taken)?\s+by\s+([^,.;]{1,48})", sentence, re.IGNORECASE)
        if reduction:
            add(f"D-{_rule_amount(reduction.group(1))}")
        if re.search(r"\bdamage\s+can'?t\s+be\s+reduced\s+below\s+1\b|\bdamage\s+cannot\s+be\s+reduced\s+below\s+1\b", slow):
            add("D>=1")
        if re.search(r"\bignore(?:s|d)?\s+(?:the\s+target'?s\s+)?resistance\b|\bresistance\s+doesn'?t\s+apply\b", slow):
            add("NO:RES")
        extra = re.search(r"\b(?:extra|additional)\s+(\d+d\d+(?:\s*[+]\s*\d+)?)\s+[^.]{0,32}\bdamage\b", sentence, re.IGNORECASE)
        if extra:
            add(f"D+{_rule_amount(extra.group(1))}")
        less = re.search(r"\b(\d+d\d+|\d+)\s+less\s+damage\b", sentence, re.IGNORECASE)
        if less:
            add(f"D-{_rule_amount(less.group(1))}")
    return organs


def _roll_replacement_organs(text: str) -> list[OrganSpec]:
    organs: list[OrganSpec] = []

    def add(value: str) -> None:
        _append_unique_organ(organs, OrganSpec("roll_rule", value))

    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        replace = re.search(r"\breplace\s+(?:the\s+number\s+)?(?:you|it|the\s+target)\s+roll(?:s)?\s+with\s+(?:a\s+)?(\d+)\b", sentence, re.IGNORECASE)
        if replace:
            add(f"ROLL={replace.group(1)}")
        minimum = re.search(r"\b(?:roll|result)\s+(?:can'?t|cannot)\s+be\s+(?:lower|less)\s+than\s+(\d+)\b", sentence, re.IGNORECASE)
        if minimum:
            add(f"ROLL>={minimum.group(1)}")
        additional = re.search(r"\broll\s+an?\s+additional\s+(d\d+)\b", sentence, re.IGNORECASE)
        if additional:
            add(f"ROLL+1{additional.group(1).lower()}")
            if "choose" in sentence.casefold():
                add("CH:ROLL")
        if re.search(r"\broll\s+twice\b", sentence, re.IGNORECASE):
            add("ROLLx2")
        penalty = re.search(r"\b[?\-]?\s*(\d+)\s+penalty\s+to\s+[^.]{0,80}\brolls?\b", sentence, re.IGNORECASE)
        if penalty:
            add(f"ROLL-{penalty.group(1)}")
        bonus = re.search(r"\bbonus\s+to\s+[^.]{0,80}\brolls?\s+equal\s+to\s+([^,.;]{1,48})", sentence, re.IGNORECASE)
        if bonus:
            add(f"ROLL+{_rule_amount(bonus.group(1))}")
    return organs


def _access_rule_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(value: str) -> None:
        _append_unique_organ(organs, OrganSpec("access_rule", value))

    if re.search(r"\bcan'?t\s+be\s+targeted\s+by\s+(?:any\s+)?divination\b|\bcannot\s+be\s+targeted\s+by\s+(?:any\s+)?divination\b", low):
        add("NO:TGT+DIV")
    elif re.search(r"\bcan'?t\s+be\s+targeted\b|\bcannot\s+be\s+targeted\b", low):
        add("NO:TGT")
    if re.search(r"\bcan'?t\s+enter\b|\bcannot\s+enter\b", low):
        add("NO:ENTER")
    if re.search(r"\bcan'?t\s+pass\s+through\b|\bcannot\s+pass\s+through\b|\bnothing[^.]{0,40}\bcan\s+pass\s+through\b", low):
        add("NO:PASS")
    if re.search(r"\bcan\s+(?:freely\s+|harmlessly\s+)?pass\s+through\b|\bobjects?\s+pass\s+through\b|\bthings\s+can\s+pass\s+through\b", low):
        add("PASS")
    if re.search(r"\bdoesn'?t\s+provoke\s+opportunity\s+attacks?\b|\bwithout\s+provoking\s+opportunity\s+attacks?\b", low):
        add("NO:OA")
    if re.search(r"\bcan'?t\s+willingly\s+move\b|\bcannot\s+willingly\s+move\b", low):
        add("NO:WILMV")
    if re.search(r"\bcan'?t\s+be\s+attacked\s+or\s+otherwise\s+interacted\s+with\b|\bcannot\s+be\s+interacted\s+with\b", low):
        add("NO:INTERACT")
    if re.search(r"\bintangible\b", low):
        add("INTANGIBLE")
    return organs


def _knowledge_rule_organs(text: str) -> list[OrganSpec]:
    organs: list[OrganSpec] = []

    def add(value: str) -> None:
        _append_unique_organ(organs, OrganSpec("knowledge", value))

    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        slow = sentence.casefold()
        reveals = bool(re.search(r"\byou\s+(?:learn|know|sense|determine|identify|become\s+aware)\b|\breveals?\s+to\s+you\b", slow))
        if not reveals:
            continue
        before_count = len(organs)
        if re.search(r"\bpresence\b|\bknow\s+if\b|\bsense\b", slow):
            add("KNOW:PRES")
        if re.search(r"\blocat(?:e|ed|ion)\b|\bwhere\b", slow):
            add("KNOW:LOC")
        if re.search(r"\bdirection\b", slow):
            add("KNOW:DIR")
        if re.search(r"\bschool\s+of\s+magic\b", slow):
            add("KNOW:SCHOOL")
        if re.search(r"\bproperties\b|\bhow\s+to\s+use\b|\battunement\b|\bcharges\b", slow):
            add("KNOW:PROP")
        if re.search(r"\bspells?\b[^.]{0,80}\baffect(?:ing|s|ed)?\b|\bwhat\s+spells?\b", slow):
            add("KNOW:SPELL")
        if re.search(r"\bcreated\s+(?:it|the\s+target)\b|\bcreator\b", slow):
            add("KNOW:CREATOR")
        if re.search(r"\bkind\b|\btype\b|\bnature\b", slow):
            add("KNOW:TYPE")
        if re.search(r"\bthoughts?\b|\bmind\b|\bmemory\b", slow):
            add("KNOW:MIND")
        if re.search(r"\btruth\b|\blie\b|\btruthful\b", slow):
            add("KNOW:TRUTH")
        if re.search(r"\bcondition\b|\bimmune\b|\bresistance\b|\bvulnerab", slow):
            add("KNOW:STAT")
        if len(organs) == before_count:
            add("KNOW")
    if re.search(r"\binstead\s+touch\s+a\s+creature\b", text, re.IGNORECASE):
        add("TGT:OBJ|CRE")
    return organs


def _body_and_equipment_rule_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        _append_unique_organ(organs, OrganSpec(kind, value))

    if re.search(r"\b(?:size\s+increases?|increases?\s+its\s+size)\s+by\s+one\s+category\b|\bone\s+size\s+larger\b", low):
        add("size_rule", "SIZE+1")
    if re.search(r"\b(?:size\s+decreases?|decreases?\s+its\s+size)\s+by\s+one\s+category\b|\bone\s+size\s+smaller\b", low):
        add("size_rule", "SIZE-1")
    if re.search(r"\bsize\s+doubles?\s+in\s+all\s+dimensions\b", low):
        add("size_rule", "SIZE x2")
    if re.search(r"\bsize\s+is\s+halved\s+in\s+all\s+dimensions\b", low):
        add("size_rule", "SIZE/2")
    if re.search(r"\bweight\s+is\s+multiplied\s+by\s+eight\b|\bweight\s+increases?\s+by\s+a\s+factor\s+of\s+eight\b", low):
        add("weight_rule", "WEIGHTx8")
    if re.search(r"\bweight\s+is\s+divided\s+by\s+eight\b|\bweight\s+decreases?\s+by\s+a\s+factor\s+of\s+eight\b|\bweight\s+is\s+reduced\s+to\s+one-eighth\b", low):
        add("weight_rule", "WEIGHT/8")
    if re.search(r"\bcarrying\s+capacity\s+(?:is\s+)?doubles?\b", low):
        add("capacity_rule", "CAPx2")
    if re.search(r"\bequipment[^.]{0,80}\bmelds?\b|\bmelds?\s+into\s+(?:the|its)\s+new\s+form\b", low):
        add("equipment_rule", "EQUIP:MELD")
    if re.search(r"\bequipment[^.]{0,80}\bfalls?\s+to\s+the\s+ground\b|\bdrops?\s+to\s+the\s+ground\b", low):
        add("equipment_rule", "EQUIP:DROP")
    if re.search(r"\beverything\s+it\s+is\s+wearing\s+and\s+carrying\s+changes?\s+size\b|\bweapons?\s+also\s+(?:grow|shrink)\b", low):
        add("equipment_rule", "EQUIP:SIZE")
    if re.search(r"\bcan'?t\s+activate,?\s+wield,?\s+or\s+otherwise\s+benefit\s+from\b|\bcannot\s+benefit\s+from\s+(?:its|the)\s+equipment\b", low):
        add("equipment_rule", "NO:EQUIP")
    if re.search(r"\b(?:change|choose|decide|transform)\b[^.]{0,60}\bappearance\b|\bfacial\s+features\b|\bcoloration\b", low):
        add("appearance_rule", "APP=")
    if re.search(r"\bsound\s+of\s+your\s+voice\b|\bvoice\s+sounds?\b", low):
        add("appearance_rule", "VOICE=")
    return organs


def _resource_and_magic_rule_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        _append_unique_organ(organs, OrganSpec(kind, value))

    word_numbers = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10"}
    use = re.search(r"\buse\s+[^.]{0,60}\bup\s+to\s+(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+times?\b", low)
    if use:
        add("use_rule", f"USE<={word_numbers.get(use.group(1), use.group(1))}")
    if re.search(r"\bonce\s+per\s+round\b", low):
        add("use_rule", "USE<=1/6time")
    if re.search(r"\bno\s+action\s+required\b|\bwithout\s+using\s+an\s+action\b", low):
        add("action", "ACT=0")
    if re.search(r"\bspells?\s+and\s+(?:other\s+)?magical\s+effects?[^.]{0,100}\bsuppressed\b|\bmagic\s+items?[^.]{0,80}\bsuppressed\b", low):
        add("magic_rule", "SUPPRESS:MAGIC")
    if re.search(r"\btime\s+it\s+spends?\s+suppressed\s+counts?\s+against\s+its\s+duration\b", low):
        add("magic_rule", "SUPPRESS+TIME")
    if re.search(r"\bslot\s+expended\b[^.]{0,60}\bconsumed\b", low):
        add("resource_rule", "SLOT:CONSUME")
    if re.search(r"\bteleportation\s+and\s+planar\s+travel\s+fail\b|\bteleportation[^.]{0,60}\bfail\b", low):
        add("magic_rule", "NO:TP+PLANE")
    if re.search(r"\bsummoned\s+creatures?\s+disappear\b|\bcreature\s+or\s+object\s+summoned\s+or\s+created\s+by\s+magic[^.]{0,80}\bwinks?\s+out\b", low):
        add("magic_rule", "SUMMON:OFF")
    if re.search(r"\breappears?\s+once\b|\bceases?\s+to\s+be\s+suppressed\s+as\s+soon\s+as\b", low):
        add("magic_rule", "EXIT:RESTORE")
    if re.search(r"\bexcept\s+those\s+created\s+by\s+an\s+artifact\s+or\s+a\s+deity\b", low):
        add("exception", "NOFX:ART+DEITY")
    if re.search(r"\bdispel\s+magic[^.]{0,80}\bno\s+effect\b", low):
        add("exception", "NOFX:DISPEL")
    if re.search(r"\bdispel(?:led|s)?\b", low):
        add("magic_rule", "REMOVE:MAGIC")
    if re.search(r"\bconcentration\s+is\s+broken\b|\bbreaks?\s+(?:your|the\s+target'?s)\s+concentration\b", low):
        add("concentration_rule", "STOP:CONC")
    if re.search(r"\bdoesn'?t\s+require\s+concentration\b|\bwithout\s+requiring\s+concentration\b", low):
        add("concentration_rule", "NO:CONC")
    return organs


def _stat_repeat_and_end_rule_organs(text: str) -> list[OrganSpec]:
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        _append_unique_organ(organs, OrganSpec(kind, value))

    stats = {
        "strength": "STR",
        "dexterity": "DEX",
        "constitution": "CON",
        "intelligence": "INT",
        "wisdom": "WIS",
        "charisma": "CHA",
    }
    stat_names = "|".join(stats)
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        slow = sentence.casefold()
        for match in re.finditer(
            rf"\b({stat_names})(?:\s+and\s+({stat_names}))?\s+scores?\s+(?:becomes?|is\s+set\s+to)\s+(\d+)\b",
            slow,
        ):
            for name in match.group(1), match.group(2):
                if name:
                    add("stat_rule", f"{stats[name]}={match.group(3)}")
        for match in re.finditer(rf"\b({stat_names})\s+(?:score\s+)?(?:of|becomes?|is)\s+(\d+)\b", slow):
            add("stat_rule", f"{stats[match.group(1)]}={match.group(2)}")

        period = re.search(
            r"\b(?:at\s+the\s+(?:start|end)\s+of\s+)?every\s+(\d[\d,]*)\s*"
            r"(rounds?|minutes?|hours?|days?|weeks?|months?|years?)\b",
            slow,
        )
        if period:
            add("repeat", f"{_seconds_literal(period.group(1), period.group(2))}time+cercle")
        if re.search(r"\brepeat(?:s)?\s+(?:its|their|the)\s+saving\s+throw\b|\bcan\s+repeat\s+the\s+saving\s+throw\b", slow):
            add("repeat", "SV+cercle")

        ended = re.search(r"\b(?:spell|effect)\s+can\s+(?:also\s+)?be\s+ended\s+by\s+([^.;]{1,100})", sentence, re.IGNORECASE)
        if ended:
            names = [
                re.sub(r"[^A-Za-z0-9]+", "", re.sub(r"^\s*(?:and|or)\s+", "", part, flags=re.IGNORECASE).title())
                for part in re.split(r"\s*,\s*|\s+or\s+", ended.group(1), flags=re.IGNORECASE)
            ]
            names = [name for name in names if name]
            if names:
                add("end", "END:" + "+".join(names[:5]))

        if re.search(r"\bidentify\s+its\s+friends\b", slow):
            add("knowledge", "KNOW:FRIEND")
        if re.search(r"\bfollow\s+them\b", slow):
            add("behavior", "FOLLOW")
        if re.search(r"\bprotect\s+them\b", slow):
            add("behavior", "PROTECT")
    return organs


def _constraint_and_counter_organs(text: str) -> list[OrganSpec]:
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        _append_unique_organ(organs, OrganSpec(kind, value))

    low = text.casefold()
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        slow = sentence.casefold()
        separation = re.search(r"\bmust\s+be\s+within\s+(\d+)\s*(?:feet|foot|ft)\s+of\s+each\s+other\b", slow)
        if separation:
            add("target_constraint", f"TGT:SEP<={separation.group(1)}ft")
        if re.search(r"\bcan\s+be\s+targeted\s+only\s+once\b|\bcan\s+be\s+targeted\s+by\s+only\s+one\b", slow):
            add("target_constraint", "TGT<=1")
        if re.search(r"\bcan\s+(?:benefit|use|take\s+this\s+damage)\b[^.]{0,50}\bonly\s+once\b", slow):
            add("use_rule", "USE<=1")
        if re.search(r"\bcan\s+(?:have|use)\s+only\s+one\b[^.]{0,50}\bat\s+a\s+time\b", slow):
            add("use_rule", "ACTIVE<=1")

        if re.search(r"\bmust\s+be\s+outdoors\b|\bmust\s+cast\b[^.]{0,40}\boutdoors\b", slow):
            add("requirement", "REQ:OUTDOOR")
        if re.search(r"\bcast\s+this\s+spell\s+only\s+at\s+night\b|\bonly\s+at\s+night\b", slow):
            add("requirement", "REQ:NIGHT")
        if re.search(r"\bmust\s+have\s+visited\b", slow):
            add("requirement", "REQ:VISITED")
        if re.search(r"\bmust\s+be\s+(?:a\s+place\s+)?(?:you\s+have\s+)?(?:seen|viewed)\b|\bmaterial\s+that\s+you\s+have\s+seen\s+before\b", slow):
            add("requirement", "REQ:SEEN")
        if re.search(r"\bsame\s+plane\s+of\s+existence\b|\bon\s+the\s+same\s+plane\b", slow):
            add("requirement", "REQ:SAMEPLANE")
        if re.search(r"\bmust\s+be\s+touching\b[^.]{0,60}\bthroughout\s+the\s+casting\b|\bmust\s+touch\s+throughout\s+the\s+casting\b", slow):
            add("requirement", "REQ:TOUCH+CST")

        if re.search(r"\bcan'?t\s+(?:appear|be)\s+as\s+a\s+creature\s+of\s+a\s+different\s+size\b", slow):
            add("form_rule", "SIZE=SAME")
        if re.search(r"\bcan'?t\s+change\s+(?:your|its|the)\s+body\s+type\b|\bbasic\s+shape\s+stays?\s+the\s+same\b", slow):
            add("form_rule", "BODYTYPE=SAME")
        if re.search(r"\bcan'?t\s+become\s+undead\b|\bcannot\s+become\s+undead\b", slow):
            add("form_rule", "NO:UND")
        if re.search(r"\bdoesn'?t\s+take\s+an\s+action\b|\btakes?\s+no\s+actions?\b|\bcan'?t\s+take\s+actions?\b", slow):
            add("action_rule", "NO:ACT")
        if re.search(r"\bdoesn'?t\s+move\b", slow):
            add("action_rule", "NO:MV")
        if re.search(r"\bcan'?t\s+read\b|\bcannot\s+read\b", slow):
            add("action_rule", "NO:READ")
        if re.search(r"\bdoesn'?t\s+decode\s+secret\s+messages?\b|\bdoes\s+not\s+decode\s+secret\s+messages?\b", slow):
            add("language_rule", "NO:DECODE")
        if re.search(r"\bcreates?\s+no\s+heat\b", slow):
            add("property_rule", "NO:HEAT")
        if re.search(r"\bdoesn'?t\s+use\s+oxygen\b|\bdoes\s+not\s+use\s+oxygen\b", slow):
            add("property_rule", "NO:O2")
        if re.search(r"\bdamage\s+that\s+can'?t\s+be\s+reduced\b|\bdamage\s+cannot\s+be\s+reduced\b", slow):
            add("damage_rule", "NO:D-")

        words = re.search(r"\bmessage\s+of\s+up\s+to\s+(\d+|twenty-five)\s+words?\b", slow)
        if words:
            word_count = "25" if words.group(1) == "twenty-five" else words.group(1)
            add("communication_rule", f"MSG<={word_count}WORDS")
        if re.search(r"\bcreature\s+matching\s+the\s+description\b|\brecipient\s+who\s+matches\s+a\s+general\s+description\b", slow):
            add("target_constraint", "TGT=MATCH")

        if re.search(r"\baffected\s+in\s+ascending\s+order\s+of\s+their\s+current\s+hit\s+points?\b", slow):
            add("pool_rule", "ORDER:LIFE_ASC")
        if re.search(r"\bhit\s+points?\s+must\s+be\s+equal\s+to\s+or\s+less\s+than\s+the\s+remaining\s+total\b", slow):
            add("pool_rule", "LIFE<=POOL")
        if re.search(r"\bsubtract\s+(?:each\s+creature'?s\s+)?hit\s+points?\s+from\s+the\s+total\b", slow):
            add("pool_rule", "POOL-LIFE")

        successes = re.search(r"\bsucceeds?\s+on\s+(\d+|three)\s+of\s+these\s+saves?\b", slow)
        if successes:
            count = "3" if successes.group(1) == "three" else successes.group(1)
            add("save_counter", f"{count}S:END")
        failures = re.search(r"\bfails?\s+(\d+|three)\s+of\s+these\s+saves?\b", slow)
        if failures:
            count = "3" if failures.group(1) == "three" else failures.group(1)
            add("save_counter", f"{count}F:APPLY")
        if re.search(r"\bon\s+a\s+successful\s+save[^.]{0,60}\bno\s+longer\b", slow):
            add("save_rule", "S:REMOVE")

        revive_only = re.search(r"\brestored\s+to\s+life\s+only\s+by\s+(?:means\s+of\s+)?([^.;]{1,90})", sentence, re.IGNORECASE)
        if revive_only:
            methods = re.sub(r"\s+", "", revive_only.group(1).title())
            add("life_rule", f"REVIVE:ONLY:{methods[:48]}")
    if re.search(r"\bcan'?t\s+animate\s+any\s+object\s+larger\s+than\s+huge\b", low):
        add("creation_rule", "ANIMATE:SIZE<=Huge")
    if re.search(r"\bcreatures?\s+or\s+magic\s+items?\s+can'?t\s+be\s+created\b", low):
        add("creation_rule", "NO:CR+CRE+MAGITEM")
    if re.search(r"\bobject\s+must\s+be\s+of\s+a\s+form\s+and\s+material\s+that\s+you\s+have\s+seen\s+before\b", low):
        add("creation_rule", "CR:FORM=SEEN")
        add("creation_rule", "CR:MAT=SEEN")
    if re.search(r"\bcomposed\s+of\s+multiple\s+materials?[^.]{0,60}\bshortest\s+duration\b", low):
        add("duration_rule", "MULTIMAT:MIN(time)")
    if re.search(r"\bmaterial\s+created\s+by\s+this\s+spell\s+as\s+another\s+spell'?s\s+material\s+component[^.]{0,50}\bfail\b", low):
        add("material_rule", "MAT+CST=FAIL")
    material_durations = (
        ("vegetable matter", "86400time"),
        ("stone or crystal", "43200time"),
        ("precious metals", "3600time"),
        ("gems", "600time"),
        ("adamantine or mithral", "60time"),
    )
    if all(material in low for material, _duration in material_durations[:3]):
        for material, duration in material_durations:
            if material in low:
                add("material_duration", f"{material.replace(' ', '_')}={duration}")
    if re.search(r"\bto\s+maintain\s+control\b[^.]{0,100}\bmust\s+cast\s+this\s+spell\b", low):
        add("maintenance", "CONTROL:RECAST")
    return organs


def _rule_text_chunks(value: str, width: int = 68) -> list[str]:
    words = _clean(value).split()
    chunks: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > width:
            chunks.append(current)
            current = word
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def _unparsed_exception_organs(text: str) -> list[OrganSpec]:
    """Keep exceptional rules visible until they receive a compact formula."""

    organs: list[OrganSpec] = []
    marker = re.compile(
        r"\b(?:can'?t|cannot|doesn'?t|does\s+not|only|unless|except|instead|"
        r"as\s+long\s+as|no\s+longer|fails?\s+to|is\s+unable\s+to)\b",
        re.IGNORECASE,
    )
    getters = (
        _mechanic_clause_organs,
        _health_rule_organs,
        _damage_rule_organs,
        _roll_replacement_organs,
        _access_rule_organs,
        _knowledge_rule_organs,
        _body_and_equipment_rule_organs,
        _resource_and_magic_rule_organs,
        _stat_repeat_and_end_rule_organs,
        _constraint_and_counter_organs,
    )
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        clauses = re.split(r"\s*[;]\s*|\s*,\s+(?:and|but|or)\s+", sentence)
        for clause in clauses:
            clause = _clean(clause)
            if not clause or not marker.search(clause):
                continue
            if re.search(r"\bmust\s+(?:make|succeed\s+on)\b[^.]{0,80}\bsaving\s+throw\b", clause, re.IGNORECASE):
                continue
            if re.search(r"\bAC\s+can'?t\s+be\s+less\s+than\s+\d+\b", clause, re.IGNORECASE):
                continue
            if re.search(r"\bon\s+a\s+failed\s+save\b[^.]{0,100}\b(?:restrained|blinded|charmed|frightened|paralyzed|stunned|poisoned)\b", clause, re.IGNORECASE):
                continue
            if re.search(r"\bif\s+(?:it|the\s+target|the\s+creature)\s+succeeds?\b[^.]{0,100}\bno\s+longer\s+(?:restrained|blinded|charmed|frightened|paralyzed|stunned|poisoned)\b", clause, re.IGNORECASE):
                continue
            if any(getter(clause) for getter in getters):
                continue
            for index, chunk in enumerate(_rule_text_chunks(clause)):
                prefix = "RULE:" if index == 0 else "RULE+:"
                _append_unique_organ(organs, OrganSpec("rule_text", prefix + chunk))
    return organs


def _created_stats_organs(text: str) -> list[OrganSpec]:
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        _append_unique_organ(organs, OrganSpec(kind, value))

    m = re.search(r"\bAC\s+(\d+)\b|\barmor\s+class\s+(?:of\s+)?(\d+)\b", text, re.IGNORECASE)
    if m:
        add("armor", f"{m.group(1) or m.group(2)}AC")
    m = re.search(r"\b(?:has|have|with)\s+(\d+)\s+hit\s+points?\b|\bhit\s+points?\s+(?:of|equal\s+to)\s+(\d+)\b", text, re.IGNORECASE)
    if m and (m.group(1) or m.group(2)) != "0":
        add("life", f"{m.group(1) or m.group(2)}LIFE")
    for stat, symbol in (
        ("Strength", "STR"),
        ("Dexterity", "DEX"),
        ("Constitution", "CON"),
        ("Intelligence", "INT"),
        ("Wisdom", "WIS"),
        ("Charisma", "CHA"),
    ):
        m = re.search(rf"\b{stat}\s+(?:of\s+|is\s+)?(\d+)\b", text, re.IGNORECASE)
        if m:
            add("stat", f"{m.group(1)}{symbol}")
    if re.search(r"\bstat\s+block\b|\bstatistics\b", text, re.IGNORECASE):
        add("stat", "STAT")
    return organs[:8]


def _creation_organs(text: str) -> list[OrganSpec]:
    low = text.casefold()
    organs: list[OrganSpec] = []

    def add(value: str) -> None:
        _append_unique_organ(organs, OrganSpec("create", value))

    if not re.search(
        r"\bcreate(?:s|d)?\b|\bconjure(?:s|d)?\b|\bsummon(?:s|ed)?\b|\bmanifest(?:s|ed)?\b|"
        r"\bappears?\b|\bforms?\b|\bcause\s+[^.]{0,80}\bto\s+form\b|\bblows?\s+around\b",
        low,
    ):
        return organs
    if re.search(r"\btype\s+of\s+orb\s+you\s+create\b", low):
        return organs
    if re.search(r"\bimage\b|\billusion\b|\bphantasmal\b", low):
        add("CR:IMG")
    if re.search(r"\bsound\b|\bvoice\b|\bnoise\b", low):
        add("CR:SOUND")
    if re.search(r"\bwall\b", low):
        add("CR:WALL")
    if re.search(r"\bcloud\b|\bfog\b", low):
        add("CR:CLOUD")
    if re.search(r"\bflame\b|\bbonfire\b|\b(?:create|conjure|summon|manifest)[^.]{0,80}\bfire\b", low):
        add("CR:FIRE")
    if re.search(r"\bobject\b", low):
        add("CR:OBJ")
    if re.search(r"\bsummon(?:s|ed)?\b|\bspirit\b|\bservant\b|\b(?:create|conjure|summon|manifest)[^.]{0,80}\bcreature\b", low):
        add("CR:CRE")
    if not organs:
        add("CR")
    return organs[:5]


def _semantic_effect_organs(spell: Any, limit: int = 160) -> tuple[OrganSpec, ...]:
    text = _normalise_text_dice(_description_before_scaling(spell))
    organs: list[OrganSpec] = []

    for organ in _named_choice_options(spell, limit=32):
        _append_unique_organ(organs, organ)
    for organ in _roll_modifier_organs(text):
        _append_unique_organ(organs, organ)
    for organ in _typed_property_organs(text, r"\bresistance\s+to\b|\bresistant\s+to\b|\bhas\s+resistance\b", "resistance", "RES"):
        _append_unique_organ(organs, organ)
    for organ in _typed_property_organs(text, r"\bimmune\s+to\b|\bimmunity\s+to\b", "immunity", "IMM"):
        _append_unique_organ(organs, organ)
    for organ in _typed_property_organs(text, r"\bvulnerability\s+to\b|\bvulnerable\s+to\b", "vulnerability", "VUL"):
        _append_unique_organ(organs, organ)
    for getter in (
        _movement_detail_organs,
        _light_organs,
        _sense_organs,
        _barrier_and_environment_organs,
        _teleport_and_language_organs,
        _command_and_end_organs,
        _mechanic_clause_organs,
        _health_rule_organs,
        _damage_rule_organs,
        _roll_replacement_organs,
        _access_rule_organs,
        _knowledge_rule_organs,
        _body_and_equipment_rule_organs,
        _resource_and_magic_rule_organs,
        _stat_repeat_and_end_rule_organs,
        _constraint_and_counter_organs,
        _unparsed_exception_organs,
        _created_stats_organs,
        _creation_organs,
    ):
        for organ in getter(text):
            _append_unique_organ(organs, organ)
    return tuple(organs[:limit])


def _machimi_recipe_for_spell(spell: Any) -> str:
    name = _norm_spell_name(_get(spell, "spell_name", "name"))
    if name in machimi.STANDARD_RECIPES:
        return machimi.STANDARD_RECIPES[name]

    text = _description_before_scaling(spell).casefold()
    material_matches = (
        ("fog cloud", "fog cloud"),
        ("stinking cloud", "stinking cloud"),
        ("cloudkill", "cloudkill"),
        ("grease", "grease"),
        ("wall of fire", "wall of fire"),
        ("wall of ice", "wall of ice"),
        ("wall of stone", "wall of stone"),
        ("sand", "sand"),
        ("water", "water"),
        ("stone", "stone"),
    )
    for needle, recipe_key in material_matches:
        if needle in text and recipe_key in machimi.STANDARD_RECIPES:
            return machimi.STANDARD_RECIPES[recipe_key]
        if needle in text and recipe_key in machimi.MATERIAL_RECIPES:
            if recipe_key in {"water", "sand", "stone"} and not re.search(
                rf"\b(?:create|conjure|produce|make|form|transform|turn)[^.?!]{{0,100}}\b{re.escape(needle)}\b|"
                rf"\b{re.escape(needle)}\b[^.?!]{{0,80}}\b(?:appear|form|become|created)\b",
                text,
            ):
                continue
            return machimi.MATERIAL_RECIPES[recipe_key]
    return ""


def _machimi_display_text(recipe: str) -> str:
    return re.sub(r"^\s*MIX\s*/\s*", "", _clean(recipe), flags=re.IGNORECASE)


def _literal_text_before_scaling(spell: Any) -> str:
    text = _normalise_text_dice(_description(spell))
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


def _literal_norm(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value if value is not None else "").casefold())


def _whole_number_text(value: str) -> str:
    return str(int(str(value).replace(",", "")))


def _seconds_literal(value: str, unit: str) -> str:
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


def _literal_value_present(existing_values: list[str], value: str) -> bool:
    wanted = _literal_norm(value)
    if not wanted:
        return True
    blob = " ".join(_literal_norm(v) for v in existing_values)
    if wanted in blob:
        return True
    if wanted.endswith("ft"):
        number = wanted[:-2]
        return any(number in _literal_norm(raw) and "ft" in _literal_norm(raw) for raw in existing_values)
    if wanted.endswith("time"):
        number = wanted[:-4]
        return any(number in _literal_norm(raw) and ("time" in _literal_norm(raw) or "sec" in _literal_norm(raw)) for raw in existing_values)
    return False


def _literal_detail_organs(spell: Any, existing_values: list[str], limit: int = 64) -> tuple[OrganSpec, ...]:
    text = _literal_text_before_scaling(spell)
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        if not value or _literal_value_present(existing_values, value):
            return
        organ = OrganSpec(kind, value)
        if not any(o.kind == organ.kind and o.value == organ.value for o in organs):
            organs.append(organ)
            existing_values.append(value)

    for match in re.finditer(r"\b(\d[\d,]*)\s*d\s*(\d+)\b", text, re.IGNORECASE):
        add("dice", f"{_whole_number_text(match.group(1))}d{_whole_number_text(match.group(2))}")

    for match in re.finditer(
        r"\b(\d[\d,]*)\s*(feet|foot|ft|miles?|mile)\b|\b(\d[\d,]*)[- ](foot|feet)\b",
        text,
        re.IGNORECASE,
    ):
        number = match.group(1) or match.group(3)
        unit = (match.group(2) or match.group(4) or "").casefold()
        feet = float(str(number).replace(",", ""))
        if unit.startswith("mile"):
            feet *= 5280
        ft_text = str(int(feet)) if abs(feet - round(feet)) < 1e-9 else f"{feet:.2f}".rstrip("0").rstrip(".")
        add("distance", f"{ft_text}ft")

    for match in re.finditer(r"\b(\d[\d,]*)\s*(inches?|inch)\b", text, re.IGNORECASE):
        add("size", f"{_whole_number_text(match.group(1))}in")

    for match in re.finditer(r"\b(\d[\d,]*)\s*(rounds?|minutes?|hours?|days?|weeks?|months?|years?)\b", text, re.IGNORECASE):
        add("duration", f"{_seconds_literal(match.group(1), match.group(2))}time")

    for match in re.finditer(r"\b(\d[\d,]*)\s*gp\b", text, re.IGNORECASE):
        add("cost", f"{_whole_number_text(match.group(1))}gp")

    for match in re.finditer(r"\b(\d[\d,]*)\s*percent\b|\b(\d[\d,]*)\s*%\b", text, re.IGNORECASE):
        add("percent", f"{_whole_number_text(match.group(1) or match.group(2))}pct")

    number_words = {
        "one": "1",
        "two": "2",
        "three": "3",
        "four": "4",
        "five": "5",
        "six": "6",
        "seven": "7",
        "eight": "8",
        "nine": "9",
        "ten": "10",
        "eleven": "11",
        "twelve": "12",
    }
    threshold_pattern = r"\b(?:up to|at least|no more than|more than|fewer than|or fewer|or less|or lower)\s+(\d[\d,]*)\b"
    for match in re.finditer(threshold_pattern, text, re.IGNORECASE):
        add("limit", _whole_number_text(match.group(1)))
    threshold_word_pattern = (
        r"\b(?:up to|at least|no more than|more than|fewer than|or fewer|or less|or lower)\s+"
        r"(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b"
    )
    for match in re.finditer(threshold_word_pattern, text, re.IGNORECASE):
        add("limit", number_words[match.group(1).casefold()])

    if re.search(r"\bwhich the spell consumes\b|\bwhich .* consumes\b|\bconsumed\b", text, re.IGNORECASE):
        add("consume", "CONSUME")

    return tuple(organs[:limit])


def _next_detail_id(existing_ids: set[str]) -> str:
    if "detail" not in existing_ids:
        existing_ids.add("detail")
        return "detail"
    index = 2
    while f"detail{index}" in existing_ids:
        index += 1
    detail_id = f"detail{index}"
    existing_ids.add(detail_id)
    return detail_id


def _append_detail_veins(
    spell: Any,
    veins: list[VeinSpec],
    *,
    semantic_organs: tuple[OrganSpec, ...] = (),
    main_id: str | None = None,
    detail_ids: list[str] | None = None,
    detail_stages: dict[str, str] | None = None,
    semantic_grouping: bool = False,
    anchor_start: float = 185,
) -> tuple[str, ...]:
    existing_values = [
        str(organ.value)
        for vein in veins
        for organ in vein.organs
    ]
    duration_value = _short_duration(_get(spell, "duration"))
    if duration_value:
        existing_values.append(duration_value)

    literal_organs = _literal_detail_organs(spell, list(existing_values))
    detail_source_organs = (*semantic_organs, *literal_organs)
    if not detail_source_organs:
        return ()

    seen_organs = {
        (organ.kind.casefold(), organ.value.casefold(), bool(organ.skin))
        for vein in veins
        for organ in vein.organs
    }
    existing_norm_values = [_literal_norm(value) for value in existing_values]

    def redundant_detail(organ: OrganSpec) -> bool:
        organ_value = str(organ.value)
        organ_norm = _literal_norm(organ_value)
        existing_blob = "".join(existing_norm_values)
        if organ_norm and organ_norm in existing_norm_values:
            return True
        if organ.kind.casefold() == "exception" and organ_norm in {"nofxcst", "nofxund", "nofx"}:
            if "removeundcst" in existing_blob:
                return True
        if organ.kind.casefold() == "damage_rule" and organ_norm == "d0":
            if "removemagicmissileself" in existing_blob:
                return True
        if organ.kind.casefold() == "obscure" and organ_norm == "obsc":
            if any(value in existing_norm_values for value in ("lobsc", "hobsc")):
                return True
        if organ_norm in {"wall", "crwall"} and "web" in existing_blob:
            return True
        if organ.kind.casefold() == "create" and organ_norm == "cr":
            return any(value.startswith("cr") and value != "cr" for value in existing_norm_values)
        if organ.kind.casefold() == "move":
            match = re.search(r"(\d+)ft", organ_norm)
            if match:
                number_ft = f"{match.group(1)}ft"
                if any(
                    number_ft in value and any(prefix in value for prefix in ("force", "push", "pull", "mv"))
                    for value in existing_norm_values
                ):
                    return True
        if organ.kind.casefold() in {"dice", "distance", "duration", "cost", "percent", "limit"}:
            if organ_norm and any(organ_norm == value or organ_norm in value for value in existing_norm_values):
                return True
        return False

    detail_organs: list[OrganSpec] = []
    for organ in detail_source_organs:
        if redundant_detail(organ):
            continue
        key = (organ.kind.casefold(), organ.value.casefold(), bool(organ.skin))
        if key in seen_organs:
            continue
        seen_organs.add(key)
        detail_organs.append(organ)
        existing_norm_values.append(_literal_norm(organ.value))

    if not detail_organs:
        return ()

    created_ids: list[str] = []
    existing_ids = {vein.id for vein in veins}
    id_by_role = {
        role: next((vein.id for vein in veins if vein.role == role), "")
        for role in ("attack", "target", "target_area", "save", "choice", "condition", "status")
    }
    target_parent = id_by_role["target"] or id_by_role["target_area"]
    damage_precedes_save = _damage_then_save(spell)
    failed_save_effect_kinds = {
        "action_rule", "behavior", "communication", "equipment_rule",
        "form_rule", "immunity", "knowledge", "lang", "language_rule",
        "need_rule", "prof_rule", "stat_rule", "telepathy", "weapon_rule",
    }

    def detail_placement(organ: OrganSpec) -> tuple[str | None, str, str]:
        if not semantic_grouping:
            return main_id or None, "effect", "dependent"

        kind = organ.kind.casefold()
        value = str(organ.value).casefold()
        if kind in {"requirement", "cost", "consume", "resource_rule"}:
            return None, "requirement", "before_target"
        if kind in {"concentration_rule", "end"}:
            return None, "duration", "after_main"
        if kind in {"target_constraint", "exception"} and target_parent:
            return target_parent, "target_detail", "dependent"
        if kind == "access_rule" and ("tgt" in value or "enter" in value) and target_parent:
            return target_parent, "target_detail", "dependent"
        if kind in {"save_rule", "save_counter"} and id_by_role["save"]:
            return id_by_role["save"], "save_detail", "dependent"
        if kind == "repeat" and id_by_role["save"]:
            return id_by_role["save"], "save_detail", "dependent"
        if kind in {"crit", "auto"} and id_by_role["attack"]:
            return id_by_role["attack"], "attack_detail", "dependent"
        if damage_precedes_save and kind in failed_save_effect_kinds and id_by_role["save"]:
            return id_by_role["save"], "effect", "save_fail"
        if kind == "rule_text":
            if re.search(r"\b(?:spell ends? if|spell ends? when|concentration is broken)\b", value):
                return None, "duration", "after_main"
            if re.search(r"\b(?:saving throw|save succeeds?|save fails?)\b", value) and id_by_role["save"]:
                return id_by_role["save"], "save_detail", "dependent"
        if kind in {"condition_rule", "life_state"}:
            condition_parent = id_by_role["condition"] or id_by_role["status"]
            if condition_parent:
                return condition_parent, "condition_detail", "dependent"
        return main_id or None, "effect", "dependent" if main_id else "after_main"

    grouped_organs: list[tuple[tuple[str | None, str, str], list[OrganSpec]]] = []
    if semantic_grouping:
        group_index: dict[tuple[str | None, str, str], int] = {}
        previous_rule_placement: tuple[str | None, str, str] | None = None
        for organ in detail_organs:
            if organ.kind.casefold() == "rule_text" and str(organ.value).startswith("RULE+:") and previous_rule_placement:
                placement = previous_rule_placement
            else:
                placement = detail_placement(organ)
            if organ.kind.casefold() == "rule_text":
                previous_rule_placement = placement
            else:
                previous_rule_placement = None
            if placement not in group_index:
                group_index[placement] = len(grouped_organs)
                grouped_organs.append((placement, []))
            grouped_organs[group_index[placement]][1].append(organ)
    else:
        grouped_organs.append(((main_id or None, "effect", "dependent"), detail_organs))

    detail_chunks: list[tuple[tuple[str | None, str, str], tuple[OrganSpec, ...]]] = []
    for placement, grouped in grouped_organs:
        for index in range(0, len(grouped), 8):
            detail_chunks.append((placement, tuple(grouped[index:index + 8])))

    for (parent_id, role, stage), chunk in detail_chunks:
        detail_id = _next_detail_id(existing_ids)
        created_ids.append(detail_id)
        if detail_ids is not None:
            detail_ids.append(detail_id)
        if detail_stages is not None:
            detail_stages[detail_id] = stage
        veins.append(
            VeinSpec(
                detail_id,
                role,
                chunk,
                anchor_deg=anchor_start + (len(created_ids) - 1) * 35,
                parent_id=parent_id,
            )
        )

    return tuple(created_ids)


def _enrich_graph_literals(spell: Any, graph: SpellLogicGraph) -> SpellLogicGraph:
    veins = list(graph.veins)
    parent_id = next(
        (
            vein.id
            for wanted_role in ("molecule", "damage", "effect", "heal", "movement", "summon", "transform", "status", "condition")
            for vein in graph.veins
            if vein.role == wanted_role
        ),
        None,
    )
    created_ids = _append_detail_veins(
        spell,
        veins,
        semantic_organs=_semantic_effect_organs(spell),
        main_id=parent_id,
    )
    if not created_ids:
        return graph
    created_id_set = set(created_ids)
    created_veins = [vein for vein in veins if vein.id in created_id_set]
    veins = [vein for vein in veins if vein.id not in created_id_set]
    duration_index = next(
        (index for index, vein in enumerate(veins) if vein.role == "duration" and not vein.parent_id),
        len(veins),
    )
    veins[duration_index:duration_index] = created_veins
    return SpellLogicGraph(veins=tuple(veins), arteries=graph.arteries)


def _entity_symbol(entity: str) -> str:
    key = _ENTITY_NORMALIZE.get(entity.casefold(), entity.casefold())
    return get_symbol("entity", key, key[:5].upper())


def _extract_entity(text: str) -> str:
    low = text.casefold()
    special_entities = (
        "hand",
        "eye",
        "servant",
        "tower",
        "mansion",
        "vine",
        "sphere",
        "weapon",
        "sword",
        "light",
        "wall",
        "insect",
        "portal",
        "strand",
        "hound",
        "wave",
        "water",
    )
    for word in special_entities:
        if re.search(rf"\b{word}s?\b", low):
            return word
    for word in _ENTITY_WORDS:
        if re.search(rf"\b{word}s?\b", low):
            return _ENTITY_NORMALIZE.get(word, word)
    return ""


def _extract_cr(text: str) -> str:
    m = re.search(r"\bchallenge rating\s+(\d+(?:/\d+)?)\s+or lower\b", text, re.IGNORECASE)
    if m:
        return f"CR{m.group(1)}"
    m = re.search(r"\bchallenge rating is equal to or less than\b", text, re.IGNORECASE)
    if m:
        return "CR<=T"
    return ""


def _summon_organs(spell: Any) -> tuple[OrganSpec, ...]:
    name = _get(spell, "spell_name", "name")
    text = _description(spell)
    tag = _clean(_get(spell, "tag")).casefold()
    low = " ".join((name, tag, text)).casefold()
    if not re.search(
        r"\b(summon|summoning|conjure|call forth|unseen servant|mage hand|arcane eye|arcane hand|dancing lights|create undead)\b",
        low,
    ):
        return ()

    organs = [OrganSpec("symbol", ROLE_SYMBOLS.get("summon", "SM"))]

    stat_match = re.search(r"uses the ([A-Za-z ]+?) stat block\b", text, re.IGNORECASE)
    entity = ""
    if stat_match:
        stat_name = _clean(stat_match.group(1))
        entity = _extract_entity(stat_name)
        if not entity:
            entity = stat_name.split(" ")[0].casefold()
        organs.append(OrganSpec("stat", "stat"))
    if not entity:
        entity = _extract_entity(" ".join((name, text)))
    if entity:
        organs.append(OrganSpec("entity", _entity_symbol(entity)))

    cr = _extract_cr(text)
    if cr:
        organs.append(OrganSpec("cr", cr))

    return tuple(organs[:5])


def _transform_organs(spell: Any) -> tuple[OrganSpec, ...]:
    name = _get(spell, "spell_name", "name")
    text = _description(spell)
    tag = _clean(_get(spell, "tag")).casefold()
    name_low = name.casefold()
    low = " ".join((name, tag, text)).casefold()
    if not (
        tag == "shapechanging"
        or re.search(r"\b(polymorph|shapechange|animal shapes|alter self)\b", name_low)
        or re.search(r"\b(?:you|target|creature)\s+transforms?\b|\btransform\s+(?:yourself|the target|a creature|up to|one)\b", low)
    ):
        return ()

    organs = [OrganSpec("symbol", ROLE_SYMBOLS.get("transform", "TR"))]
    entity = _extract_entity(text)
    if entity:
        organs.append(OrganSpec("entity", _entity_symbol(entity)))

    cr = _extract_cr(text)
    if cr:
        organs.append(OrganSpec("cr", cr))
    if re.search(r"\bstatistics|stat block|game statistics\b", text, re.IGNORECASE):
        organs.append(OrganSpec("stat", "stat"))
    if re.search(r"\bhit points?\b", text, re.IGNORECASE):
        organs.append(OrganSpec("hp", "hp"))

    return tuple(organs[:5])


def _scaling_organs(spell: Any) -> tuple[OrganSpec, ...]:
    text = _description(spell)
    if not re.search(r"\bAt Higher Levels\b|\bspell slot\b|\bslot level\b|\bincreases by\b", text, re.IGNORECASE):
        return ()

    organs = [OrganSpec("symbol", ROLE_SYMBOLS.get("scaling", "S+"))]
    m = re.search(r"slot of (\d+)(?:st|nd|rd|th)? level or higher", text, re.IGNORECASE)
    if m:
        organs.append(OrganSpec("slot", f"{m.group(1)}lv"))
    m = re.search(r"increases by\s+(\d+d\d+)", text, re.IGNORECASE)
    if m:
        organs.append(OrganSpec("damage", m.group(1).lower()))
    elif re.search(r"\bstat block\b", text, re.IGNORECASE):
        organs.append(OrganSpec("stat", "stat"))
    elif re.search(r"\bmore creatures\b|twice as many|three times|four times", text, re.IGNORECASE):
        organs.append(OrganSpec("count", "x+"))
    return tuple(organs[:4])


def _effect_detail_organs(spell: Any, limit: int = 4) -> tuple[OrganSpec, ...]:
    text = _description(spell).casefold()
    organs: list[OrganSpec] = []

    if re.search(r"\bability check\b", text):
        organs.append(OrganSpec("check", "CHK"))
    if re.search(r"\bsaving throw\b", text):
        organs.append(OrganSpec("save", "SV"))
    if re.search(r"\bspeed\b|\bmove\b|\bmovement\b", text):
        organs.append(OrganSpec("move", "MV"))
    armor_organs = _armor_organs(spell)
    if armor_organs:
        organs.extend(armor_organs)
    if re.search(r"\badditional action\b|\bextra action\b|\btake actions\b", text):
        organs.append(OrganSpec("action", "ACT"))
    if re.search(r"\bhit points?\b|\bhealing\b|\bregains?\b", text):
        organs.append(OrganSpec("hp", "hp"))
    if re.search(r"\bdirt\b|\bstone\b|\bloose earth\b", text):
        organs.append(OrganSpec("type", "earth", skin=True))
    if re.search(r"\bwater\b", text):
        organs.append(OrganSpec("element", "water"))
    if re.search(r"\bnew adult body\b|\bnew body\b", text):
        organs.append(OrganSpec("body", "body"))
    if re.search(r"\brace\b|\bd100\b", text):
        organs.append(OrganSpec("race", "race"))

    out: list[OrganSpec] = []
    seen: set[tuple[str, str]] = set()
    for organ in organs:
        key = (organ.kind, organ.value)
        if key not in seen:
            seen.add(key)
            out.append(organ)
    return tuple(out[:limit])


def _armor_organs(spell: Any) -> tuple[OrganSpec, ...]:
    text = _description_before_scaling(spell)
    low = text.casefold()
    if not re.search(r"\bAC\b|armor class", text, re.IGNORECASE):
        return ()

    organs: list[OrganSpec] = []

    def add(value: str) -> None:
        if value and not any(organ.value == value for organ in organs):
            organs.append(OrganSpec("armor", value))

    m = re.search(r"\b(?:base\s+)?AC\s+(?:becomes?|is)\s+(\d+)\b", text, re.IGNORECASE)
    if m:
        add(f"AC={m.group(1)}")
    m = re.search(r"\b(?:AC|armor class)\s+(?:can't|cannot)\s+be\s+less\s+than\s+(\d+)\b", text, re.IGNORECASE)
    if m:
        add(f"AC>={m.group(1)}")
    m = re.search(r"\+(\d+)\s+bonus\s+to\s+(?:AC|armor class)\b", text, re.IGNORECASE)
    if m:
        add(f"AC+{m.group(1)}")
    m = re.search(r"\b(?:AC|armor class)\s+increases?\s+by\s+(\d+)\b", text, re.IGNORECASE)
    if m:
        add(f"AC+{m.group(1)}")

    if not organs and re.search(r"\bAC\b|armor class", low, re.IGNORECASE):
        add("AC")
    return tuple(organs[:2])


def _effect_sets_value(spell: Any) -> bool:
    text = _description_before_scaling(spell).casefold()
    return bool(
        re.search(
            r"\b(?:becomes?|become|is set to|are set to|changes? to|turns? into)\b|"
            r"\b(?:can't|cannot)\s+be\s+less\s+than\b|"
            r"\bweapon'?s\s+damage\s+die\s+becomes\b",
            text,
        )
    )


def _main_relation_operator(spell: Any, main_id: str) -> str:
    if main_id in {"heal", "protect"}:
        return "grant"
    if main_id == "summon":
        return "create"
    if main_id == "transform":
        return "transform"
    if _effect_sets_value(spell):
        return "set"
    return "apply"


def _condition_relation_operator(spell: Any, condition_organs: tuple[OrganSpec, ...]) -> str:
    text = _description_before_scaling(spell).casefold()
    if re.search(
        r"\b(?:end|remove|cure|suppress|no longer)\b.{0,90}"
        r"\b(?:condition|charmed|frightened|restrained|stunned|paralyzed|poisoned|"
        r"blinded|deafened|prone|incapacitated|unconscious|exhaustion)\b",
        text,
    ):
        return "remove"

    values = {organ.value for organ in condition_organs}
    if values and values <= {get_symbol("condition", "invisible", "INV")}:
        return "grant"
    return "debuff"


def _caster_attack_text(text: str, mode_pattern: str) -> bool:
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


def _attack_organs(spell: Any) -> tuple[OrganSpec, ...]:
    text = _description_before_scaling(spell).casefold()
    attack = _clean(_get(spell, "attack")).casefold()

    text_ranged_magic = _caster_attack_text(text, r"ranged\s+spell\s+attack")
    text_melee_magic = _caster_attack_text(text, r"melee\s+spell\s+attack")
    text_ranged = text_ranged_magic or _caster_attack_text(text, r"ranged\s+(?:weapon\s+)?attack")
    text_melee = text_melee_magic or _caster_attack_text(text, r"melee\s+(?:weapon\s+)?attack")
    is_magic = bool(text_ranged_magic or text_melee_magic)
    is_ranged = bool(
        attack == "ranged"
        or text_ranged
    )
    is_melee = bool(
        attack == "melee"
        or text_melee
    )

    if is_magic and is_ranged:
        return (OrganSpec("attack", "ranged"),)
    if is_magic and is_melee:
        return (OrganSpec("attack", "melee"),)
    if is_ranged:
        return (OrganSpec("attack", "ranged"),)
    if is_melee:
        return (OrganSpec("attack", "melee"),)
    if text_ranged_magic or text_melee_magic:
        return (OrganSpec("attack", "ATK"),)
    return ()


def _timing_organs(spell: Any, limit: int = 3) -> tuple[OrganSpec, ...]:
    text = _description_before_scaling(spell).casefold()
    organs: list[OrganSpec] = []

    def add(kind: str, value: str) -> None:
        if not any(organ.kind == kind and organ.value == value for organ in organs):
            organs.append(OrganSpec(kind, value))

    if re.search(r"\bwhen triggered\b|\btriggers?\b|\bwhen .{0,60}\b(?:enters?|hits?|starts?|ends?|moves?|casts?)\b", text):
        add("trigger", "TRG")
    if re.search(
        r"\bat the start of\b|\bat the end of\b|\bon each of\b|\beach turn\b|\beach of your turns\b|"
        r"\bfirst time\b|\beach time\b|\bwhenever\b|\bstarts?\s+(?:its|their|your)\s+turn\b|"
        r"\bends?\s+(?:its|their|your)\s+turn\b",
        text,
    ):
        add("duration", "6time")
    if re.search(r"\bas an action on your turn\b|\bas a bonus action\b|\bon a later turn\b|\bsubsequent turn\b", text):
        add("repeat", "ACT")
    return tuple(organs[:limit])


def _pack_resolution_organs(
    organs: list[OrganSpec] | tuple[OrganSpec, ...],
    timing_organs: tuple[OrganSpec, ...],
    limit: int = 8,
) -> tuple[OrganSpec, ...]:
    amount_kinds = {"damage", "heal", "temp_hp", "hp"}
    amounts = [organ for organ in organs if organ.kind in amount_kinds]
    rest = [organ for organ in organs if organ.kind not in amount_kinds]
    return _dedupe_organs([*amounts, *timing_organs, *rest])[:limit]


def _heal_organs(spell: Any, limit: int = 5) -> tuple[OrganSpec, ...]:
    text = _normalise_text_dice(_description_before_scaling(spell))
    low = text.casefold()
    tag = _clean(_get(spell, "tag")).casefold()
    organs: list[OrganSpec] = []

    if tag not in {"healing", "heal", "buff"} and not re.search(
        r"\bregains?\b|\bheal(?:s|ing)?\b|\btemporary hit points?\b|\bhit point maximum\b",
        low,
    ):
        return ()

    def add(kind: str, value: str) -> None:
        if value and not any(organ.kind == kind and organ.value == value for organ in organs):
            organs.append(OrganSpec(kind, value))

    m = re.search(r"\bregains?\s+(\d+d\d+(?:\s*\+\s*\d+)?)\b", low)
    if m:
        add("heal", _normalise_damage_formula(m.group(1)))
    m = re.search(r"\bheal(?:s|ing)?\s+(\d+d\d+(?:\s*\+\s*\d+)?)\b", low)
    if m:
        add("heal", _normalise_damage_formula(m.group(1)))
    m = re.search(r"\bregains?\s+(\d+)\s+hit points?\b", low)
    if m:
        add("heal", m.group(1))
    m = re.search(r"\brestore\s+up\s+to\s+(\d+)\s+hit points?\b", low)
    if m:
        add("heal", f"UP{m.group(1)}")
    m = re.search(r"\b(\d+d\d+(?:\s*\+\s*\d+)?|\d+)\s+temporary hit points?\b", low)
    if m:
        add("temp_hp", _normalise_damage_formula(m.group(1)))
    m = re.search(r"\btemporary hit points?\s+equal\s+to\s+(?:your\s+)?spellcasting\s+ability\s+modifier\b", low)
    if m:
        add("temp_hp", "MOD")
    elif "temporary hit points" in low and not any(organ.kind == "temp_hp" for organ in organs):
        add("temp_hp", "THP")
    m = re.search(r"\bhit point maximum\s+(?:and current hit points\s+)?(?:increase|increases)\s+by\s+(\d+)\b", low)
    if m:
        add("hp", f"+{m.group(1)}")
    m = re.search(r"\bhit point maximum\s+also\s+increases\s+by\s+(\d+d\d+)\b", low)
    if m:
        add("hp", f"+{_normalise_damage_formula(m.group(1))}")
        add("heal", _normalise_damage_formula(m.group(1)))
    if re.search(r"\beffect reducing .*hit point maximum\b", low):
        add("hp", "REST")

    if not organs and tag in {"healing", "heal"}:
        add("heal", "HEAL")
    return tuple(organs[:limit])


def _cost_organs(material: str) -> tuple[OrganSpec, ...]:
    low = material.casefold()
    organs: list[OrganSpec] = []
    if "diamond" in low:
        organs.append(OrganSpec("item", "diamond"))
    elif "agate" in low:
        organs.append(OrganSpec("item", "agate"))
    elif "oil" in low or "unguent" in low:
        organs.append(OrganSpec("item", "oil"))
    else:
        organs.append(OrganSpec("item", "mat"))

    m = re.search(r"(\d[\d,]*)\s*gp\b", low)
    if m:
        organs.append(OrganSpec("gp", f"{m.group(1).replace(',', '')}gp"))
    else:
        organs.append(OrganSpec("cost", "cost"))
    return tuple(organs)


def _build_awaken_graph() -> SpellLogicGraph:
    veins = (
        VeinSpec(
            id="target",
            role="target",
            anchor_deg=25,
            organs=(
                OrganSpec("target", get_symbol("entity", "beast", "BST")),
                OrganSpec("target", get_symbol("entity", "plant", "PLT")),
                OrganSpec("range", "touch"),
                OrganSpec("size", "SZ<=Huge"),
                OrganSpec("int", "NOINT"),
                OrganSpec("int", "INT<=3"),
            ),
        ),
        VeinSpec(
            id="effect",
            role="effect",
            anchor_deg=145,
            organs=(
                OrganSpec("int", "INT=10"),
                OrganSpec("lang", "speak"),
                OrganSpec("lang", "1LANG"),
                OrganSpec("source", "YOU"),
            ),
        ),
        VeinSpec(
            id="plant_effect",
            role="effect",
            anchor_deg=70,
            parent_id="effect",
            organs=(
                OrganSpec("target", get_symbol("entity", "plant", "PLT")),
                OrganSpec("move", "MV"),
                OrganSpec("sense", "SENSE"),
                OrganSpec("sense", "HUM"),
                OrganSpec("stat", "GM"),
                OrganSpec("stat", "STAT"),
            ),
        ),
        VeinSpec(
            id="status",
            role="status",
            anchor_deg=220,
            parent_id="effect",
            organs=(
                OrganSpec("condition", get_symbol("condition", "charmed", "CHM")),
                OrganSpec("source", "YOU"),
                OrganSpec("duration", "2592000time"),
                OrganSpec("end", "HARM"),
                OrganSpec("source", "ALLY"),
            ),
        ),
        VeinSpec(
            id="outcome",
            role="status",
            anchor_deg=300,
            parent_id="status",
            organs=(
                OrganSpec("trigger", "END"),
                OrganSpec("choice", "CH"),
                OrganSpec("state", "FRIEND?"),
                OrganSpec("basis", "TREAT"),
            ),
        ),
    )
    arteries = (
        ArterySpec("target", "effect", "apply"),
        ArterySpec("effect", "plant_effect", "apply"),
        ArterySpec("effect", "status", "grant"),
        ArterySpec("status", "outcome", "choose"),
    )
    return SpellLogicGraph(veins=veins, arteries=arteries)


def _build_fireball_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "zone",
            "target_area",
            (
                OrganSpec("target", get_symbol("entity", "point", "PT")),
                OrganSpec("range", "150ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "save",
            "save",
            (
                OrganSpec("area", "sph20ft"),
                OrganSpec("target", get_symbol("entity", "creature", "CRE")),
                OrganSpec("save", "DEXSV"),
            ),
            anchor_deg=315,
        ),
        VeinSpec(
            "damage",
            "damage",
            (
                OrganSpec("damage", "8d6"),
                OrganSpec("type", "fire", skin=True),
            ),
            anchor_deg=220,
        ),
    )
    arteries = (
        ArterySpec("zone", "save", "apply"),
        ArterySpec("save", "damage", "success_half"),
    )
    return SpellLogicGraph(veins=veins, arteries=arteries)


def _build_hold_person_graph(spell: Any) -> SpellLogicGraph:
    duration = (_short_duration(_get(spell, "duration")) or "60sec").replace("sec", "time")
    veins = (
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("target", get_symbol("entity", "humanoid", "HUM")),
                OrganSpec("range", "vision60ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "save",
            "save",
            (
                OrganSpec("save", "WISSV"),
                OrganSpec("repeat", "6timecercle"),
            ),
            anchor_deg=315,
        ),
        VeinSpec(
            "effect",
            "effect",
            (
                OrganSpec("condition", "paralyze"),
            ),
            anchor_deg=145,
        ),
        VeinSpec(
            "duration",
            "duration",
            (
                OrganSpec("duration", duration),
            ),
            anchor_deg=220,
        ),
    )
    arteries = (
        ArterySpec("save", "effect", "fail"),
    )
    return SpellLogicGraph(veins=veins, arteries=arteries)


def _build_chromatic_orb_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "attack",
            "body_marker",
            (
                OrganSpec("attack", "ranged"),
            ),
            anchor_deg=70,
        ),
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("target", get_symbol("entity", "creature", "CRE")),
                OrganSpec("range", "vision90ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "damage",
            "damage",
            (
                OrganSpec("damage", "3d8"),
                OrganSpec("connector", "PT", parent="choice"),
            ),
            anchor_deg=145,
        ),
        VeinSpec(
            "choice",
            "choice",
            (
                OrganSpec("choice_count", "1"),
                OrganSpec("type", "acid", skin=True, parent="choice"),
                OrganSpec("type", "cold", skin=True, parent="choice"),
                OrganSpec("type", "fire", skin=True, parent="choice"),
                OrganSpec("type", "lightning", skin=True, parent="choice"),
                OrganSpec("type", "poison", skin=True, parent="choice"),
                OrganSpec("type", "thunder", skin=True, parent="choice"),
            ),
            anchor_deg=220,
            parent_id="damage",
        ),
    )
    arteries = (
        ArterySpec("damage", "choice", "branch"),
    )
    return SpellLogicGraph(veins=veins, arteries=arteries)


def _build_barkskin_graph(spell: Any) -> SpellLogicGraph:
    duration = (_short_duration(_get(spell, "duration")) or "3600sec").replace("sec", "time")
    veins = (
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("target", "WILCRE"),
                OrganSpec("range", "0ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "effect",
            "effect",
            (
                OrganSpec("armor", "AC>=16"),
            ),
            anchor_deg=145,
        ),
        VeinSpec(
            "duration",
            "duration",
            (
                OrganSpec("duration", duration),
            ),
            anchor_deg=220,
        ),
    )
    return SpellLogicGraph(veins=veins, arteries=())


def _build_blindness_deafness_graph(spell: Any) -> SpellLogicGraph:
    duration = (_short_duration(_get(spell, "duration")) or "60sec").replace("sec", "time")
    veins = (
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("target", get_symbol("entity", "creature", "CRE")),
                OrganSpec("range", "vision30ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "save",
            "save",
            (
                OrganSpec("save", "CONSV"),
                OrganSpec("repeat", "6timecercle"),
            ),
            anchor_deg=315,
        ),
        VeinSpec(
            "effect",
            "effect",
            (
                OrganSpec("condition", get_symbol("condition", "blinded", "BLD")),
                OrganSpec("condition", get_symbol("condition", "deafened", "DFN")),
            ),
            anchor_deg=145,
        ),
        VeinSpec(
            "duration",
            "duration",
            (
                OrganSpec("duration", duration),
            ),
            anchor_deg=220,
        ),
    )
    arteries = (
        ArterySpec("save", "effect", "fail_choose_one"),
    )
    return SpellLogicGraph(veins=veins, arteries=arteries)


def _build_cure_wounds_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("target", get_symbol("entity", "creature", "CRE")),
                OrganSpec("exclude", "removeUNDCST"),
                OrganSpec("range", "0ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "heal",
            "heal",
            (
                OrganSpec("heal", "1d8+self"),
            ),
            anchor_deg=145,
        ),
    )
    return SpellLogicGraph(veins=veins, arteries=())


def _build_counterspell_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("target", get_symbol("entity", "creature", "CRE")),
                OrganSpec("target", "Magic"),
                OrganSpec("range", "60ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "effect",
            "effect",
            (
                OrganSpec("effect", "remove"),
                OrganSpec("effect", "Magic"),
            ),
            anchor_deg=145,
        ),
        VeinSpec(
            "check",
            "check",
            (
                OrganSpec("check", "MagicCHK"),
                OrganSpec("check", "F<=10+Magic"),
            ),
            anchor_deg=315,
            parent_id="target",
        ),
    )
    arteries = (
        ArterySpec("target", "effect", "magic_lte_3"),
        ArterySpec("target", "check", "magic_gt_3"),
        ArterySpec("check", "effect", "success"),
    )
    return SpellLogicGraph(veins=veins, arteries=arteries)


def _build_magic_missile_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "target_count",
            "body_marker",
            (
                OrganSpec("count", "3"),
            ),
            anchor_deg=70,
        ),
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("target", get_symbol("entity", "creature", "CRE")),
                OrganSpec("range", "vision120ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "damage",
            "damage",
            (
                OrganSpec("damage", "1d4+1"),
                OrganSpec("type", "force", skin=True),
            ),
            anchor_deg=315,
        ),
    )
    return SpellLogicGraph(veins=veins, arteries=())


def _build_acid_arrow_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "attack",
            "attack",
            (
                OrganSpec("attack", "ranged"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("target", get_symbol("entity", "generic_target", "TGT")),
                OrganSpec("range", "90ft"),
            ),
            anchor_deg=315,
        ),
        VeinSpec(
            "damage",
            "damage",
            (
                OrganSpec("damage", "4d4"),
                OrganSpec("type", "acid", skin=True),
            ),
            anchor_deg=220,
        ),
        VeinSpec(
            "delayed_damage",
            "damage",
            (
                OrganSpec("duration", "6time"),
                OrganSpec("damage", "2d4"),
                OrganSpec("type", "acid", skin=True),
            ),
            anchor_deg=145,
            parent_id="target",
        ),
    )
    arteries = (
        ArterySpec("target", "damage", "fail_half"),
        ArterySpec("target", "delayed_damage", "success"),
    )
    return SpellLogicGraph(veins=veins, arteries=arteries)


def _build_thunderwave_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "zone",
            "target_area",
            (
                OrganSpec("target", get_symbol("entity", "self", "SELF")),
                OrganSpec("area", "cube15ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "save",
            "save",
            (
                OrganSpec("target", get_symbol("entity", "creature", "CRE")),
                OrganSpec("save", "CONSV"),
            ),
            anchor_deg=315,
        ),
        VeinSpec(
            "damage",
            "damage",
            (
                OrganSpec("damage", "2d8"),
                OrganSpec("type", "thunder", skin=True),
            ),
            anchor_deg=220,
        ),
        VeinSpec(
            "movement",
            "movement",
            (
                OrganSpec("direction", "SELFCRE"),
                OrganSpec("move", "force10ft"),
            ),
            anchor_deg=145,
            parent_id="save",
        ),
    )
    arteries = (
        ArterySpec("save", "damage", "success_half"),
        ArterySpec("save", "movement", "fail"),
        ArterySpec("movement", "damage", "apply"),
    )
    return SpellLogicGraph(veins=veins, arteries=arteries)


def _build_shield_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("attack", "rangedmelee"),
                OrganSpec("spell", "MagicMissile"),
                OrganSpec("target", get_symbol("entity", "self", "SELF")),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "effect",
            "effect",
            (
                OrganSpec("armor", "AC+5"),
                OrganSpec("barrier", "BAR"),
                OrganSpec("create", "CR:BAR"),
                OrganSpec("effect", "removeMagicMissileSELF"),
            ),
            anchor_deg=145,
        ),
        VeinSpec(
            "duration",
            "duration",
            (
                OrganSpec("duration", "6time"),
            ),
            anchor_deg=220,
        ),
    )
    return SpellLogicGraph(veins=veins, arteries=())


def _build_bless_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("count", "3"),
                OrganSpec("target", get_symbol("entity", "creature", "CRE")),
                OrganSpec("range", "30ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "effect",
            "effect",
            (
                OrganSpec("attack", "rangedmeleeSV"),
                OrganSpec("bonus", "+1d4"),
            ),
            anchor_deg=145,
        ),
        VeinSpec(
            "duration",
            "duration",
            (
                OrganSpec("duration", "60time"),
            ),
            anchor_deg=220,
        ),
    )
    return SpellLogicGraph(veins=veins, arteries=())


def _build_minor_illusion_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("target", "point"),
                OrganSpec("range", "30ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "choice_count",
            "body_marker",
            (
                OrganSpec("choice_count", "1"),
            ),
            anchor_deg=315,
        ),
        VeinSpec(
            "image",
            "effect",
            (
                OrganSpec("create", "CRxVISxOBJ"),
                OrganSpec("area", "SQxSQ5ft"),
            ),
            anchor_deg=260,
            parent_id="choice_count",
        ),
        VeinSpec(
            "son",
            "effect",
            (
                OrganSpec("create", "CRxsonxOBJ"),
            ),
            anchor_deg=20,
            parent_id="choice_count",
        ),
        VeinSpec(
            "duration",
            "duration",
            (
                OrganSpec("duration", "60time"),
            ),
            anchor_deg=220,
        ),
    )
    arteries = (
        ArterySpec("choice_count", "image", "branch"),
        ArterySpec("choice_count", "son", "branch"),
    )
    return SpellLogicGraph(veins=veins, arteries=arteries)


def _build_identify_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "effect",
            "effect",
            (
                OrganSpec("effect", "SELF"),
                OrganSpec("effect", "VISx1xPTxMagic"),
            ),
            anchor_deg=25,
        ),
    )
    return SpellLogicGraph(veins=veins)


def _build_message_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("target", "point"),
                OrganSpec("target", get_symbol("entity", "creature", "CRE")),
                OrganSpec("range", "120ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "effect",
            "effect",
            (
                OrganSpec("effect", "SELFxson"),
                OrganSpec("effect", "point"),
            ),
            anchor_deg=145,
        ),
        VeinSpec(
            "effect2",
            "effect",
            (
                OrganSpec("effect", "pointxson"),
                OrganSpec("effect", "SELF"),
            ),
            anchor_deg=315,
            parent_id="effect",
        ),
        VeinSpec(
            "duration",
            "duration",
            (
                OrganSpec("duration", "6time"),
            ),
            anchor_deg=220,
        ),
    )
    return SpellLogicGraph(veins=veins)


def _build_prestidigitation_graph(spell: Any) -> SpellLogicGraph:
    veins = (
        VeinSpec(
            "target",
            "target",
            (
                OrganSpec("target", get_symbol("entity", "point", "PT")),
                OrganSpec("range", "10ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "choice_count",
            "choice",
            (
                OrganSpec("choice_count", "1"),
            ),
            anchor_deg=345,
        ),
        VeinSpec(
            "sensory",
            "effect",
            (
                OrganSpec("create", "CRx1SENS"),
            ),
            anchor_deg=70,
            parent_id="choice_count",
        ),
        VeinSpec(
            "ignition",
            "effect",
            (
                OrganSpec("connector", "bud", parent="ignition_inv"),
                OrganSpec("ignite", "1IGN"),
            ),
            anchor_deg=20,
            parent_id="choice_count",
        ),
        VeinSpec(
            "ignition_inv",
            "effect",
            (
                OrganSpec("modifier", "INV"),
            ),
            anchor_deg=340,
            parent_id="ignition",
        ),
        VeinSpec(
            "surface_state",
            "effect",
            (
                OrganSpec("scope", "OBJxSQxSQx1ft"),
                OrganSpec("connector", "bud", parent="surface_choice"),
            ),
            anchor_deg=305,
            parent_id="choice_count",
        ),
        VeinSpec(
            "surface_choice",
            "choice",
            (
                OrganSpec("choice_count", "1"),
            ),
            anchor_deg=270,
            parent_id="surface_state",
        ),
        VeinSpec(
            "surface_clean",
            "effect",
            (
                OrganSpec("effect", "clean"),
            ),
            anchor_deg=238,
            parent_id="surface_choice",
        ),
        VeinSpec(
            "surface_unclean",
            "effect",
            (
                OrganSpec("effect", "INVclean"),
            ),
            anchor_deg=302,
            parent_id="surface_choice",
        ),
        VeinSpec(
            "surface_visual",
            "effect",
            (
                OrganSpec("create", "CRxmark"),
                OrganSpec("duration", "3600time"),
            ),
            anchor_deg=235,
            parent_id="choice_count",
        ),
        VeinSpec(
            "matter_state",
            "effect",
            (
                OrganSpec("scope", "OBJxINVxLIFExSQxSQx1ft"),
                OrganSpec("connector", "bud", parent="matter_choice"),
                OrganSpec("duration", "3600time"),
            ),
            anchor_deg=185,
            parent_id="choice_count",
        ),
        VeinSpec(
            "matter_choice",
            "choice",
            (
                OrganSpec("choice_count", "1"),
            ),
            anchor_deg=150,
            parent_id="matter_state",
        ),
        VeinSpec(
            "matter_heat",
            "effect",
            (
                OrganSpec("connector", "bud", parent="matter_heat_inv"),
                OrganSpec("effect", "1HEAT"),
            ),
            anchor_deg=118,
            parent_id="matter_choice",
        ),
        VeinSpec(
            "matter_heat_inv",
            "effect",
            (
                OrganSpec("modifier", "INV"),
            ),
            anchor_deg=86,
            parent_id="matter_heat",
        ),
        VeinSpec(
            "matter_flavor",
            "effect",
            (
                OrganSpec("effect", "flavor"),
            ),
            anchor_deg=166,
            parent_id="matter_choice",
        ),
        VeinSpec(
            "minor_presence",
            "effect",
            (
                OrganSpec("limit", "<=HAND"),
                OrganSpec("connector", "bud", parent="presence_choice"),
                OrganSpec("duration", "6time"),
            ),
            anchor_deg=125,
            parent_id="choice_count",
        ),
        VeinSpec(
            "presence_choice",
            "choice",
            (
                OrganSpec("choice_count", "1"),
            ),
            anchor_deg=90,
            parent_id="minor_presence",
        ),
        VeinSpec(
            "trinket",
            "effect",
            (
                OrganSpec("create", "CRxOBJ"),
            ),
            anchor_deg=58,
            parent_id="presence_choice",
        ),
        VeinSpec(
            "image",
            "effect",
            (
                OrganSpec("create", "CRxVISxOBJ"),
            ),
            anchor_deg=122,
            parent_id="presence_choice",
        ),
    )
    arteries = (
        ArterySpec("choice_count", "sensory", "branch"),
        ArterySpec("choice_count", "ignition", "branch"),
        ArterySpec("ignition", "ignition_inv", "branch"),
        ArterySpec("choice_count", "surface_state", "branch"),
        ArterySpec("surface_state", "surface_choice", "branch"),
        ArterySpec("surface_choice", "surface_clean", "branch"),
        ArterySpec("surface_choice", "surface_unclean", "branch"),
        ArterySpec("choice_count", "surface_visual", "branch"),
        ArterySpec("choice_count", "matter_state", "branch"),
        ArterySpec("matter_state", "matter_choice", "branch"),
        ArterySpec("matter_choice", "matter_heat", "branch"),
        ArterySpec("matter_heat", "matter_heat_inv", "branch"),
        ArterySpec("matter_choice", "matter_flavor", "branch"),
        ArterySpec("choice_count", "minor_presence", "branch"),
        ArterySpec("minor_presence", "presence_choice", "branch"),
        ArterySpec("presence_choice", "trinket", "branch"),
        ArterySpec("presence_choice", "image", "branch"),
    )
    return SpellLogicGraph(veins=veins, arteries=arteries)


def _machimi_recipe_for_display(name: str) -> str:
    recipe = machimi.STANDARD_RECIPES.get(name.casefold(), "")
    recipe = re.sub(r"^\s*MIX\s*/\s*", "", recipe, flags=re.IGNORECASE)
    return recipe.strip()


def _build_web_graph(spell: Any) -> SpellLogicGraph:
    recipe = _machimi_recipe_for_display("web")
    veins = (
        VeinSpec(
            "zone",
            "target_area",
            (
                OrganSpec("target", get_symbol("shape", "point", "PT")),
                OrganSpec("range", "60ft"),
                OrganSpec("area", "cube20ft"),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "molecule",
            "molecule",
            (
                OrganSpec("machimi", recipe),
            ),
            anchor_deg=315,
        ),
        VeinSpec(
            "save",
            "save",
            (
                OrganSpec("target", get_symbol("entity", "creature", "CRE")),
                OrganSpec("save", "DEXSV"),
                OrganSpec("repeat", "6timecercle"),
            ),
            anchor_deg=245,
        ),
        VeinSpec(
            "status",
            "status",
            (
                OrganSpec("condition", get_symbol("condition", "restrained", "RST")),
            ),
            anchor_deg=165,
        ),
        VeinSpec(
            "detail",
            "effect",
            (
                OrganSpec("terrain", "DT"),
                OrganSpec("obscure", "LOBSC"),
                OrganSpec("barrier", "WEB"),
            ),
            anchor_deg=70,
            parent_id="molecule",
        ),
        VeinSpec(
            "check",
            "check",
            (
                OrganSpec("check", "STRCHK"),
            ),
            anchor_deg=115,
            parent_id="status",
        ),
        VeinSpec(
            "duration",
            "duration",
            (
                OrganSpec("duration", "3600time"),
            ),
            anchor_deg=220,
        ),
    )
    arteries = (
        ArterySpec("zone", "molecule", "create"),
        ArterySpec("molecule", "save", "apply"),
        ArterySpec("save", "status", "fail"),
        ArterySpec("check", "status", "remove"),
    )
    return SpellLogicGraph(veins=veins, arteries=arteries)


def _is_temp_life_retaliation(spell: Any) -> bool:
    text = _normalise_text_dice(_description_before_scaling(spell))
    return bool(
        re.search(r"\bgain\s+[^.]{0,40}\btemporary\s+hit\s+points?\b", text, re.IGNORECASE)
        and re.search(
            r"\bif\s+a\s+creature\s+hits?\s+you\s+with\s+a\s+melee\s+attack\s+"
            r"while\s+you\s+have\s+these\s+hit\s+points?\b[^.]{0,90}\b"
            r"creature\s+takes?\s+[^.]{0,50}\bdamage\b",
            text,
            re.IGNORECASE,
        )
    )


def _build_temp_life_retaliation_graph(spell: Any) -> SpellLogicGraph:
    temp_life = next(
        (organ for organ in _health_rule_organs(_description_before_scaling(spell)) if organ.kind == "temp_life"),
        OrganSpec("temp_life", "TLIFE"),
    )
    damage_organs = [
        *(OrganSpec("damage", value) for value in _extract_damage_values(spell)),
        *_type_organs(spell),
    ]
    duration = _short_duration(_get(spell, "duration"))
    veins = [
        VeinSpec(
            "target",
            "target",
            (OrganSpec("target", get_symbol("shape", "self", "SELF")),),
            anchor_deg=25,
        ),
        VeinSpec(
            "protect",
            "protect",
            (temp_life,),
            anchor_deg=315,
        ),
        VeinSpec(
            "retaliation_trigger",
            "trigger",
            (
                OrganSpec("trigger", "CRE+melee+OK+SELF"),
                OrganSpec("condition", "TLIFE>0"),
            ),
            anchor_deg=245,
            parent_id="protect",
        ),
        VeinSpec(
            "retaliation_damage",
            "damage",
            _dedupe_organs(damage_organs),
            anchor_deg=175,
            parent_id="retaliation_trigger",
        ),
    ]
    if duration and duration.casefold() != "instant":
        veins.append(
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", duration),),
                anchor_deg=220,
            )
        )
    return SpellLogicGraph(
        veins=tuple(veins),
        arteries=(ArterySpec("retaliation_trigger", "retaliation_damage", "apply"),),
    )


def _is_elemental_retaliation_shield(spell: Any) -> bool:
    text = _description_before_scaling(spell)
    return bool(
        re.search(r"\bwarm shield\s+or\s+a\s+chill shield\b", text, re.IGNORECASE)
        and re.search(r"\bwhenever\s+a\s+creature\b[^.]{0,80}\bhits?\s+you\s+with\s+a\s+melee\s+attack\b", text, re.IGNORECASE)
    )


def _build_elemental_retaliation_shield_graph(spell: Any) -> SpellLogicGraph:
    duration = _short_duration(_get(spell, "duration"))
    veins = [
        VeinSpec("target", "target", (OrganSpec("target", "SELF"),), anchor_deg=25),
        VeinSpec(
            "choice",
            "choice",
            (
                OrganSpec("symbol", ROLE_SYMBOLS.get("choice", "CH")),
                OrganSpec("choice_count", "1"),
            ),
            anchor_deg=315,
        ),
        VeinSpec(
            "choice_warm",
            "protect",
            (OrganSpec("option", "warm"), OrganSpec("resistance", "RES:cold")),
            anchor_deg=275,
            parent_id="choice",
        ),
        VeinSpec(
            "choice_chill",
            "protect",
            (OrganSpec("option", "chill"), OrganSpec("resistance", "RES:fire")),
            anchor_deg=235,
            parent_id="choice",
        ),
        VeinSpec(
            "protect",
            "protect",
            (
                OrganSpec("light", "bright10ft"),
                OrganSpec("light", "dim10ft"),
                OrganSpec("action", "ACT:DISMISS"),
            ),
            anchor_deg=220,
        ),
        VeinSpec(
            "retaliation_trigger",
            "trigger",
            (OrganSpec("trigger", "CRE+5ft+melee+OK+SELF"),),
            anchor_deg=155,
            parent_id="protect",
        ),
        VeinSpec(
            "warm_damage",
            "damage",
            (OrganSpec("damage", "2d8"), OrganSpec("type", "fire", skin=True)),
            anchor_deg=100,
            parent_id="choice_warm",
        ),
        VeinSpec(
            "chill_damage",
            "damage",
            (OrganSpec("damage", "2d8"), OrganSpec("type", "cold", skin=True)),
            anchor_deg=60,
            parent_id="choice_chill",
        ),
    ]
    if duration and duration.casefold() != "instant":
        veins.append(VeinSpec("duration", "duration", (OrganSpec("duration", duration),), anchor_deg=70))
    return SpellLogicGraph(
        veins=tuple(veins),
        arteries=(
            ArterySpec("choice", "choice_warm", "choose"),
            ArterySpec("choice", "choice_chill", "choose"),
            ArterySpec("choice", "protect", "apply"),
            ArterySpec("retaliation_trigger", "warm_damage", "apply"),
            ArterySpec("retaliation_trigger", "chill_damage", "apply"),
        ),
    )


def _build_calm_emotions_graph(spell: Any) -> SpellLogicGraph:
    duration = _short_duration(_get(spell, "duration")) or "60time"
    return SpellLogicGraph(
        veins=(
            VeinSpec(
                "zone",
                "target_area",
                (
                    OrganSpec("target", "PT"),
                    OrganSpec("range", "60ft"),
                    OrganSpec("area", "sph20ft"),
                    OrganSpec("target", "EACHHUM"),
                ),
                anchor_deg=25,
            ),
            VeinSpec(
                "save",
                "save",
                (OrganSpec("save", "CHASV"), OrganSpec("choice", "WILF")),
                anchor_deg=320,
            ),
            VeinSpec(
                "choice",
                "choice",
                (OrganSpec("symbol", "CH"), OrganSpec("choice_count", "1")),
                anchor_deg=270,
            ),
            VeinSpec(
                "choice_suppress",
                "effect",
                (
                    OrganSpec("option", "suppress"),
                    OrganSpec("effect", "suppress+CHM|FRT"),
                    OrganSpec("end", "END:resume+originalDuration"),
                ),
                anchor_deg=215,
                parent_id="choice",
            ),
            VeinSpec(
                "choice_indifferent",
                "condition",
                (
                    OrganSpec("option", "indifferent"),
                    OrganSpec("condition", "indifferent"),
                    OrganSpec("effect", "remove+hostile"),
                    OrganSpec("end", "D|witnessD:ally"),
                    OrganSpec("end", "END:hostile+unlessGM"),
                ),
                anchor_deg=155,
                parent_id="choice",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", duration),),
                anchor_deg=95,
            ),
        ),
        arteries=(
            ArterySpec("zone", "save", "apply"),
            ArterySpec("save", "choice", "fail"),
            ArterySpec("choice", "choice_suppress", "choose"),
            ArterySpec("choice", "choice_indifferent", "choose"),
        ),
    )


def _is_absorb_and_release(spell: Any) -> bool:
    text = _description_before_scaling(spell)
    return bool(
        re.search(r"\bresistance\s+to\s+the\s+triggering\s+damage\s+type\b", text, re.IGNORECASE)
        and re.search(r"\bfirst\s+time\s+you\s+hit\s+with\s+a\s+melee\s+attack\b", text, re.IGNORECASE)
    )


def _build_absorb_and_release_graph(spell: Any) -> SpellLogicGraph:
    duration = _short_duration(_get(spell, "duration"))
    damage = _extract_damage_values(spell)
    veins = [
        VeinSpec("target", "target", (OrganSpec("target", "SELF"),), anchor_deg=25),
        VeinSpec(
            "protect",
            "protect",
            (
                OrganSpec("resistance", "RES:TRG"),
                OrganSpec("type", "TRG=acid|cold|fire|lightning|thunder"),
            ),
            anchor_deg=315,
        ),
        VeinSpec(
            "release_trigger",
            "trigger",
            (
                OrganSpec("count", "1"),
                OrganSpec("trigger", "melee+OK"),
                OrganSpec("duration", "6time"),
            ),
            anchor_deg=230,
            parent_id="protect",
        ),
        VeinSpec(
            "release_damage",
            "damage",
            (
                *(OrganSpec("damage", value) for value in damage),
                OrganSpec("type_mode", "TRG"),
                OrganSpec("end", "END"),
            ),
            anchor_deg=160,
            parent_id="release_trigger",
        ),
    ]
    if duration and duration.casefold() != "instant":
        veins.append(VeinSpec("duration", "duration", (OrganSpec("duration", duration),), anchor_deg=220))
    return SpellLogicGraph(
        veins=tuple(veins),
        arteries=(ArterySpec("release_trigger", "release_damage", "apply"),),
    )


def _is_hit_point_pool_spell(spell: Any) -> bool:
    text = _normalise_text_dice(_description_before_scaling(spell))
    return bool(re.search(r"\btotal\s+is\s+how\s+many\s+hit\s+points?\s+of\s+creatures?\s+this\s+spell\s+can\s+affect\b", text, re.IGNORECASE))


def _build_hit_point_pool_graph(spell: Any) -> SpellLogicGraph:
    range_value = _short_range(_get(spell, "range"))
    area_value = _short_area(_get(spell, "area")) or _short_area(_description(spell))
    pool_value = _extract_damage_dice(spell) or next(
        (organ.value for organ in _literal_detail_organs(spell, []) if organ.kind == "dice"),
        "POOL",
    )
    target_organs = [OrganSpec("target", get_symbol("entity", "creature", "CRE"))]
    if range_value:
        target_organs.append(OrganSpec("range", "SELF" if range_value.casefold() == "self" else range_value))
    if area_value:
        target_organs.append(OrganSpec("area", area_value))
    text = _description_before_scaling(spell)
    condition_value = (
        get_symbol("condition", "unconscious", "UNC")
        if re.search(r"\bfalls?\s+unconscious\b", text, re.IGNORECASE)
        else get_symbol("condition", "blinded", "BLD")
    )
    veins = [
        VeinSpec("zone", "target_area", tuple(target_organs), anchor_deg=25),
        VeinSpec(
            "pool",
            "effect",
            (
                OrganSpec("pool", f"POOL={pool_value}"),
                OrganSpec("pool_rule", "ORDER:LIFE_ASC"),
                OrganSpec("pool_rule", "LIFE<=POOL"),
                OrganSpec("pool_rule", "POOL-LIFE"),
            ),
            anchor_deg=315,
        ),
        VeinSpec(
            "condition",
            "condition",
            (OrganSpec("condition", condition_value),),
            anchor_deg=220,
            parent_id="pool",
        ),
    ]
    arteries = [ArterySpec("pool", "condition", "apply")]
    if re.search(r"\bsleeper\s+takes?\s+damage\b[^.]{0,80}\bshake\s+or\s+slap\b", text, re.IGNORECASE):
        veins.append(
            VeinSpec(
                "wake",
                "check",
                (OrganSpec("end", "D+ACT:WAKE"),),
                anchor_deg=150,
                parent_id="condition",
            )
        )
        arteries.append(ArterySpec("wake", "condition", "remove"))
    exception_organs = tuple(
        organ for organ in _semantic_effect_organs(spell)
        if organ.kind == "exception"
    )
    if exception_organs:
        veins.append(
            VeinSpec("target_exceptions", "target_detail", exception_organs, anchor_deg=90, parent_id="zone")
        )
    duration = _short_duration(_get(spell, "duration"))
    if duration and duration.casefold() != "instant":
        veins.append(VeinSpec("duration", "duration", (OrganSpec("duration", duration),), anchor_deg=70))
    return SpellLogicGraph(veins=tuple(veins), arteries=tuple(arteries))


def _is_next_hit_enhancement(spell: Any) -> bool:
    text = _description_before_scaling(spell)
    return bool(re.search(r"\b(?:the\s+next\s+time|the\s+first\s+time|first\s+time)\s+you\s+hit\b", text, re.IGNORECASE))


def _is_continuous_hit_enhancement(spell: Any) -> bool:
    text = _normalise_text_dice(_description_before_scaling(spell))
    if _is_next_hit_enhancement(spell):
        return False
    elemental_weapon_pattern = re.search(
        r"\bweapon\s+has\s+a\s+\+\d+\s+bonus\s+to\s+attack\s+rolls?\s+and\s+deals?\s+an?\s+extra\s+\d+d\d+\s+damage\b",
        text,
        re.IGNORECASE,
    )
    if re.search(r"\bchoose\b[^.]{0,90}\bfollowing\b", text, re.IGNORECASE) and not elemental_weapon_pattern:
        return False
    if re.search(r"\bmake\s+a\s+melee\s+attack\s+with\s+it\b", text, re.IGNORECASE):
        return False
    return bool(elemental_weapon_pattern or
        re.search(
            r"\b(?:any\s+attack\s+you\s+make\s+deals|when\s+you\s+hit\s+(?:a\s+)?target\s+with\s+a\s+weapon\s+attack|"
            r"attacks?[^.]{0,70}\bdeals?\s+an?\s+extra|each\s+[^.]{0,90}\bdeals?\s+an?\s+extra\s+[^.]{0,60}\bdamage\s+when\s+(?:it|they)\s+hits?)",
            text,
            re.IGNORECASE,
        )
    )


def _restructure_next_hit_graph(spell: Any, graph: SpellLogicGraph) -> SpellLogicGraph:
    vein_by_id = {vein.id: vein for vein in graph.veins}
    damage = next((vein for vein in graph.veins if vein.role == "damage" and not vein.parent_id), None)
    target = next((vein for vein in graph.veins if vein.role in {"target", "target_area"} and not vein.parent_id), None)
    if not damage or not target:
        return graph

    text = _normalise_text_dice(_description_before_scaling(spell))
    low = text.casefold()
    continuous_hit = _is_continuous_hit_enhancement(spell)
    one_hit = not continuous_hit or bool(re.search(r"\bonce\s+before\s+the\s+spell\s+ends\b", low))
    trigger_prefix = "1+" if one_hit else ""
    if "ranged weapon attack" in low:
        trigger_formula = f"{trigger_prefix}ranged+OK"
    elif "melee weapon attack" in low or "melee attack" in low:
        trigger_formula = f"{trigger_prefix}melee+OK"
    else:
        trigger_formula = f"{trigger_prefix}rangedmelee+OK"
    save = vein_by_id.get("save")
    condition = vein_by_id.get("condition")
    duration_vein = vein_by_id.get("duration")
    support = next(
        (vein for vein in graph.veins if vein.role in {"summon", "transform"} and not vein.parent_id),
        None,
    )
    post_end_save = bool(re.search(r"\bimmediately\s+after\s+the\s+spell\s+ends?\b[^.]{0,100}\bsaving\s+throw\b", low))
    save_gates_damage = bool(
        re.search(r"\b(?:failed\s+save|save\s+fails?)\b[^.]{0,100}\b(?:takes?|damage)\b", low)
        and not re.search(r"\battack\s+deals?\s+an?\s+extra\s+\d+d\d+\b", low)
    )
    condition_gates_damage = bool(re.search(r"\bwhile\s+restrained\b[^.]{0,80}\btakes?\s+\d+d\d+\b", low))
    repeating_ignite = bool(re.search(r"\bcauses?\s+the\s+target\s+to\s+ignite\b", low))
    threshold_banish = bool(re.search(r"\breduces?\s+the\s+target\s+to\s+50\s+hit\s+points?\s+or\s+fewer\b", low))

    armed_organs = [OrganSpec("weapon_rule", "WPN+")]
    attack_bonus = re.search(r"\bweapon\s+has\s+a\s+\+(\d+)\s+bonus\s+to\s+attack\s+rolls?\b", low)
    if attack_bonus:
        armed_organs.append(OrganSpec("roll_rule", f"ATK+{attack_bonus.group(1)}"))
    armed = VeinSpec(
        "armed_effect",
        "effect",
        tuple(armed_organs),
        anchor_deg=315,
        parent_id=support.id if support else None,
    )
    trigger = VeinSpec(
        "hit_trigger",
        "trigger",
        (OrganSpec("trigger", trigger_formula),),
        anchor_deg=245,
        parent_id="armed_effect",
    )

    new_veins: list[VeinSpec] = []
    inserted = False
    choice_root = next((vein for vein in graph.veins if vein.role == "choice" and not vein.parent_id), None)
    insert_after_id = choice_root.id if choice_root else target.id
    for vein in graph.veins:
        if vein.id == insert_after_id:
            new_veins.append(vein)
            new_veins.extend((armed, trigger))
            inserted = True
            continue
        parent_id = vein.parent_id
        if vein.id == damage.id:
            parent_id = "condition" if condition_gates_damage and condition else "save" if save_gates_damage and save else "hit_trigger"
            if not condition_gates_damage and not save_gates_damage:
                direct_organs = tuple(
                    organ for organ in vein.organs
                    if organ.kind not in {"duration", "repeat", "trigger"}
                    and organ.value not in {"6time", "TRG"}
                )
                vein = VeinSpec(vein.id, vein.role, direct_organs, vein.anchor_deg, parent_id)
                new_veins.append(vein)
                continue
        elif vein.id == "save":
            parent_id = "duration" if post_end_save and duration_vein else "ignite" if repeating_ignite else "hit_trigger"
            organs = list(vein.organs)
            if post_end_save:
                organs.append(OrganSpec("trigger", "END"))
            if repeating_ignite and not any(organ.value == "6timecercle" for organ in organs):
                organs.append(OrganSpec("repeat", "6timecercle"))
                organs.append(OrganSpec("end", "S:END"))
            vein = VeinSpec(vein.id, vein.role, tuple(organs), vein.anchor_deg, parent_id)
            new_veins.append(vein)
            continue
        elif vein.id == "condition":
            parent_id = "threshold" if threshold_banish else "save" if save else "hit_trigger"
        elif vein.id.startswith("detail"):
            filtered_organs = tuple(organ for organ in vein.organs if organ.kind != "damage_rule")
            if threshold_banish and any(organ.value in {"BANISH", "PLANE"} for organ in filtered_organs):
                parent_id = "threshold"
            if repeating_ignite:
                filtered_organs = tuple(organ for organ in filtered_organs if organ.value != "IGNITE")
            if continuous_hit and parent_id == damage.id:
                if any(organ.value == "NO:HEAL" for organ in filtered_organs):
                    parent_id = damage.id
                else:
                    filtered_organs = tuple(
                        organ for organ in filtered_organs
                        if organ.value not in {value for value in (damage.organs[0].value if damage.organs else "",)}
                    )
                    parent_id = "armed_effect"
            if not filtered_organs:
                continue
            vein = VeinSpec(vein.id, vein.role, filtered_organs, vein.anchor_deg, parent_id)
            new_veins.append(vein)
            continue
        new_veins.append(VeinSpec(vein.id, vein.role, vein.organs, vein.anchor_deg, parent_id))
    if not inserted:
        return graph

    removed_pairs = {
        tuple(sorted(pair))
        for pair in ((target.id, "save"), ("save", damage.id), (damage.id, "condition"))
    }
    arteries = [
        artery for artery in graph.arteries
        if tuple(sorted((artery.source, artery.target))) not in removed_pairs
        and not (artery.target == damage.id and artery.source != "choice")
    ]
    if support:
        arteries.append(ArterySpec(support.id, "armed_effect", "apply"))
    if save and not repeating_ignite and not post_end_save:
        arteries.append(ArterySpec("hit_trigger", "save", "apply"))
    if condition_gates_damage and condition:
        arteries.append(ArterySpec("condition", damage.id, "repeat"))
    elif save_gates_damage and save:
        operator = "success_half" if _has_half_success(spell) else "fail"
        arteries.append(ArterySpec("save", damage.id, operator))
    else:
        arteries.append(ArterySpec("hit_trigger", damage.id, "apply"))
    if condition:
        condition_source = "threshold" if threshold_banish else "save" if save else "hit_trigger"
        arteries.append(ArterySpec(condition_source, "condition", "debuff"))
    if threshold_banish:
        new_veins.append(
            VeinSpec(
                "threshold",
                "trigger",
                (OrganSpec("threshold", "LIFE<=50"),),
                anchor_deg=105,
                parent_id=damage.id,
            )
        )
    if repeating_ignite and save:
        new_veins.extend(
            (
                VeinSpec(
                    "ignite",
                    "status",
                    (OrganSpec("ignite", "IGNITE"),),
                    anchor_deg=130,
                    parent_id=damage.id,
                ),
                VeinSpec(
                    "douse",
                    "check",
                    (
                        OrganSpec("target", "CRE+5ft"),
                        OrganSpec("action", "ACT"),
                        OrganSpec("element", "water"),
                    ),
                    anchor_deg=75,
                    parent_id="ignite",
                ),
            )
        )
        arteries.append(ArterySpec(damage.id, "ignite", "apply"))
        arteries.append(ArterySpec("ignite", "save", "repeat"))
        arteries.append(ArterySpec("douse", "ignite", "remove"))
        repeat_id = "repeat_damage"
        new_veins.append(
            VeinSpec(
                repeat_id,
                "damage",
                tuple(
                    organ for organ in damage.organs
                    if organ.kind not in {"duration", "repeat", "trigger"}
                    and organ.value not in {"6time", "TRG"}
                ),
                anchor_deg=120,
                parent_id="save",
            )
        )
        arteries.append(ArterySpec("save", repeat_id, "fail"))
    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(new_veins)),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


def _dedupe_arteries(arteries: list[ArterySpec]) -> list[ArterySpec]:
    out: list[ArterySpec] = []
    seen: set[tuple[str, str, str]] = set()
    for artery in arteries:
        key = (artery.source, artery.target, artery.operator)
        if key not in seen:
            seen.add(key)
            out.append(artery)
    return out


def _parent_first_veins(veins: list[VeinSpec]) -> list[VeinSpec]:
    ordered: list[VeinSpec] = []
    pending = list(veins)
    placed: set[str] = set()
    while pending:
        progress = False
        for vein in list(pending):
            if vein.parent_id and vein.parent_id not in placed:
                continue
            ordered.append(vein)
            placed.add(vein.id)
            pending.remove(vein)
            progress = True
        if not progress:
            ordered.extend(pending)
            break
    return ordered


def _is_holy_weapon_pattern(spell: Any) -> bool:
    text = _description_before_scaling(spell)
    return bool(
        re.search(r"\bimbue\s+a\s+weapon\b[^.]{0,40}\bholy\s+power\b", text, re.IGNORECASE)
        and re.search(r"\bburst\s+of\s+radiance\b", text, re.IGNORECASE)
    )


def _build_holy_weapon_graph(spell: Any) -> SpellLogicGraph:
    duration = _short_duration(_get(spell, "duration"))
    veins = [
        VeinSpec(
            "target",
            "target",
            (OrganSpec("target", "WPN"), OrganSpec("range", "touch")),
            anchor_deg=25,
        ),
        VeinSpec(
            "imbue",
            "effect",
            (
                OrganSpec("weapon_rule", "WPN+"),
                OrganSpec("weapon_rule", "WPN:MAGIC"),
                OrganSpec("light", "bright30ft"),
                OrganSpec("light", "dim30ft"),
            ),
            anchor_deg=315,
        ),
        VeinSpec(
            "hit_trigger",
            "trigger",
            (OrganSpec("trigger", "rangedmelee+OK"),),
            anchor_deg=250,
            parent_id="imbue",
        ),
        VeinSpec(
            "hit_damage",
            "damage",
            (OrganSpec("damage", "2d8"), OrganSpec("type", "radiant")),
            anchor_deg=195,
            parent_id="hit_trigger",
        ),
        VeinSpec(
            "burst_trigger",
            "trigger",
            (OrganSpec("action", "BA+DISMISS+END"),),
            anchor_deg=145,
            parent_id="imbue",
        ),
        VeinSpec(
            "burst_zone",
            "target_area",
            (
                OrganSpec("target", "CRE+CH"),
                OrganSpec("count", "EACH"),
                OrganSpec("vision", "vision30ft"),
                OrganSpec("area", "sph30ft"),
            ),
            anchor_deg=95,
            parent_id="burst_trigger",
        ),
        VeinSpec(
            "save",
            "save",
            (OrganSpec("symbol", "SV"), OrganSpec("save", "CON")),
            anchor_deg=45,
            parent_id="burst_zone",
        ),
        VeinSpec(
            "burst_damage",
            "damage",
            (OrganSpec("damage", "4d8"), OrganSpec("type", "radiant")),
            anchor_deg=0,
            parent_id="save",
        ),
        VeinSpec(
            "blinded",
            "condition",
            (OrganSpec("condition", get_symbol("condition", "blinded", "BLD")),),
            anchor_deg=330,
            parent_id="save",
        ),
        VeinSpec(
            "repeat_save",
            "save_detail",
            (OrganSpec("save", "CONSV"), OrganSpec("repeat", "6timecercle")),
            anchor_deg=285,
            parent_id="blinded",
        ),
    ]
    if duration and duration.casefold() != "instant":
        veins.append(VeinSpec("duration", "duration", (OrganSpec("duration", duration),), anchor_deg=220))
    return SpellLogicGraph(
        veins=tuple(veins),
        arteries=(
            ArterySpec("hit_trigger", "hit_damage", "apply"),
            ArterySpec("burst_trigger", "burst_zone", "apply"),
            ArterySpec("burst_zone", "save", "apply"),
            ArterySpec("save", "burst_damage", "success_half"),
            ArterySpec("save", "blinded", "fail"),
            ArterySpec("repeat_save", "blinded", "remove"),
        ),
    )


def _add_break_on_damage_dependency(spell: Any, graph: SpellLogicGraph) -> SpellLogicGraph:
    text = _description_before_scaling(spell)
    break_match = re.search(
        r"\b(?:spell|effect)\s+ends?[^.]{0,90}\b(?:takes?|take)\s+(?:any\s+)?damage\b|"
        r"\bif\s+(?:it|the\s+target|you|the\s+sleeper)\b[^.]{0,50}\btakes?\s+(?:any\s+)?damage\b[^.]{0,100}\b(?:spell|effect)\s+ends?\b|"
        r"\buntil\s+[^.]{0,80}\b(?:takes?|take)\s+damage\b",
        text,
        re.IGNORECASE,
    )
    if not break_match or any(vein.id == "break_trigger" for vein in graph.veins):
        return graph
    condition = next((vein for vein in graph.veins if vein.role in {"condition", "status"}), None)
    duration = next((vein for vein in graph.veins if vein.role == "duration" and not vein.parent_id), None)
    parent_id = condition.id if condition else duration.id if duration else None
    if not parent_id:
        return graph
    clause = break_match.group(0).casefold()
    value = "D+ACT:WAKE" if re.search(r"\b(?:shake|slap|action)\b", clause) else "D:END"
    trigger = VeinSpec(
        "break_trigger",
        "trigger",
        (OrganSpec("end", value),),
        anchor_deg=135,
        parent_id=parent_id,
    )
    arteries = list(graph.arteries)
    if condition:
        arteries.append(ArterySpec("break_trigger", condition.id, "remove"))
    return SpellLogicGraph(
        veins=tuple(_parent_first_veins([*graph.veins, trigger])),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


def _annotate_timed_damage_triggers(spell: Any, graph: SpellLogicGraph) -> SpellLogicGraph:
    text = _normalise_text_dice(_description_before_scaling(spell))
    additions: dict[str, list[OrganSpec]] = {}
    save = next((vein for vein in graph.veins if vein.role == "save"), None)
    damage = next((vein for vein in graph.veins if vein.role == "damage"), None)
    if not damage:
        return graph

    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        slow = sentence.casefold()
        if "damage" not in slow:
            continue
        trigger_value = ""
        if re.search(r"\benters?\b[^.]{0,80}\bfirst\s+time\b|\bfirst\s+time\b[^.]{0,80}\benters?\b", slow):
            trigger_value = "CRE+enter+6timecercle"
        if re.search(r"\bstarts?\s+(?:its|their)\s+turn\b", slow):
            trigger_value = f"{trigger_value}|start+6timecercle" if trigger_value else "CRE+start+6timecercle"
        if re.search(r"\bends?\s+(?:its|their)\s+turn\b", slow):
            trigger_value = f"{trigger_value}|end+6timecercle" if trigger_value else "CRE+end+6timecercle"
        moved = re.search(r"\bmoves?\s+(?:into|within|through)\b", slow)
        per_distance = re.search(r"\bfor\s+every\s+(\d+)\s*(?:feet|foot|ft)\b", slow)
        if moved:
            move_value = f"CRE+MV+{per_distance.group(1)}ft+cercle" if per_distance else "CRE+MV+cercle"
            trigger_value = f"{trigger_value}|{move_value}" if trigger_value else move_value
        if re.search(r"\bspace\s+the\s+wall\s+enters\b|\bwall\s+enters\b", slow):
            trigger_value = f"{trigger_value}|CRE+enter+cercle" if trigger_value else "CRE+enter+cercle"
        if not trigger_value:
            continue
        parent = save if save and re.search(r"\bsaving\s+throw\b|\bfailed\s+save\b", slow) else damage
        additions.setdefault(parent.id, []).append(OrganSpec("trigger", trigger_value))

    if not additions:
        return graph
    veins: list[VeinSpec] = []
    for vein in graph.veins:
        extra = additions.get(vein.id, [])
        veins.append(
            VeinSpec(
                vein.id,
                vein.role,
                _dedupe_organs([*vein.organs, *extra]),
                vein.anchor_deg,
                vein.parent_id,
            )
        )
    return SpellLogicGraph(veins=tuple(veins), arteries=graph.arteries)


def _is_split_start_end_damage(spell: Any) -> bool:
    text = _normalise_text_dice(_description_before_scaling(spell))
    return bool(
        re.search(r"\bstarts?\s+its\s+turn\b[^.]{0,80}\b\d+d\d+\s+cold\s+damage\b", text, re.IGNORECASE)
        and re.search(r"\bends?\s+its\s+turn\b[^.]{0,100}\bsaving\s+throw\b[^.]{0,80}\b\d+d\d+\s+acid\s+damage\b", text, re.IGNORECASE)
    )


def _build_split_start_end_damage_graph(spell: Any) -> SpellLogicGraph:
    range_value = _short_range(_get(spell, "range"))
    area_value = _short_area(_get(spell, "area")) or _short_area(_description(spell))
    duration = _short_duration(_get(spell, "duration"))
    veins = [
        VeinSpec(
            "zone",
            "target_area",
            (
                OrganSpec("target", "PT"),
                OrganSpec("range", range_value),
                OrganSpec("area", area_value),
            ),
            anchor_deg=25,
        ),
        VeinSpec(
            "environment",
            "effect",
            (
                OrganSpec("terrain", "DT"),
                OrganSpec("light", "NO:LIGHT"),
                OrganSpec("sound", "SOUND30ft"),
            ),
            anchor_deg=315,
            parent_id="zone",
        ),
        VeinSpec(
            "blind",
            "condition",
            (OrganSpec("condition", "BLD"), OrganSpec("constraint", "inside")),
            anchor_deg=265,
            parent_id="zone",
        ),
        VeinSpec(
            "start_trigger",
            "trigger",
            (OrganSpec("trigger", "CRE+start+6timecercle"),),
            anchor_deg=215,
            parent_id="zone",
        ),
        VeinSpec(
            "cold_damage",
            "damage",
            (OrganSpec("damage", "2d6"), OrganSpec("type", "cold")),
            anchor_deg=165,
            parent_id="start_trigger",
        ),
        VeinSpec(
            "end_trigger",
            "trigger",
            (OrganSpec("trigger", "CRE+end+6timecercle"),),
            anchor_deg=115,
            parent_id="zone",
        ),
        VeinSpec(
            "save",
            "save",
            (OrganSpec("symbol", "SV"), OrganSpec("save", "DEX")),
            anchor_deg=65,
            parent_id="end_trigger",
        ),
        VeinSpec(
            "acid_damage",
            "damage",
            (OrganSpec("damage", "2d6"), OrganSpec("type", "acid")),
            anchor_deg=15,
            parent_id="save",
        ),
    ]
    if duration and duration.casefold() != "instant":
        veins.append(VeinSpec("duration", "duration", (OrganSpec("duration", duration),), anchor_deg=220))
    return SpellLogicGraph(
        veins=tuple(veins),
        arteries=(
            ArterySpec("start_trigger", "cold_damage", "apply"),
            ArterySpec("end_trigger", "save", "apply"),
            ArterySpec("save", "acid_damage", "fail"),
        ),
    )


def _is_booming_weapon_pattern(spell: Any) -> bool:
    return bool(re.search(r"\bsheathed\s+in\s+booming\s+energy\b", _description_before_scaling(spell), re.IGNORECASE))


def _build_booming_weapon_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec("attack", "attack", (OrganSpec("attack", "melee"),), anchor_deg=70),
            VeinSpec(
                "target",
                "target",
                (OrganSpec("count", "1CRE"), OrganSpec("range", "5ft")),
                anchor_deg=25,
            ),
            VeinSpec(
                "weapon_effect",
                "effect",
                (OrganSpec("weapon_rule", "WPN"),),
                anchor_deg=315,
                parent_id="target",
            ),
            VeinSpec(
                "booming",
                "status",
                (OrganSpec("spell_ref", "BoomingBlade"), OrganSpec("duration", "6time")),
                anchor_deg=245,
                parent_id="weapon_effect",
            ),
            VeinSpec(
                "move_trigger",
                "trigger",
                (OrganSpec("trigger", "WIL+MV>=5ft"),),
                anchor_deg=175,
                parent_id="booming",
            ),
            VeinSpec(
                "damage",
                "damage",
                (OrganSpec("damage", "1d8"), OrganSpec("type", "thunder"), OrganSpec("end", "END")),
                anchor_deg=105,
                parent_id="move_trigger",
            ),
        ),
        arteries=(
            ArterySpec("attack", "target", "apply"),
            ArterySpec("target", "weapon_effect", "apply"),
            ArterySpec("weapon_effect", "booming", "apply"),
            ArterySpec("move_trigger", "damage", "apply"),
        ),
    )


def _is_leaping_flame_weapon_pattern(spell: Any) -> bool:
    return bool(re.search(r"\bgreen\s+fire\s+to\s+leap\s+from\s+the\s+target\b", _description_before_scaling(spell), re.IGNORECASE))


def _build_leaping_flame_weapon_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec("attack", "attack", (OrganSpec("attack", "melee"),), anchor_deg=70),
            VeinSpec(
                "target",
                "target",
                (OrganSpec("count", "1CRE"), OrganSpec("range", "5ft")),
                anchor_deg=25,
            ),
            VeinSpec(
                "weapon_effect",
                "effect",
                (OrganSpec("weapon_rule", "WPN"),),
                anchor_deg=315,
                parent_id="target",
            ),
            VeinSpec(
                "leap_target",
                "target",
                (
                    OrganSpec("count", "1CRE+CH"),
                    OrganSpec("vision", "vision5ft"),
                    OrganSpec("constraint", "DIFF"),
                ),
                anchor_deg=230,
                parent_id="weapon_effect",
            ),
            VeinSpec(
                "damage",
                "damage",
                (OrganSpec("damage", "MOD"), OrganSpec("type", "fire")),
                anchor_deg=160,
                parent_id="leap_target",
            ),
        ),
        arteries=(
            ArterySpec("attack", "target", "apply"),
            ArterySpec("target", "weapon_effect", "apply"),
            ArterySpec("weapon_effect", "leap_target", "apply"),
            ArterySpec("leap_target", "damage", "apply"),
        ),
    )


def _damage_clause_events(spell: Any) -> list[tuple[str, tuple[OrganSpec, ...]]]:
    text = _normalise_text_dice(_description_before_scaling(spell))
    damage_types = "|".join(_DAMAGE_TYPE_WORDS)
    events: list[tuple[str, tuple[OrganSpec, ...]]] = []
    sentences = [sentence for sentence in re.split(r"(?<=[.!?])\s+|\n+", text) if _clean(sentence)]
    for index, sentence in enumerate(sentences):
        organs: list[OrganSpec] = []
        for match in re.finditer(rf"\b(\d+d\d+|\d+)\s+({damage_types})\s+damage\b", sentence, re.IGNORECASE):
            _append_unique_organ(organs, OrganSpec("damage", _normalise_damage_formula(match.group(1))))
            _append_unique_organ(organs, OrganSpec("type", match.group(2).casefold(), skin=True))
        if organs:
            context_parts: list[str] = []
            current_low = sentence.casefold()
            if index > 0 and not re.search(r"\bsaving\s+throw\b", current_low):
                previous = sentences[index - 1]
                if (
                    re.search(r"\bsaving\s+throw\b|\bfirst\s+time\b|\bstarts?\s+(?:its|their)\s+turn\b|\bends?\s+(?:its|their)\s+turn\b", previous, re.IGNORECASE)
                    and re.search(r"^\s*(?:on\s+a\s+failed\s+save|that\s+creature|it\s+takes?|the\s+target\s+takes?)\b", sentence, re.IGNORECASE)
                ):
                    context_parts.append(previous)
            context_parts.append(sentence)
            for following in sentences[index + 1:index + 3]:
                if re.search(rf"\b(?:\d+d\d+|\d+)\s+(?:{damage_types})\s+damage\b", following, re.IGNORECASE):
                    break
                if re.search(r"\bon\s+a\s+successful\s+save\b[^.]{0,100}\bhalf\b", following, re.IGNORECASE):
                    context_parts.append(following)
                    break
            events.append((" ".join(context_parts), tuple(organs)))
    return events


def _event_trigger_formula(sentence: str) -> str:
    low = sentence.casefold()
    parts: list[str] = []
    if re.search(r"\bcritical\s+hit\b", low):
        parts.append("CRIT")
    elif re.search(r"\bon\s+a\s+hit\b|\bwhen\s+[^.]{0,50}\bhits?\b", low):
        parts.append("rangedmelee+OK")
    if re.search(r"\benters?\b", low):
        parts.append("enter")
    if re.search(r"\bstarts?\s+(?:its|their)\s+turn\b", low):
        parts.append("start+6timecercle")
    if re.search(r"\bends?\s+(?:its|their)\s+turn\b", low):
        parts.append("end+6timecercle")
    if re.search(r"\bmoves?\s+(?:into|within|through|out)\b", low):
        parts.append("MV")
    if re.search(r"\buse\s+your\s+action\s+on\s+each\s+of\s+your\s+turns\b|\bas\s+an\s+action\s+on\s+each\s+turn\b", low):
        parts.append("ACT+6timecercle")
    if re.search(r"\bfirst\s+time\b", low):
        parts.insert(0, "1")
    return "+".join(dict.fromkeys(parts))


def _event_save_ability(sentence: str, fallback: str) -> str:
    for word, symbol in _SAVE_WORDS.items():
        if re.search(rf"\b{word}\s+saving\s+throw\b", sentence, re.IGNORECASE):
            return symbol
    return fallback


def _split_multi_damage_events(spell: Any, graph: SpellLogicGraph) -> SpellLogicGraph:
    events = _damage_clause_events(spell)
    damage_veins = [vein for vein in graph.veins if vein.role == "damage"]
    if len(events) < 2 or len(damage_veins) >= len(events):
        return graph
    original_damage = damage_veins[0]
    original_save = next((vein for vein in graph.veins if vein.role == "save" and not vein.parent_id), None)
    choice = next((vein for vein in graph.veins if vein.role == "choice" and not vein.parent_id), None)
    target = next((vein for vein in graph.veins if vein.role in {"target", "target_area"} and not vein.parent_id), None)
    effect = next((vein for vein in graph.veins if vein.role in {"effect", "summon", "transform"} and not vein.parent_id), None)
    anchor = choice or effect or target
    if not anchor:
        return graph

    fallback_save = ""
    if original_save:
        fallback_save = next((organ.value for organ in original_save.organs if organ.kind == "save"), "")

    new_event_veins: list[VeinSpec] = []
    new_arteries: list[ArterySpec] = []
    first_resolution_id = ""
    first_save_id = ""
    for index, (sentence, organs) in enumerate(events, start=1):
        damage_id = f"damage_event{index}"
        low = sentence.casefold()
        has_save = bool(re.search(r"\bsaving\s+throw\b|\bfailed\s+save\b|\bsuccessful\s+save\b", low))
        trigger_formula = _event_trigger_formula(sentence)
        parent_id = anchor.id
        if has_save:
            save_id = f"save_event{index}"
            ability = _event_save_ability(sentence, fallback_save) or "SV"
            save_organs = [OrganSpec("symbol", "SV"), OrganSpec("save", ability)]
            if trigger_formula:
                save_organs.append(OrganSpec("trigger", trigger_formula))
            new_event_veins.append(
                VeinSpec(save_id, "save", tuple(save_organs), anchor_deg=260 - index * 18, parent_id=anchor.id)
            )
            parent_id = save_id
            first_save_id = first_save_id or save_id
            if re.search(r"\bon\s+a\s+successful\s+save\b", low) and not re.search(r"\bfailed\s+save\b", low):
                operator = "success"
            elif re.search(r"\bhalf\s+as\s+much\b|\bhalf\s+damage\b", low):
                operator = "success_half"
            else:
                operator = "fail"
            new_arteries.append(ArterySpec(save_id, damage_id, operator))
            first_resolution_id = first_resolution_id or save_id
        elif trigger_formula or re.search(r"\bif\b|\bwhen\b|\bwhenever\b|\beach\s+round\b", low):
            trigger_id = f"trigger_event{index}"
            if not trigger_formula:
                condition = re.split(r"\b(?:takes?|deals?)\b", sentence, maxsplit=1, flags=re.IGNORECASE)[0]
                trigger_formula = "RULE:" + _clean(condition)[:80]
            new_event_veins.append(
                VeinSpec(
                    trigger_id,
                    "trigger",
                    (OrganSpec("trigger", trigger_formula),),
                    anchor_deg=260 - index * 18,
                    parent_id=anchor.id,
                )
            )
            parent_id = trigger_id
            new_arteries.append(ArterySpec(trigger_id, damage_id, "apply"))
            first_resolution_id = first_resolution_id or trigger_id
        new_event_veins.append(
            VeinSpec(damage_id, "damage", organs, anchor_deg=230 - index * 18, parent_id=parent_id)
        )
        first_resolution_id = first_resolution_id or damage_id

    removed_ids = {original_damage.id}
    if original_save:
        removed_ids.add(original_save.id)
    veins: list[VeinSpec] = []
    for vein in graph.veins:
        if vein.id in removed_ids:
            continue
        parent_id = vein.parent_id
        if parent_id == original_damage.id:
            parent_id = first_resolution_id or anchor.id
        elif original_save and parent_id == original_save.id:
            parent_id = first_save_id or first_resolution_id or anchor.id
        veins.append(VeinSpec(vein.id, vein.role, vein.organs, vein.anchor_deg, parent_id))
    insert_at = next((i + 1 for i, vein in enumerate(veins) if vein.id == anchor.id), len(veins))
    veins[insert_at:insert_at] = new_event_veins

    arteries = [
        artery for artery in graph.arteries
        if artery.source not in removed_ids and artery.target not in removed_ids
    ]
    condition = next((vein for vein in veins if vein.role in {"condition", "status"}), None)
    if condition and first_save_id:
        arteries.append(ArterySpec(first_save_id, condition.id, "debuff"))
    arteries.extend(new_arteries)
    low_text = _normalise_text_dice(_description_before_scaling(spell)).casefold()
    has_timing = any(
        organ.kind in {"trigger", "repeat"}
        for vein in veins
        for organ in vein.organs
    )
    if not has_timing and re.search(
        r"\bat\s+the\s+(?:start|end)\s+of\b|\beach\s+of\s+its\s+turns\b|"
        r"\bon\s+each\s+of\s+your\s+turns\b|\brepeat\s+the\s+saving\s+throw\b",
        low_text,
    ):
        timing_parts: list[str] = []
        if re.search(r"\bstart\s+of\b|\bat\s+the\s+start\b", low_text):
            timing_parts.append("start+6timecercle")
        if re.search(r"\bend\s+of\b|\bat\s+the\s+end\b", low_text):
            timing_parts.append("end+6timecercle")
        if re.search(r"\brepeat\s+(?:its|the)\s+saving\s+throw\b", low_text):
            timing_parts.append("SV+cercle")
        d10 = re.search(r"\broll\s+a\s+d(\d+)\b", low_text)
        if d10:
            timing_parts.append(f"1d{d10.group(1)}")
        if timing_parts:
            repeat_parent = condition.id if condition else anchor.id
            veins.append(
                VeinSpec(
                    "repeat_rule",
                    "save_detail",
                    (OrganSpec("repeat", "+".join(dict.fromkeys(timing_parts))),),
                    anchor_deg=80,
                    parent_id=repeat_parent,
                )
            )
    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(veins)),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


def _build_dimension_door_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec(
                "destination",
                "target_area",
                (
                    OrganSpec("target", "PT"),
                    OrganSpec("range", _short_range(_get(spell, "range")) or "500ft"),
                    OrganSpec("choice", "vision|visualize|describe"),
                ),
                anchor_deg=25,
            ),
            VeinSpec(
                "passenger",
                "target",
                (
                    OrganSpec("target", "WILCRE"),
                    OrganSpec("count", "1WILCRE"),
                    OrganSpec("range", "5ft"),
                    OrganSpec("constraint", "size<=SELF"),
                    OrganSpec("constraint", "carry<=CAP"),
                ),
                anchor_deg=330,
            ),
            VeinSpec(
                "teleport",
                "effect",
                (OrganSpec("teleport", "TP:SELF+passenger>destination"),),
                anchor_deg=280,
                parent_id="destination",
            ),
            VeinSpec(
                "collision",
                "trigger",
                (OrganSpec("trigger", "destination+occupied+OBJ|CRE"), OrganSpec("end", "TP-")),
                anchor_deg=220,
                parent_id="teleport",
            ),
            VeinSpec(
                "collision_damage",
                "damage",
                (
                    OrganSpec("target", "SELF+passenger+EACH"),
                    OrganSpec("damage", "4d6"),
                    OrganSpec("type", "force", skin=True),
                ),
                anchor_deg=165,
                parent_id="collision",
            ),
        ),
        arteries=(
            ArterySpec("destination", "teleport", "apply"),
            ArterySpec("passenger", "teleport", "apply"),
            ArterySpec("collision", "teleport", "remove"),
            ArterySpec("collision", "collision_damage", "apply"),
        ),
    )


def _build_flame_arrows_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec(
                "target",
                "target",
                (
                    OrganSpec("target", "WPN:quiver"),
                    OrganSpec("range", "0ft"),
                    OrganSpec("count", "12AMMO"),
                ),
                anchor_deg=25,
            ),
            VeinSpec(
                "draw",
                "trigger",
                (OrganSpec("trigger", "AMMO+DRAW"), OrganSpec("end", "12AMMO:END")),
                anchor_deg=315,
                parent_id="target",
            ),
            VeinSpec(
                "ammo",
                "effect",
                (OrganSpec("effect", "AMMO+Magic"), OrganSpec("end", "OK|F:AMMO:END")),
                anchor_deg=265,
                parent_id="draw",
            ),
            VeinSpec(
                "hit",
                "trigger",
                (OrganSpec("trigger", "AMMO+ranged+OK"),),
                anchor_deg=215,
                parent_id="ammo",
            ),
            VeinSpec(
                "damage",
                "damage",
                (OrganSpec("damage", "1d6"), OrganSpec("type", "fire", skin=True)),
                anchor_deg=165,
                parent_id="hit",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", _short_duration(_get(spell, "duration")) or "3600time"),),
                anchor_deg=110,
            ),
        ),
        arteries=(
            ArterySpec("target", "draw", "apply"),
            ArterySpec("draw", "ammo", "apply"),
            ArterySpec("ammo", "hit", "apply"),
            ArterySpec("hit", "damage", "apply"),
        ),
    )


def _build_witch_bolt_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec("attack", "attack", (OrganSpec("attack", "ranged"),), anchor_deg=70),
            VeinSpec(
                "target",
                "target",
                (OrganSpec("target", "CRE"), OrganSpec("range", "30ft")),
                anchor_deg=25,
            ),
            VeinSpec(
                "initial_damage",
                "damage",
                (OrganSpec("damage", "1d12"), OrganSpec("type", "lightning", skin=True)),
                anchor_deg=320,
                parent_id="target",
            ),
            VeinSpec(
                "arc",
                "effect",
                (OrganSpec("effect", "ARC:SELF+target"),),
                anchor_deg=270,
                parent_id="initial_damage",
            ),
            VeinSpec(
                "repeat",
                "trigger",
                (OrganSpec("repeat", "ACT+6timecercle"),),
                anchor_deg=220,
                parent_id="arc",
            ),
            VeinSpec(
                "repeat_damage",
                "damage",
                (OrganSpec("damage", "1d12"), OrganSpec("type", "lightning", skin=True)),
                anchor_deg=170,
                parent_id="repeat",
            ),
            VeinSpec(
                "end",
                "trigger",
                (OrganSpec("end", "ACT:OTHER|distance>30ft|COVER:TOTAL"),),
                anchor_deg=120,
                parent_id="arc",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", _short_duration(_get(spell, "duration")) or "60time"),),
                anchor_deg=80,
            ),
        ),
        arteries=(
            ArterySpec("attack", "target", "apply"),
            ArterySpec("target", "initial_damage", "apply"),
            ArterySpec("initial_damage", "arc", "apply"),
            ArterySpec("repeat", "repeat_damage", "apply"),
            ArterySpec("end", "arc", "remove"),
        ),
    )


def _build_heat_metal_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec(
                "target",
                "target",
                (
                    OrganSpec("target", "OBJ"),
                    OrganSpec("constraint", "manufactured+metal"),
                    OrganSpec("vision", "vision60ft"),
                ),
                anchor_deg=25,
            ),
            VeinSpec(
                "contact",
                "target",
                (OrganSpec("target", "EACHCRE"), OrganSpec("constraint", "contact+OBJ")),
                anchor_deg=325,
                parent_id="target",
            ),
            VeinSpec(
                "initial_damage",
                "damage",
                (OrganSpec("damage", "2d8"), OrganSpec("type", "fire", skin=True)),
                anchor_deg=275,
                parent_id="contact",
            ),
            VeinSpec(
                "repeat",
                "trigger",
                (OrganSpec("repeat", "BA+6timecercle"), OrganSpec("constraint", "contact+OBJ")),
                anchor_deg=225,
                parent_id="target",
            ),
            VeinSpec(
                "repeat_damage",
                "damage",
                (OrganSpec("damage", "2d8"), OrganSpec("type", "fire", skin=True)),
                anchor_deg=175,
                parent_id="repeat",
            ),
            VeinSpec(
                "save",
                "save",
                (
                    OrganSpec("save", "CONSV"),
                    OrganSpec("requirement", "CRE+holding|wearing+OBJ+D"),
                ),
                anchor_deg=125,
                parent_id="initial_damage",
            ),
            VeinSpec(
                "drop",
                "effect",
                (OrganSpec("effect", "remove+OBJ"), OrganSpec("constraint", "if+CAN")),
                anchor_deg=75,
                parent_id="save",
            ),
            VeinSpec(
                "keep",
                "trigger",
                (OrganSpec("trigger", "OBJ+not+remove"),),
                anchor_deg=35,
                parent_id="save",
            ),
            VeinSpec(
                "penalty",
                "effect",
                (
                    OrganSpec("roll_mod", "DIS:rangedmelee+CHK"),
                    OrganSpec("trigger", "start+SELF"),
                    OrganSpec("duration", "6time"),
                ),
                anchor_deg=345,
                parent_id="keep",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", _short_duration(_get(spell, "duration")) or "60time"),),
                anchor_deg=295,
            ),
        ),
        arteries=(
            ArterySpec("target", "contact", "apply"),
            ArterySpec("contact", "initial_damage", "apply"),
            ArterySpec("repeat", "repeat_damage", "apply"),
            ArterySpec("initial_damage", "save", "apply"),
            ArterySpec("repeat_damage", "save", "apply"),
            ArterySpec("save", "drop", "fail"),
            ArterySpec("keep", "penalty", "debuff"),
        ),
    )


def _build_call_lightning_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec(
                "cloud",
                "target_area",
                (
                    OrganSpec("target", "PT"),
                    OrganSpec("vision", "vision120ft"),
                    OrganSpec("area", "cyl60ft"),
                    OrganSpec("height", "10ft"),
                    OrganSpec("constraint", "AIR+above+SELF"),
                    OrganSpec("exception", "FAIL:space<cloud"),
                ),
                anchor_deg=25,
            ),
            VeinSpec(
                "strike",
                "target_area",
                (
                    OrganSpec("target", "PT+EACHCRE"),
                    OrganSpec("count", "EACH"),
                    OrganSpec("constraint", "under+cloud"),
                    OrganSpec("area", "sph5ft"),
                    OrganSpec("repeat", "1+ACT+6timecercle"),
                ),
                anchor_deg=320,
                parent_id="cloud",
            ),
            VeinSpec(
                "save",
                "save",
                (OrganSpec("target", "EACHCRE"), OrganSpec("save", "DEXSV")),
                anchor_deg=265,
                parent_id="strike",
            ),
            VeinSpec(
                "damage",
                "damage",
                (OrganSpec("damage", "3d10"), OrganSpec("type", "lightning", skin=True)),
                anchor_deg=210,
                parent_id="save",
            ),
            VeinSpec(
                "storm",
                "effect",
                (
                    OrganSpec("requirement", "OUT+storm"),
                    OrganSpec("effect", "CONTROL+existing+storm"),
                    OrganSpec("damage_mod", "+1d10"),
                ),
                anchor_deg=150,
                parent_id="cloud",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", _short_duration(_get(spell, "duration")) or "600time"),),
                anchor_deg=95,
            ),
        ),
        arteries=(
            ArterySpec("cloud", "strike", "apply"),
            ArterySpec("strike", "save", "apply"),
            ArterySpec("save", "damage", "success_half"),
            ArterySpec("cloud", "storm", "apply"),
            ArterySpec("storm", "damage", "apply"),
        ),
    )


def _build_jims_magic_missile_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec(
                "attack",
                "attack",
                (OrganSpec("count", "3MISSILE"), OrganSpec("attack", "ranged")),
                anchor_deg=70,
            ),
            VeinSpec(
                "target",
                "target",
                (OrganSpec("target", "TGT+CH"), OrganSpec("vision", "vision120ft")),
                anchor_deg=25,
            ),
            VeinSpec(
                "hit",
                "trigger",
                (OrganSpec("trigger", "OK"),),
                anchor_deg=325,
                parent_id="target",
            ),
            VeinSpec(
                "hit_damage",
                "damage",
                (OrganSpec("damage", "2d4"), OrganSpec("type", "force", skin=True)),
                anchor_deg=275,
                parent_id="hit",
            ),
            VeinSpec(
                "critical",
                "trigger",
                (OrganSpec("trigger", "CRIT"), OrganSpec("operator", "instead")),
                anchor_deg=220,
                parent_id="target",
            ),
            VeinSpec(
                "critical_damage",
                "damage",
                (OrganSpec("damage", "5d4"), OrganSpec("type", "force", skin=True)),
                anchor_deg=170,
                parent_id="critical",
            ),
            VeinSpec(
                "fumble",
                "trigger",
                (OrganSpec("trigger", "F+ROLL=1"), OrganSpec("effect", "ALL+MISSILE+F")),
                anchor_deg=120,
                parent_id="target",
            ),
            VeinSpec(
                "self_damage",
                "damage",
                (
                    OrganSpec("target", "SELF"),
                    OrganSpec("damage", "1EACHMISSILE"),
                    OrganSpec("type", "force", skin=True),
                ),
                anchor_deg=70,
                parent_id="fumble",
            ),
        ),
        arteries=(
            ArterySpec("attack", "target", "apply"),
            ArterySpec("hit", "hit_damage", "apply"),
            ArterySpec("critical", "critical_damage", "set"),
            ArterySpec("fumble", "self_damage", "apply"),
        ),
    )


def _build_shadow_blade_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec("target", "target", (OrganSpec("target", "SELF"),), anchor_deg=25),
            VeinSpec(
                "weapon",
                "effect",
                (
                    OrganSpec("create", "CR+WPN:ShadowBlade"),
                    OrganSpec("weapon_rule", "Magic+simple+melee+PROF"),
                    OrganSpec("property", "finesse+light+thrown"),
                    OrganSpec("range", "20ft"),
                    OrganSpec("long_range", "60ft"),
                ),
                anchor_deg=320,
                parent_id="target",
            ),
            VeinSpec(
                "hit",
                "trigger",
                (OrganSpec("trigger", "WPN+OK"),),
                anchor_deg=265,
                parent_id="weapon",
            ),
            VeinSpec(
                "damage",
                "damage",
                (OrganSpec("damage", "2d8"), OrganSpec("type", "psychic", skin=True)),
                anchor_deg=210,
                parent_id="hit",
            ),
            VeinSpec(
                "advantage",
                "effect",
                (OrganSpec("requirement", "TGT+dim|dark"), OrganSpec("roll_mod", "ADV:ATK")),
                anchor_deg=155,
                parent_id="weapon",
            ),
            VeinSpec(
                "dissipate",
                "trigger",
                (OrganSpec("trigger", "DROP|THROW+end+6time"), OrganSpec("end", "WPN-")),
                anchor_deg=105,
                parent_id="weapon",
            ),
            VeinSpec(
                "reappear",
                "effect",
                (OrganSpec("action", "BA"), OrganSpec("create", "CR+WPN:ShadowBlade+SELF")),
                anchor_deg=60,
                parent_id="dissipate",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", _short_duration(_get(spell, "duration")) or "60time"),),
                anchor_deg=15,
            ),
        ),
        arteries=(
            ArterySpec("target", "weapon", "create"),
            ArterySpec("hit", "damage", "apply"),
            ArterySpec("weapon", "advantage", "grant"),
            ArterySpec("dissipate", "weapon", "remove"),
            ArterySpec("dissipate", "reappear", "create"),
        ),
    )


def _build_shadow_of_moil_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec("target", "target", (OrganSpec("target", "SELF"),), anchor_deg=25),
            VeinSpec(
                "shadow",
                "effect",
                (
                    OrganSpec("obscure", "HOBSC:SELF>others"),
                    OrganSpec("light", "dim10ft>dark"),
                    OrganSpec("light", "bright10ft>dim"),
                    OrganSpec("resistance", "RES:radiant"),
                ),
                anchor_deg=315,
                parent_id="target",
            ),
            VeinSpec(
                "retaliation",
                "trigger",
                (OrganSpec("trigger", "CRE+10ft+rangedmelee+OK+SELF"),),
                anchor_deg=245,
                parent_id="shadow",
            ),
            VeinSpec(
                "damage",
                "damage",
                (OrganSpec("damage", "2d8"), OrganSpec("type", "necrotic", skin=True)),
                anchor_deg=175,
                parent_id="retaliation",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", _short_duration(_get(spell, "duration")) or "60time"),),
                anchor_deg=105,
            ),
        ),
        arteries=(
            ArterySpec("target", "shadow", "grant"),
            ArterySpec("retaliation", "damage", "apply"),
        ),
    )


def _build_life_transference_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec(
                "target",
                "target",
                (
                    OrganSpec("target", "CRE+CH"),
                    OrganSpec("count", "1CRE"),
                    OrganSpec("vision", "vision30ft"),
                ),
                anchor_deg=25,
            ),
            VeinSpec(
                "sacrifice",
                "damage",
                (
                    OrganSpec("target", "SELF"),
                    OrganSpec("damage", "4d8"),
                    OrganSpec("type", "necrotic", skin=True),
                ),
                anchor_deg=315,
                parent_id="target",
            ),
            VeinSpec(
                "heal",
                "heal",
                (OrganSpec("target", "target"), OrganSpec("heal", "LIFE+2D")),
                anchor_deg=230,
                parent_id="sacrifice",
            ),
        ),
        arteries=(
            ArterySpec("target", "sacrifice", "apply"),
            ArterySpec("sacrifice", "heal", "apply"),
        ),
    )


def _build_vampiric_touch_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec(
                "attack",
                "attack",
                (OrganSpec("attack", "melee"), OrganSpec("repeat", "1ACT6timecercle")),
                anchor_deg=70,
            ),
            VeinSpec(
                "target",
                "target",
                (
                    OrganSpec("target", "CRE"),
                    OrganSpec("range", "5ft"),
                    OrganSpec("constraint", "reach"),
                ),
                anchor_deg=25,
            ),
            VeinSpec(
                "damage",
                "damage",
                (OrganSpec("damage", "3d6"), OrganSpec("type", "necrotic", skin=True)),
                anchor_deg=315,
                parent_id="target",
            ),
            VeinSpec(
                "heal",
                "heal",
                (OrganSpec("target", "SELF"), OrganSpec("heal", "LIFE+D/2")),
                anchor_deg=230,
                parent_id="damage",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", _short_duration(_get(spell, "duration")) or "60time"),),
                anchor_deg=150,
            ),
        ),
        arteries=(
            ArterySpec("attack", "target", "apply"),
            ArterySpec("target", "damage", "apply"),
            ArterySpec("damage", "heal", "apply"),
        ),
    )


def _build_enervation_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec(
                "target",
                "target",
                (OrganSpec("target", "CRE"), OrganSpec("vision", "vision60ft")),
                anchor_deg=25,
            ),
            VeinSpec("save", "save", (OrganSpec("save", "DEXSV"),), anchor_deg=320),
            VeinSpec(
                "success_damage",
                "damage",
                (
                    OrganSpec("damage", "2d8"),
                    OrganSpec("type", "necrotic", skin=True),
                    OrganSpec("end", "END"),
                ),
                anchor_deg=270,
                parent_id="save",
            ),
            VeinSpec(
                "fail_damage",
                "damage",
                (OrganSpec("damage", "4d8"), OrganSpec("type", "necrotic", skin=True)),
                anchor_deg=220,
                parent_id="save",
            ),
            VeinSpec(
                "tendril",
                "effect",
                (OrganSpec("effect", "LINK:SELF+target"),),
                anchor_deg=170,
                parent_id="fail_damage",
            ),
            VeinSpec(
                "repeat",
                "trigger",
                (OrganSpec("repeat", "ACT+6timecercle"),),
                anchor_deg=120,
                parent_id="tendril",
            ),
            VeinSpec(
                "repeat_damage",
                "damage",
                (OrganSpec("damage", "4d8"), OrganSpec("type", "necrotic", skin=True)),
                anchor_deg=70,
                parent_id="repeat",
            ),
            VeinSpec(
                "heal",
                "heal",
                (OrganSpec("target", "SELF"), OrganSpec("heal", "LIFE+D/2")),
                anchor_deg=25,
                parent_id="tendril",
            ),
            VeinSpec(
                "end",
                "trigger",
                (OrganSpec("end", "ACT:OTHER|distance>60ft|COVER:TOTAL"),),
                anchor_deg=335,
                parent_id="tendril",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", _short_duration(_get(spell, "duration")) or "60time"),),
                anchor_deg=290,
            ),
        ),
        arteries=(
            ArterySpec("target", "save", "apply"),
            ArterySpec("save", "success_damage", "success"),
            ArterySpec("save", "fail_damage", "fail"),
            ArterySpec("fail_damage", "tendril", "apply"),
            ArterySpec("repeat", "repeat_damage", "apply"),
            ArterySpec("success_damage", "heal", "apply"),
            ArterySpec("fail_damage", "heal", "apply"),
            ArterySpec("repeat_damage", "heal", "apply"),
            ArterySpec("end", "tendril", "remove"),
        ),
    )


def _build_delayed_blast_fireball_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec(
                "zone",
                "target_area",
                (
                    OrganSpec("target", "PT+EACHCRE"),
                    OrganSpec("count", "EACH"),
                    OrganSpec("range", "150ft"),
                    OrganSpec("area", "sph20ft"),
                    OrganSpec("create", "CR:bead"),
                ),
                anchor_deg=25,
            ),
            VeinSpec(
                "detonate",
                "trigger",
                (OrganSpec("trigger", "END|CONC:END|SELF:END"),),
                anchor_deg=320,
                parent_id="zone",
            ),
            VeinSpec(
                "save",
                "save",
                (OrganSpec("save", "DEXSV"),),
                anchor_deg=270,
                parent_id="detonate",
            ),
            VeinSpec(
                "damage",
                "damage",
                (
                    OrganSpec("damage", "12d6"),
                    OrganSpec("damage_mod", "+1d6+EACH(end+SELF+6timecercle)"),
                    OrganSpec("type", "fire", skin=True),
                ),
                anchor_deg=220,
                parent_id="save",
            ),
            VeinSpec(
                "touch",
                "trigger",
                (OrganSpec("trigger", "CRE+touch+bead"),),
                anchor_deg=170,
                parent_id="zone",
            ),
            VeinSpec(
                "touch_save",
                "save",
                (OrganSpec("save", "DEXSV"),),
                anchor_deg=120,
                parent_id="touch",
            ),
            VeinSpec(
                "throw",
                "movement",
                (OrganSpec("movement", "bead+force40ft"), OrganSpec("trigger", "OK+CRE|OBJ")),
                anchor_deg=70,
                parent_id="touch_save",
            ),
            VeinSpec(
                "objects",
                "effect",
                (
                    OrganSpec("target", "OBJ"),
                    OrganSpec("damage_rule", "D"),
                    OrganSpec("ignite", "IGNITE:flammable+removeWORN+CARRY"),
                ),
                anchor_deg=25,
                parent_id="damage",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", _short_duration(_get(spell, "duration")) or "60time"),),
                anchor_deg=335,
            ),
        ),
        arteries=(
            ArterySpec("detonate", "save", "apply"),
            ArterySpec("save", "damage", "success_half"),
            ArterySpec("touch", "touch_save", "apply"),
            ArterySpec("touch_save", "detonate", "fail"),
            ArterySpec("touch_save", "throw", "success"),
            ArterySpec("throw", "detonate", "apply"),
            ArterySpec("damage", "objects", "apply"),
        ),
    )


def _build_etherealness_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec("target", "target", (OrganSpec("target", "SELF"),), anchor_deg=25),
            VeinSpec(
                "ethereal",
                "effect",
                (
                    OrganSpec("plane", "BorderEthereal"),
                    OrganSpec("movement", "MV:ALL"),
                    OrganSpec("movement_rule", "vertical+MVx2"),
                    OrganSpec("sense", "origin+SEE+HEAR60ft+gray"),
                    OrganSpec("interaction", "ONLY:Ethereal"),
                ),
                anchor_deg=315,
                parent_id="target",
            ),
            VeinSpec(
                "phase",
                "effect",
                (
                    OrganSpec("barrier", "PASS:OBJ+FX+removeEthereal"),
                    OrganSpec("perception", "removePERCEIVE+INTERACT:nonEthereal"),
                    OrganSpec("exception", "Magic|ability"),
                ),
                anchor_deg=255,
                parent_id="ethereal",
            ),
            VeinSpec(
                "return",
                "trigger",
                (OrganSpec("trigger", "END|ACT:DISMISS"), OrganSpec("teleport", "TP:origin+currentPT")),
                anchor_deg=195,
                parent_id="ethereal",
            ),
            VeinSpec(
                "collision",
                "trigger",
                (OrganSpec("trigger", "PT+occupied+solid+OBJ|CRE"),),
                anchor_deg=140,
                parent_id="return",
            ),
            VeinSpec(
                "shunt",
                "movement",
                (OrganSpec("movement", "force+nearest+unoccupied+PT"),),
                anchor_deg=85,
                parent_id="collision",
            ),
            VeinSpec(
                "damage",
                "damage",
                (OrganSpec("damage", "2Dft"), OrganSpec("type", "force", skin=True)),
                anchor_deg=35,
                parent_id="shunt",
            ),
            VeinSpec(
                "invalid_plane",
                "effect",
                (OrganSpec("exception", "NOFX:Ethereal|nonborder+PLANE"),),
                anchor_deg=345,
                parent_id="target",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", _short_duration(_get(spell, "duration")) or "28800time"),),
                anchor_deg=290,
            ),
        ),
        arteries=(
            ArterySpec("target", "ethereal", "grant"),
            ArterySpec("ethereal", "phase", "grant"),
            ArterySpec("return", "ethereal", "remove"),
            ArterySpec("collision", "shunt", "move"),
            ArterySpec("shunt", "damage", "apply"),
        ),
    )


def _build_temple_of_the_gods_graph(spell: Any) -> SpellLogicGraph:
    return SpellLogicGraph(
        veins=(
            VeinSpec(
                "zone",
                "target_area",
                (
                    OrganSpec("target", "ground+PT"),
                    OrganSpec("vision", "vision120ft"),
                    OrganSpec("area", "cube120ft"),
                    OrganSpec("constraint", "unoccupied+FIT"),
                ),
                anchor_deg=25,
            ),
            VeinSpec(
                "temple",
                "effect",
                (
                    OrganSpec("create", "CR:temple"),
                    OrganSpec("material", "opaque+Magic+force"),
                    OrganSpec("structure", "floor+walls+roof+1door+windows"),
                    OrganSpec("interior", "idol|altar+incense+temp:mild"),
                    OrganSpec("plane", "extend:Ethereal"),
                ),
                anchor_deg=320,
                parent_id="zone",
            ),
            VeinSpec(
                "design",
                "choice",
                (
                    OrganSpec("choice", "appearance"),
                    OrganSpec("choice", "dedication:god|pantheon|philosophy"),
                    OrganSpec("choice", "LIGHT|bright|dim"),
                    OrganSpec("choice", "windows"),
                    OrganSpec("access", "SELF+designatedCRE:door"),
                ),
                anchor_deg=270,
                parent_id="temple",
            ),
            VeinSpec(
                "opposition",
                "choice",
                (
                    OrganSpec("choice_count", "1+"),
                    OrganSpec("option", "CEL"),
                    OrganSpec("option", "ELM"),
                    OrganSpec("option", "FEY"),
                    OrganSpec("option", "FND"),
                    OrganSpec("option", "UND"),
                ),
                anchor_deg=220,
                parent_id="temple",
            ),
            VeinSpec(
                "enter",
                "trigger",
                (OrganSpec("trigger", "chosenTYPE+CRE+enter"),),
                anchor_deg=170,
                parent_id="opposition",
            ),
            VeinSpec("save", "save", (OrganSpec("save", "CHASV"),), anchor_deg=120, parent_id="enter"),
            VeinSpec(
                "deny",
                "effect",
                (OrganSpec("effect", "NO:ENTER"), OrganSpec("duration", "86400time")),
                anchor_deg=70,
                parent_id="save",
            ),
            VeinSpec(
                "hinder",
                "effect",
                (OrganSpec("requirement", "chosenTYPE+inside"), OrganSpec("roll_mod", "ATK+CHK+SV-1d4")),
                anchor_deg=25,
                parent_id="opposition",
            ),
            VeinSpec(
                "divination",
                "protect",
                (OrganSpec("effect", "NO:DIVsensor+inside"), OrganSpec("effect", "NO:DIVtarget+inside")),
                anchor_deg=335,
                parent_id="temple",
            ),
            VeinSpec(
                "healing_trigger",
                "trigger",
                (OrganSpec("trigger", "CRE+inside+LIFE+spell>=1"),),
                anchor_deg=285,
                parent_id="temple",
            ),
            VeinSpec(
                "bonus_heal",
                "heal",
                (OrganSpec("heal", "LIFE+WIS"), OrganSpec("minimum", "1LIFE")),
                anchor_deg=235,
                parent_id="healing_trigger",
            ),
            VeinSpec(
                "barrier",
                "protect",
                (
                    OrganSpec("barrier", "NO:PASS+physical|Ethereal"),
                    OrganSpec("immunity", "NOFX:DispelMagic|AntimagicField"),
                    OrganSpec("end", "Disintegrate:DESTROY"),
                ),
                anchor_deg=185,
                parent_id="temple",
            ),
            VeinSpec(
                "permanent",
                "effect",
                (OrganSpec("repeat", "samePT+86400timecercle"), OrganSpec("count", "365=permanent")),
                anchor_deg=135,
                parent_id="temple",
            ),
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", _short_duration(_get(spell, "duration")) or "86400time"),),
                anchor_deg=85,
            ),
        ),
        arteries=(
            ArterySpec("zone", "temple", "create"),
            ArterySpec("temple", "design", "choose"),
            ArterySpec("temple", "opposition", "choose"),
            ArterySpec("opposition", "enter", "apply"),
            ArterySpec("enter", "save", "apply"),
            ArterySpec("save", "deny", "fail"),
            ArterySpec("opposition", "hinder", "debuff"),
            ArterySpec("healing_trigger", "bonus_heal", "grant"),
            ArterySpec("temple", "barrier", "grant"),
        ),
    )


def _choice_heading_sections(spell: Any) -> list[tuple[str, str, str]]:
    text = _description_before_scaling(spell)
    choice_intro = re.compile(
        r"\bchoose\s+(?:one\s+or\s+more\s+|one\s+or\s+both\s+|one\s+)?"
        r"(?:of\s+|from\s+)?(?:any\s+of\s+)?(?:the\s+)?following\b[^.]{0,80}"
        r"\b(?:options?|effects?|rites?|benefits?|forms?|properties?|colors?)\b|"
        r"\bchoose\s+one\s+of\s+the\s+options?\s+below\b|"
        r"\bchoose\s+the\s+effect\s+from\s+the\s+following\s+list\b|"
        r"\bchoose\s+one\s+of\s+the\s+diseases?\s+below\b|"
        r"\bcause\s+one\s+of\s+the\s+following\s+effects\b|"
        r"\bone\s+of\s+the\s+following\s+effects\s+of\s+your\s+choice\b|"
        r"\bchoose\s+[^.]{1,50}\s+or\s+[^.]{1,50}\s+as\s+the\s+[^.]{0,30}effect\b|"
        r"\bexploit\s+it\s+in\s+any\s+of\s+the\s+ways\s+described\s+below\b|"
        r"\btransform\s+the\s+creature\s+into\s+[^.]+\bor\s+the\s+object\s+into\s+a\s+creature\b",
        re.IGNORECASE,
    )
    if not choice_intro.search(text):
        return []
    heading_re = re.compile(
        r"(?:^|[\n\r]\s*|(?<=\.)\s+)"
        r"([A-Z][A-Za-z' -]{2,42})\.\s+"
        r"(?=[A-Z0-9])"
    )
    matches = [
        match for match in heading_re.finditer(text)
        if _clean(match.group(1)).casefold() not in _NON_OPTION_HEADINGS
        and not re.match(
            r"^(?:the|a|an|it|its|your|you|choose|make|when|if|after|on)\b",
            _clean(match.group(1)),
            re.IGNORECASE,
        )
    ]
    if len(matches) < 2:
        return []
    choose_positions = [match.start() for match in choice_intro.finditer(text)]
    prior_choices = [position for position in choose_positions if position < matches[0].start()]
    if not prior_choices or matches[0].start() - max(prior_choices) > 700:
        return []

    sections: list[tuple[str, str, str]] = []
    for index, match in enumerate(matches):
        heading = _clean(match.group(1))
        if re.match(r"^(?:the|a|an|it|its|your|you|when|if|after|on)\b", heading, re.IGNORECASE):
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = _clean(text[match.end():end])
        body = re.split(r"\bAt Higher Levels\b", body, maxsplit=1, flags=re.IGNORECASE)[0]
        token = _short_choice_option(heading)
        if token and body:
            sections.append((heading, token, body))
    direct_pair = re.search(
        r"\bchoose\s+([A-Za-z' -]{2,30})\s+or\s+([A-Za-z' -]{2,30})\s+as\s+the\s+[^.]{0,30}effect\b",
        text,
        re.IGNORECASE,
    )
    if direct_pair:
        allowed = {
            _literal_norm(_short_choice_option(direct_pair.group(1))),
            _literal_norm(_short_choice_option(direct_pair.group(2))),
        }
        sections = [section for section in sections if _literal_norm(section[1]) in allowed]
    return sections


def _choice_branch_organs(body: str) -> tuple[OrganSpec, ...]:
    branch_spell = {"description": body, "tag": ""}
    organs: list[OrganSpec] = []
    for organ in _target_detail_organs(branch_spell, has_area=False, limit=8):
        _append_unique_organ(organs, organ)
    for organ in _target_count_organs(branch_spell):
        _append_unique_organ(organs, organ)
    for organ in _target_constraint_organs(branch_spell, "0ft", limit=8):
        _append_unique_organ(organs, organ)
    if re.search(r"\byou\s+touch\b|\bthat\s+you\s+touch\b", body, re.IGNORECASE):
        _append_unique_organ(organs, OrganSpec("range", "0ft"))
    if re.search(r"\bone\s+vial\b", body, re.IGNORECASE):
        _append_unique_organ(organs, OrganSpec("target", "1OBJ"))
    if re.search(r"\bwater\b", body, re.IGNORECASE):
        _append_unique_organ(organs, OrganSpec("material", "water"))
    for value in _extract_damage_values(branch_spell, limit=5):
        _append_unique_organ(organs, OrganSpec("damage", value))
    for organ in _type_organs(branch_spell, limit=5):
        _append_unique_organ(organs, organ)
    save = _short_save(branch_spell)
    if save:
        _append_unique_organ(organs, OrganSpec("save", f"{save}SV"))
    for organ in _heal_organs(branch_spell, limit=5):
        _append_unique_organ(organs, organ)
    for organ in _condition_organs(branch_spell, limit=5):
        _append_unique_organ(organs, organ)
    for organ in _armor_organs(branch_spell):
        _append_unique_organ(organs, organ)
    for organ in _semantic_effect_organs(branch_spell, limit=80):
        if organ.kind not in {"option", "symbol", "rule_text"}:
            _append_unique_organ(organs, organ)
    existing = [organ.value for organ in organs]
    for organ in _literal_detail_organs(branch_spell, existing, limit=40):
        _append_unique_organ(organs, organ)
    check = re.search(
        r"\bDC\s+(\d+)\s+(Strength|Dexterity|Constitution|Intelligence|Wisdom|Charisma)\s*"
        r"(?:\(([^)]+)\))?\s+check\b",
        body,
        re.IGNORECASE,
    )
    if check:
        ability = _SAVE_WORDS[check.group(2).casefold()]
        skill = re.sub(r"[^A-Za-z0-9]+", "", check.group(3) or "")
        value = "+".join(part for part in (ability, skill, "CHK", f"DC{check.group(1)}") if part)
        _append_unique_organ(organs, OrganSpec("check", value))
    if re.search(r"\brestore\s+the\s+target\s+to\s+its\s+original\s+alignment\b", body, re.IGNORECASE):
        _append_unique_organ(organs, OrganSpec("alignment", "alignment=original"))
    become = re.search(r"\bcause\s+it\s+to\s+become\s+([^.]+)", body, re.IGNORECASE)
    if become:
        _append_unique_organ(organs, OrganSpec("transform", "TR:" + _short_choice_option(become.group(1))))
    add_roll = re.search(r"\broll\s+a\s+d(\d+)\s+and\s+add\b", body, re.IGNORECASE)
    if add_roll:
        unit = "SV" if re.search(r"\bsaving\s+throw\b", body, re.IGNORECASE) else "CHK"
        _append_unique_organ(organs, OrganSpec("roll_mod", f"{unit}+1d{add_roll.group(1)}"))
    compact_target = ""
    if re.search(r"\btouch\s+one\s+willing\s+creature\b", body, re.IGNORECASE):
        compact_target = "1WILCRE"
    elif re.search(r"\btouch\s+one\s+humanoid\b", body, re.IGNORECASE):
        compact_target = "1HUM"
    elif re.search(r"\btouch\s+one\s+corpse\b", body, re.IGNORECASE):
        compact_target = "1CRP"
    elif re.search(r"\btouch\s+(?:adult\s+)?humanoids?\s+willing\b", body, re.IGNORECASE):
        compact_target = "WILHUM"
    if compact_target:
        organs = [
            organ for organ in organs
            if organ.kind not in {"target", "count"}
        ]
        organs.insert(0, OrganSpec("target", compact_target))
    priority = {
        "damage": 0,
        "heal": 0,
        "temp_hp": 0,
        "save": 1,
        "condition": 2,
        "duration": 3,
        "range": 3,
        "distance": 3,
    }
    organs.sort(key=lambda organ: priority.get(organ.kind, 5))
    return tuple(organs)


def _choice_branch_role(organs: tuple[OrganSpec, ...]) -> str:
    kinds = {organ.kind for organ in organs}
    if "damage" in kinds:
        return "damage"
    if kinds & {"heal", "temp_hp", "hp"}:
        return "heal"
    if "condition" in kinds:
        return "condition"
    if kinds & {"movement", "move"}:
        return "movement"
    return "effect"


def _choice_option_key(organ: OrganSpec) -> str:
    return _literal_norm(_short_choice_option(organ.value))


def _expand_choice_trees(spell: Any, graph: SpellLogicGraph) -> SpellLogicGraph:
    choice_veins = [vein for vein in graph.veins if vein.role == "choice"]
    if not choice_veins:
        return graph

    veins = list(graph.veins)
    arteries = list(graph.arteries)
    existing_ids = {vein.id for vein in veins}
    sections = _choice_heading_sections(spell)

    for choice in choice_veins:
        option_organs = [
            organ for organ in choice.organs
            if organ.kind in {"option", "type", "element", "choice"}
            and organ.value not in {"CH", "1", "1+"}
        ]
        option_keys = {_choice_option_key(organ) for organ in option_organs}
        matched_sections = [section for section in sections if _literal_norm(section[1]) in option_keys]
        choice_sections = sections if len(choice_veins) == 1 and len(matched_sections) >= 2 else matched_sections
        strict_section_options = bool(re.search(
            r"\bchoose\s+[A-Za-z' -]{2,30}\s+or\s+[A-Za-z' -]{2,30}\s+as\s+the\s+[^.]{0,30}effect\b",
            _description_before_scaling(spell),
            re.IGNORECASE,
        ))
        section_keys = {_literal_norm(section[1]) for section in choice_sections}
        branch_by_key: dict[str, tuple[str, tuple[OrganSpec, ...], str]] = {}
        simple_section_options: list[str] = []
        for heading, token, body in choice_sections:
            branch_organs = _choice_branch_organs(body)
            if len(branch_organs) < 2:
                simple_section_options.append(token)
                continue
            base_id = f"{choice.id}_{re.sub(r'[^a-z0-9]+', '_', token.casefold()).strip('_') or 'option'}"
            branch_id = base_id
            suffix = 2
            while branch_id in existing_ids:
                branch_id = f"{base_id}{suffix}"
                suffix += 1
            existing_ids.add(branch_id)
            displayed = (OrganSpec("option", token), *branch_organs[:7])
            branch = VeinSpec(
                branch_id,
                _choice_branch_role(branch_organs),
                displayed,
                anchor_deg=(choice.anchor_deg or 240) + len(branch_by_key) * 32,
                parent_id=choice.id,
            )
            veins.append(branch)
            arteries.append(ArterySpec(choice.id, branch_id, "choose"))
            branch_by_key[_literal_norm(token)] = (branch_id, branch_organs, body)

        new_choice_organs: list[OrganSpec] = []
        has_choice_count = any(organ.kind == "choice_count" for organ in choice.organs)
        inferred_count: OrganSpec | None = None
        if not has_choice_count:
            text_low = _description_before_scaling(spell).casefold()
            if re.search(r"\bchoose\s+one\s+or\s+more\b", text_low):
                inferred_count = OrganSpec("choice_count", "1+")
            elif re.search(r"\bchoose\s+one\b|\bone\s+of\s+the\s+following\b", text_low):
                inferred_count = OrganSpec("choice_count", "1")
            elif strict_section_options:
                inferred_count = OrganSpec("choice_count", "1")
        for organ in choice.organs:
            key = _choice_option_key(organ) if organ in option_organs else ""
            if key and key in branch_by_key:
                continue
            if strict_section_options and key and key not in section_keys:
                continue
            if organ in option_organs and not organ.parent:
                organ = OrganSpec(organ.kind, organ.value, organ.skin, choice.id)
            new_choice_organs.append(organ)
            if organ.kind == "symbol" and inferred_count:
                new_choice_organs.append(inferred_count)
                inferred_count = None
        if inferred_count:
            new_choice_organs.insert(0, inferred_count)
        existing_simple_keys = {
            _choice_option_key(organ)
            for organ in new_choice_organs
            if organ.kind in {"option", "type", "element", "choice"}
        }
        for token in simple_section_options:
            if _literal_norm(token) not in existing_simple_keys:
                new_choice_organs.append(OrganSpec("option", token, parent=choice.id))
        choice_index = next(index for index, vein in enumerate(veins) if vein.id == choice.id)
        veins[choice_index] = VeinSpec(
            choice.id,
            choice.role,
            tuple(new_choice_organs),
            choice.anchor_deg,
            choice.parent_id,
        )

        if not branch_by_key:
            continue
        original_children = [
            vein for vein in list(veins)
            if vein.parent_id == choice.id and vein.id not in {value[0] for value in branch_by_key.values()}
        ]
        remapped: dict[str, str] = {}
        for child in original_children:
            child_values = {
                (organ.kind.casefold(), _literal_norm(organ.value))
                for organ in child.organs
                if organ.value and organ.kind not in {"symbol", "trigger"}
            }
            scores: list[tuple[int, str]] = []
            for branch_id, branch_organs, _body in branch_by_key.values():
                branch_values = {
                    (organ.kind.casefold(), _literal_norm(organ.value))
                    for organ in branch_organs
                    if organ.value and organ.kind not in {"symbol", "trigger"}
                }
                score = len(child_values & branch_values)
                scores.append((score, branch_id))
            scores.sort(reverse=True)
            if scores and scores[0][0] > 0 and (len(scores) == 1 or scores[0][0] > scores[1][0]):
                remapped[child.id] = scores[0][1]

        if remapped:
            veins = [
                VeinSpec(
                    vein.id,
                    vein.role,
                    vein.organs,
                    vein.anchor_deg,
                    remapped.get(vein.id, vein.parent_id),
                )
                for vein in veins
            ]
            arteries = [
                ArterySpec(
                    remapped.get(artery.target, artery.source) if artery.source == choice.id else artery.source,
                    artery.target,
                    artery.operator,
                )
                for artery in arteries
            ]

    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(veins)),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


def _expand_summon_profile_choices(spell: Any, graph: SpellLogicGraph) -> SpellLogicGraph:
    name = _norm_spell_name(_get(spell, "spell_name", "name"))
    profiles = {
        "summon aberration": (
            ("Beholderkin", "type", "beholderkin", "STAT:AberrantSpirit:Beholderkin", ""),
            ("Slaad", "type", "slaad", "STAT:AberrantSpirit:Slaad", ""),
            ("Star Spawn", "type", "starspawn", "STAT:AberrantSpirit:StarSpawn", ""),
        ),
        "summon beast": (
            ("Air", "environment", "air", "STAT:BestialSpirit:Air", ""),
            ("Land", "environment", "land", "STAT:BestialSpirit:Land", ""),
            ("Water", "environment", "water", "STAT:BestialSpirit:Water", machimi.MATERIAL_RECIPES["water"]),
        ),
        "summon celestial": (
            ("Avenger", "type", "avenger", "STAT:CelestialSpirit:Avenger", ""),
            ("Defender", "type", "defender", "STAT:CelestialSpirit:Defender", ""),
        ),
        "summon construct": (
            ("Clay", "material", "clay", "STAT:ConstructSpirit:Clay", ""),
            ("Metal", "material", "metal", "STAT:ConstructSpirit:Metal", ""),
            ("Stone", "material", "stone", "STAT:ConstructSpirit:Stone", machimi.MATERIAL_RECIPES["stone"]),
        ),
        "summon elemental": (
            ("air", "element", "air", "STAT:ElementalSpirit:Air", ""),
            ("earth", "element", "earth", "STAT:ElementalSpirit:Earth", ""),
            ("fire", "element", "fire", "STAT:ElementalSpirit:Fire", ""),
            ("water", "element", "water", "STAT:ElementalSpirit:Water", machimi.MATERIAL_RECIPES["water"]),
        ),
        "summon fey": (
            ("Fuming", "mood", "fuming", "STAT:FeySpirit:Fuming", ""),
            ("Mirthful", "mood", "mirthful", "STAT:FeySpirit:Mirthful", ""),
            ("Tricksy", "mood", "tricksy", "STAT:FeySpirit:Tricksy", ""),
        ),
        "summon fiend": (
            ("Demon", "type", "demon", "STAT:FiendishSpirit:Demon", ""),
            ("Devil", "type", "devil", "STAT:FiendishSpirit:Devil", ""),
            ("Yugoloth", "type", "yugoloth", "STAT:FiendishSpirit:Yugoloth", ""),
        ),
        "summon shadowspawn": (
            ("Fury", "emotion", "fury", "STAT:ShadowSpirit:Fury", ""),
            ("Despair", "emotion", "despair", "STAT:ShadowSpirit:Despair", ""),
            ("Fear", "emotion", "fear", "STAT:ShadowSpirit:Fear", ""),
        ),
        "summon undead": (
            ("Ghostly", "form", "ghostly", "STAT:UndeadSpirit:Ghostly", ""),
            ("Putrid", "form", "putrid", "STAT:UndeadSpirit:Putrid", ""),
            ("Skeletal", "form", "skeletal", "STAT:UndeadSpirit:Skeletal", ""),
        ),
    }.get(name)
    if not profiles:
        return graph
    choice = next((vein for vein in graph.veins if vein.role == "choice"), None)
    summon = next((vein for vein in graph.veins if vein.role == "summon"), None)
    if not summon:
        return graph
    if not choice:
        choice = VeinSpec(
            "choice_profile",
            "choice",
            (OrganSpec("choice_count", "1"),),
            anchor_deg=(summon.anchor_deg or 210) - 30,
        )
        ordered_veins = list(graph.veins)
        summon_index = next(index for index, vein in enumerate(ordered_veins) if vein.id == summon.id)
        ordered_veins.insert(summon_index, choice)
        graph = SpellLogicGraph(
            veins=tuple(ordered_veins),
            arteries=tuple((*graph.arteries, ArterySpec(choice.id, summon.id, "create"))),
        )

    profile_keys = {_literal_norm(label) for label, _kind, _value, _stat, _recipe in profiles}
    choice_organs = tuple(
        organ for organ in choice.organs
        if not (
            organ.kind in {"option", "element", "type"}
            and _literal_norm(organ.value) in profile_keys
        )
    )
    if not any(organ.kind == "choice_count" for organ in choice_organs):
        expanded_choice_organs: list[OrganSpec] = []
        inserted = False
        for organ in choice_organs:
            expanded_choice_organs.append(organ)
            if organ.kind == "symbol":
                expanded_choice_organs.append(OrganSpec("choice_count", "1"))
                inserted = True
        if not inserted:
            expanded_choice_organs.insert(0, OrganSpec("choice_count", "1"))
        choice_organs = tuple(expanded_choice_organs)
    veins = [
        VeinSpec(vein.id, vein.role, choice_organs, vein.anchor_deg, vein.parent_id)
        if vein.id == choice.id else vein
        for vein in graph.veins
    ]
    arteries = [
        artery for artery in graph.arteries
        if not (artery.source == choice.id and artery.target == summon.id)
    ]
    for index, (label, _kind, _value, stat, recipe) in enumerate(profiles):
        branch_id = f"{choice.id}_{_literal_norm(label)}"
        organs = [OrganSpec("option", label), OrganSpec("stat", stat)]
        if recipe:
            organs.append(OrganSpec("machimi", _machimi_display_text(recipe)))
        veins.append(
            VeinSpec(
                branch_id,
                "effect",
                tuple(organs),
                anchor_deg=(choice.anchor_deg or 240) + index * 38,
                parent_id=choice.id,
            )
        )
        arteries.append(ArterySpec(choice.id, branch_id, "choose"))
        arteries.append(ArterySpec(branch_id, summon.id, "create"))
    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(veins)),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


def _replace_known_choice_model(spell: Any, graph: SpellLogicGraph) -> SpellLogicGraph:
    """Apply explicit trees for choices that prose heuristics cannot infer safely."""

    name = _norm_spell_name(_get(spell, "spell_name", "name"))
    veins = list(graph.veins)
    arteries = list(graph.arteries)

    def remove_veins(*ids: str) -> None:
        nonlocal veins, arteries
        removed = set(ids)
        veins = [vein for vein in veins if vein.id not in removed]
        arteries = [
            artery for artery in arteries
            if artery.source not in removed and artery.target not in removed
        ]

    def replace_organs(vein_id: str, organs: tuple[OrganSpec, ...]) -> None:
        nonlocal veins
        veins = [
            VeinSpec(vein.id, vein.role, organs, vein.anchor_deg, vein.parent_id)
            if vein.id == vein_id else vein
            for vein in veins
        ]

    def add_choice(
        choice_id: str,
        branches: tuple[tuple[str, str, tuple[OrganSpec, ...]], ...],
        *,
        count: str = "1",
        parent_id: str | None = None,
        source_id: str = "",
        source_operator: str = "choose",
        branch_target: str = "",
        branch_operator: str = "apply",
        anchor_deg: float = 235,
    ) -> None:
        nonlocal veins, arteries
        remove_veins(choice_id, *(f"{choice_id}_{branch_id}" for branch_id, _role, _organs in branches))
        choice = VeinSpec(
            choice_id,
            "choice",
            (OrganSpec("choice_count", count),),
            anchor_deg=anchor_deg,
            parent_id=parent_id,
        )
        if source_id and any(vein.id == source_id for vein in veins):
            source_index = next(index for index, vein in enumerate(veins) if vein.id == source_id)
            veins.insert(source_index + 1, choice)
        else:
            veins.append(choice)
        if source_id:
            arteries.append(ArterySpec(source_id, choice_id, source_operator))
        for index, (branch_id, role, organs) in enumerate(branches):
            full_id = f"{choice_id}_{branch_id}"
            veins.append(
                VeinSpec(
                    full_id,
                    role,
                    (OrganSpec("option", branch_id), *organs),
                    anchor_deg=anchor_deg + index * 34,
                    parent_id=choice_id,
                )
            )
            arteries.append(ArterySpec(choice_id, full_id, "choose"))
            if branch_target:
                arteries.append(ArterySpec(full_id, branch_target, branch_operator))

    def add_simple_choice(
        choice_id: str,
        options: tuple[tuple[str, str], ...],
        *,
        count: str = "1",
        parent_id: str | None = None,
        source_id: str = "",
        source_operator: str = "choose",
        anchor_deg: float = 235,
        extra: tuple[OrganSpec, ...] = (),
    ) -> None:
        nonlocal veins, arteries
        remove_veins(choice_id)
        organs = [OrganSpec("choice_count", count)]
        organs.extend(OrganSpec(kind, value, parent=choice_id) for kind, value in options)
        organs.extend(extra)
        choice = VeinSpec(choice_id, "choice", tuple(organs), anchor_deg, parent_id)
        if source_id and any(vein.id == source_id for vein in veins):
            source_index = next(index for index, vein in enumerate(veins) if vein.id == source_id)
            veins.insert(source_index + 1, choice)
        else:
            veins.append(choice)
        if source_id:
            arteries.append(ArterySpec(source_id, choice_id, source_operator))

    if name == "alarm":
        remove_veins("detail")
        replace_organs(
            "effect",
            (
                OrganSpec("tag", "detectio"),
                OrganSpec("trigger", "Tiny+CRE+touch|enter"),
            ),
        )
        add_simple_choice(
            "choice_exempt",
            (("target", "CRE"),),
            count="0+",
            parent_id="effect",
            source_id="effect",
            extra=(OrganSpec("outcome", "remove+TRG"),),
            anchor_deg=225,
        )
        add_choice(
            "choice_alarm",
            (
                ("mental", "effect", (
                    OrganSpec("sense", "mind+ping"),
                    OrganSpec("distance", "5280ft"),
                    OrganSpec("effect", "sleep+wake"),
                )),
                ("audible", "effect", (
                    OrganSpec("sense", "sound+bell"),
                    OrganSpec("duration", "10time"),
                    OrganSpec("distance", "60ft"),
                )),
            ),
            parent_id="effect",
            source_id="effect",
            anchor_deg=245,
        )

    elif name == "animate dead":
        replace_organs("target", (OrganSpec("range", "10ft"),))
        for index, vein in enumerate(veins):
            if vein.id != "detail":
                continue
            veins[index] = VeinSpec(
                vein.id,
                vein.role,
                tuple(organ for organ in vein.organs if organ.kind not in {"stat", "create"}),
                vein.anchor_deg,
                vein.parent_id,
            )
        add_choice(
            "choice_body",
            (
                ("bones", "target", (
                    OrganSpec("material", "pile+bones"),
                    OrganSpec("origin", "HUM"),
                    OrganSpec("size", "MED-"),
                    OrganSpec("create", "SKE"),
                    OrganSpec("stat", "STAT:Skeleton"),
                )),
                ("corpse", "target", (
                    OrganSpec("target", "CRP"),
                    OrganSpec("origin", "HUM"),
                    OrganSpec("size", "MED-"),
                    OrganSpec("create", "ZOM"),
                    OrganSpec("stat", "STAT:Zombie"),
                )),
            ),
            source_id="target",
            branch_target="effect",
            branch_operator="create",
            anchor_deg=205,
        )

    elif name == "clairvoyance":
        remove_veins("detail", "condition")
        replace_organs("target", (OrganSpec("target", "SPC"), OrganSpec("range", "5280ft")))
        replace_organs(
            "effect",
            (
                OrganSpec("create", "sensor"),
                OrganSpec("condition", "INVIS"),
                OrganSpec("access_rule", "NO:INTERACT"),
                OrganSpec("access_rule", "INTANGIBLE"),
                OrganSpec("movement", "remove+MV"),
                OrganSpec("location", "familiar|obvious"),
            ),
        )
        add_simple_choice(
            "choice_sense",
            (("sense", "seeing"), ("sense", "hearing")),
            parent_id="effect",
            source_id="effect",
            extra=(OrganSpec("action", "ACT+switch"),),
            anchor_deg=245,
        )

    elif name == "enlarge reduce":
        remove_veins("damage", "detail", "detail2", "detail3")
        replace_organs(
            "target",
            tuple((*next(vein.organs for vein in veins if vein.id == "target"), OrganSpec("constraint", "remove+worn+carried"))),
        )
        replace_organs("save", (OrganSpec("save", "CONSV"), OrganSpec("exception", "S:NOFX")))
        add_choice(
            "choice_scale",
            (
                ("enlarge", "effect", (
                    OrganSpec("size", "SIZE x2"),
                    OrganSpec("weight", "WEIGHTx8"),
                    OrganSpec("size", "SIZE+1"),
                    OrganSpec("constraint", "MAX:SPC"),
                    OrganSpec("roll_mod", "STRCHK+ADV"),
                    OrganSpec("roll_mod", "STRSV+ADV"),
                    OrganSpec("damage_mod", "+1d4"),
                )),
                ("reduce", "effect", (
                    OrganSpec("size", "SIZE/2"),
                    OrganSpec("weight", "WEIGHT/8"),
                    OrganSpec("size", "SIZE-1"),
                    OrganSpec("roll_mod", "STRCHK+DIS"),
                    OrganSpec("roll_mod", "STRSV+DIS"),
                    OrganSpec("damage_mod", "-1d4"),
                    OrganSpec("damage_min", "D>=1"),
                )),
            ),
            source_id="save",
            source_operator="fail",
            anchor_deg=235,
        )

    elif name == "gust":
        remove_veins("save", "effect", "detail")
        replace_organs(
            "target",
            (OrganSpec("target", "PT"), OrganSpec("vision", "vision30ft")),
        )
        add_choice(
            "choice_gust",
            (
                ("creature", "target", (
                    OrganSpec("target", "1CRE"),
                    OrganSpec("size", "SZ<=MED"),
                )),
                ("object", "movement", (
                    OrganSpec("target", "1OBJ"),
                    OrganSpec("constraint", "remove+held+carried"),
                    OrganSpec("weight", "<=5lb"),
                    OrganSpec("movement", "SELF+OBJ"),
                    OrganSpec("force", "10ft"),
                    OrganSpec("damage", "D=0"),
                )),
                ("sensory", "effect", (
                    OrganSpec("material", "air"),
                    OrganSpec("effect", "harmless+SENSE"),
                )),
            ),
            source_id="target",
            anchor_deg=220,
        )
        veins.append(
            VeinSpec(
                "choice_gust_save",
                "save",
                (OrganSpec("save", "STRSV"),),
                anchor_deg=240,
                parent_id="choice_gust_creature",
            )
        )
        arteries.append(ArterySpec("choice_gust_creature", "choice_gust_save", "apply"))
        veins.append(
            VeinSpec(
                "choice_gust_movement",
                "movement",
                (OrganSpec("movement", "SELF+CRE"), OrganSpec("force", "5ft")),
                anchor_deg=255,
                parent_id="choice_gust_save",
            )
        )
        arteries.append(ArterySpec("choice_gust_save", "choice_gust_movement", "fail"))

    elif name == "magic circle":
        remove_veins("save", "effect", "detail", "condition")
        replace_organs(
            "zone",
            (
                OrganSpec("target", "PT"),
                OrganSpec("vision", "vision10ft"),
                OrganSpec("area", "cyl10ft"),
                OrganSpec("height", "20ft"),
                OrganSpec("create", "Magic+cyl"),
            ),
        )
        add_simple_choice(
            "choice_type",
            (("type", "CEL"), ("type", "ELM"), ("type", "FEY"), ("type", "FND"), ("type", "UND")),
            count="1+",
            source_id="zone",
            anchor_deg=205,
        )
        circle_effect = VeinSpec(
            "circle_effect",
            "effect",
            (
                OrganSpec("roll_mod", "DIS+ATK"),
                OrganSpec("protect", "remove+charm+frighten+possess"),
            ),
            anchor_deg=250,
        )
        choice_index = next(index for index, vein in enumerate(veins) if vein.id == "choice_type")
        veins.insert(choice_index + 1, circle_effect)
        arteries.append(ArterySpec("choice_type", "circle_effect", "apply"))
        veins.append(
            VeinSpec(
                "circle_save",
                "save",
                (OrganSpec("trigger", "teleport|interplanar"), OrganSpec("save", "CHASV")),
                anchor_deg=270,
                parent_id="circle_effect",
            )
        )
        arteries.append(ArterySpec("circle_effect", "circle_save", "apply"))
        add_choice(
            "choice_direction",
            (
                ("inward", "effect", (
                    OrganSpec("movement", "remove+enter"),
                    OrganSpec("protect", "inside"),
                )),
                ("outward", "effect", (
                    OrganSpec("movement", "remove+leave"),
                    OrganSpec("protect", "outside"),
                )),
            ),
            parent_id="circle_effect",
            source_id="circle_effect",
            anchor_deg=285,
        )

    elif name == "mold earth":
        remove_veins("molecule", "effect", "detail")
        replace_organs(
            "zone",
            (
                OrganSpec("target", "dirt|stone"),
                OrganSpec("vision", "vision30ft"),
                OrganSpec("area", "cube5ft"),
            ),
        )
        add_choice(
            "choice_mold",
            (
                ("excavate", "movement", (
                    OrganSpec("material", "loose+earth"),
                    OrganSpec("machimi", _machimi_display_text(machimi.MATERIAL_RECIPES["sand"])),
                    OrganSpec("movement", "ground"),
                    OrganSpec("distance", "5ft"),
                    OrganSpec("damage", "D=0"),
                )),
                ("mark", "effect", (
                    OrganSpec("create", "word|image|pattern"),
                    OrganSpec("duration", "3600time"),
                )),
                ("terrain", "effect", (
                    OrganSpec("duration", "3600time"),
                )),
            ),
            source_id="zone",
            anchor_deg=220,
        )
        veins.append(
            VeinSpec(
                "mold_limit",
                "effect",
                (OrganSpec("count", "2effect"), OrganSpec("action", "ACT+dismiss")),
                anchor_deg=320,
            )
        )
        arteries.append(ArterySpec("choice_mold", "mold_limit", "limit"))
        add_simple_choice(
            "choice_mark_medium",
            (("option", "shape"), ("option", "color"), ("option", "both")),
            parent_id="choice_mold_mark",
            source_id="choice_mold_mark",
            anchor_deg=270,
        )
        add_simple_choice(
            "choice_terrain_state",
            (("terrain", "DT+"), ("terrain", "DT-")),
            parent_id="choice_mold_terrain",
            source_id="choice_mold_terrain",
            anchor_deg=305,
        )

    elif name == "tasha s mind whip":
        for index, vein in enumerate(veins):
            if vein.id == "detail":
                veins[index] = VeinSpec(
                    vein.id,
                    vein.role,
                    (OrganSpec("effect", "reaction-"),),
                    vein.anchor_deg,
                    "choice_turn",
                )
        add_simple_choice(
            "choice_turn",
            (("action", "MV"), ("action", "ACT"), ("action", "BA")),
            parent_id="save",
            source_id="save",
            source_operator="fail",
            anchor_deg=250,
        )
        arteries.append(ArterySpec("choice_turn", "detail", "apply"))

    elif name == "wish":
        remove_veins(*(vein.id for vein in tuple(veins)))
        add_choice(
            "choice_wish",
            (
                ("duplicate", "effect", (
                    OrganSpec("target", "SPELL"),
                    OrganSpec("level", "<=8LVL"),
                    OrganSpec("requirement", "remove+requirement+component+cost"),
                )),
                ("object", "effect", (
                    OrganSpec("create", "1OBJ"),
                    OrganSpec("constraint", "remove+Magic"),
                    OrganSpec("value", "<=25000gp"),
                    OrganSpec("size", "<=300ft"),
                    OrganSpec("target", "ground+SPC"),
                    OrganSpec("vision", "vision"),
                )),
                ("restore", "heal", (
                    OrganSpec("target", "UP20CRE"),
                    OrganSpec("heal", "LIFE=MAX"),
                    OrganSpec("effect", "remove+GreaterRestoration:effects"),
                )),
                ("resistance", "protect", (
                    OrganSpec("target", "UP10CRE"),
                    OrganSpec("vision", "vision"),
                    OrganSpec("resistance", "RES+1+DAMAGETYPE+CH"),
                )),
                ("immunity", "protect", (
                    OrganSpec("target", "UP10CRE"),
                    OrganSpec("vision", "vision"),
                    OrganSpec("immunity", "IMM+1+SPELL|MAGIC_EFFECT+CH"),
                    OrganSpec("duration", "28800time"),
                )),
                ("reroll", "effect", (
                    OrganSpec("target", "1ROLL"),
                    OrganSpec("duration", "6time"),
                    OrganSpec("roll_rule", "REROLL"),
                )),
                ("free", "effect", (
                    OrganSpec("choice", "WISH:GM"),
                    OrganSpec("outcome", "fail|partial|consequence"),
                )),
            ),
            anchor_deg=205,
        )
        veins.append(
            VeinSpec(
                "wish_stress",
                "condition",
                (
                    OrganSpec("trigger", "SPELL+6timecercle"),
                    OrganSpec("condition", "STR>3"),
                    OrganSpec("stat", "STR=3"),
                    OrganSpec("duration", "2d4x86400time"),
                    OrganSpec("recovery", "rest+86400time-172800time"),
                    OrganSpec("percent", "33pct+remove+Wish"),
                ),
                anchor_deg=330,
                parent_id="choice_wish",
            )
        )
        for branch_id in ("object", "restore", "resistance", "immunity", "reroll", "free"):
            arteries.append(ArterySpec(f"choice_wish_{branch_id}", "wish_stress", "apply"))
        veins.append(
            VeinSpec(
                "wish_stress_damage",
                "damage",
                (
                    OrganSpec("damage", "1d10+LVL"),
                    OrganSpec("type", "necrotic"),
                    OrganSpec("constraint", "remove+reduce+prevent"),
                ),
                anchor_deg=345,
                parent_id="wish_stress",
            )
        )
        arteries.append(ArterySpec("wish_stress", "wish_stress_damage", "apply"))
        add_simple_choice(
            "choice_reroll_mode",
            (("roll_mod", "ADV"), ("roll_mod", "DIS"), ("roll_mod", "NONE")),
            parent_id="choice_wish_reroll",
            source_id="choice_wish_reroll",
            anchor_deg=285,
        )
        add_simple_choice(
            "choice_reroll_result",
            (("roll", "OLD"), ("roll", "NEW")),
            parent_id="choice_wish_reroll",
            source_id="choice_wish_reroll",
            anchor_deg=305,
        )

    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(veins)),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


def _roll_mode(value: str) -> str:
    upper = str(value).upper()
    if "INVADV" in upper or "DIS" in upper:
        return "DIS"
    if "ADV" in upper:
        return "ADV"
    return ""


def _canonical_roll_modifier(value: str) -> str:
    """Compose roll modifiers as ADV/DIS + roll kind + optional restriction."""

    raw = str(value).strip()
    mode = _roll_mode(raw)
    if not mode:
        return raw
    upper = raw.upper().replace("RANGEDMELEE", "ATK")
    roll_kinds = [kind for kind in ("ATK", "SV", "CHK") if kind in upper]
    abilities = [ability for ability in ("STR", "DEX", "CON", "INT", "WIS", "CHA") if ability in upper]
    ignored = {mode, "INV", *roll_kinds, *abilities, "TGT", "CRE"}
    restrictions: list[str] = []
    for token in re.findall(r"[A-Z]+", upper):
        reduced = token
        for known in ("INV", "ADV", "DIS", "ATK", "SV", "CHK", "STR", "DEX", "CON", "INT", "WIS", "CHA"):
            reduced = reduced.replace(known, "")
        if reduced and reduced not in ignored and reduced not in restrictions:
            restrictions.append(reduced)
    prefix = "INVADV" if mode == "DIS" else "ADV"
    return prefix + "".join((*roll_kinds, *abilities, *restrictions))


def _normalized_roll_organs(organs: tuple[OrganSpec, ...]) -> dict[int, OrganSpec | None]:
    """Merge duplicated ADV/DIS parser outputs while retaining restrictions."""

    replacements: dict[int, OrganSpec | None] = {}
    modifier_indices: dict[str, list[int]] = {}
    rule_indices: dict[str, list[int]] = {}
    for index, organ in enumerate(organs):
        if organ.kind not in {"roll_mod", "roll_rule"}:
            continue
        mode = _roll_mode(organ.value)
        if not mode:
            continue
        target = modifier_indices if organ.kind == "roll_mod" else rule_indices
        target.setdefault(mode, []).append(index)

    for mode in ("ADV", "DIS"):
        modifier_group = modifier_indices.get(mode, [])
        rule_group = rule_indices.get(mode, [])
        if modifier_group:
            combined = "+".join(organs[index].value for index in (*modifier_group, *rule_group))
            first = modifier_group[0]
            source = organs[first]
            replacements[first] = OrganSpec(
                source.kind,
                _canonical_roll_modifier(combined),
                source.skin,
                source.parent,
            )
            for index in (*modifier_group[1:], *rule_group):
                replacements[index] = None
        else:
            for index in rule_group:
                source = organs[index]
                replacements[index] = OrganSpec(
                    source.kind,
                    _canonical_roll_modifier(source.value),
                    source.skin,
                    source.parent,
                )
    return replacements


def _normalized_damage_packets(organs: tuple[OrganSpec, ...]) -> tuple[OrganSpec, ...]:
    """Pair each dice amount with its type and discard duplicated aggregate formulas."""
    damages = [organ for organ in organs if organ.kind == "damage"]
    types = [organ for organ in organs if organ.kind == "type"]
    if not damages or not types:
        return organs

    def terms(value: str) -> list[str]:
        compact = re.sub(r"\s+", "", str(value))
        parts = compact.split("+")
        return parts if parts and all(re.fullmatch(r"\d+d\d+", part, re.IGNORECASE) for part in parts) else []

    amounts: list[str] = []
    if len(types) > 1:
        aggregate = next((terms(organ.value) for organ in damages if len(terms(organ.value)) == len(types)), [])
        if aggregate:
            amounts = aggregate
        else:
            simple = [organ.value for organ in damages if len(terms(organ.value)) == 1]
            if len(simple) == len(types):
                amounts = simple
    elif len(damages) == 1:
        amounts = [damages[0].value]

    if len(amounts) != len(types):
        simple_dice = [organ for organ in damages if re.fullmatch(r"\d+d\d+", organ.value, re.IGNORECASE)]
        if len(types) > 1 and len(simple_dice) == 1:
            choice_id = "damage_type_choice"
            return tuple(
                OrganSpec(organ.kind, organ.value, organ.skin, choice_id)
                if organ is simple_dice[0] or organ.kind == "type"
                else organ
                for organ in organs
            )
        return organs

    first_packet = min(
        index for index, organ in enumerate(organs)
        if organ.kind in {"damage", "type"}
    )
    insertion = sum(
        organ.kind not in {"damage", "type"}
        for organ in organs[:first_packet]
    )
    packets: list[OrganSpec] = []
    for index, (amount, damage_type) in enumerate(zip(amounts, types), start=1):
        packet_id = f"damage_packet_{index}"
        packets.append(OrganSpec("damage", amount, parent=packet_id))
        packets.append(OrganSpec(
            damage_type.kind,
            damage_type.value,
            damage_type.skin,
            packet_id,
        ))
    remaining = [organ for organ in organs if organ.kind not in {"damage", "type"}]
    return tuple((*remaining[:insertion], *packets, *remaining[insertion:]))


def _compose_legacy_symbol_value(value: str, kind: str) -> str:
    """Emit formulas for meanings that no longer own an atomic glyph."""
    text = str(value)
    if kind == "condition" and text == "INV":
        return "INVIS"
    if re.fullmatch(r"UP\d+", text, re.IGNORECASE):
        return "<=" + text[2:]

    if kind != "rule_text":
        text = re.sub(r"^ALL(?=LANG|F(?:$|[+:|])|$|[+:|])", "00", text, flags=re.IGNORECASE)
        text = re.sub(r"(?<=[+:|])ALL(?=$|[+:|])", "00", text, flags=re.IGNORECASE)

        # A turn-end timing is the zero point of its six-second loop.
        text = re.sub(
            r"end\+(\d+timecercle)",
            r"\1+TIME=0",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(
            r"END>(\d+ft)",
            r">\1+TIME=0",
            text,
            flags=re.IGNORECASE,
        )
        explicit_removal = bool(re.search(
            r"(?:S|D|AMMO):END|DISMISS|GreaterRestoration|Heal|Wish",
            text,
            re.IGNORECASE,
        ))
        end_formula = "removeE" if explicit_removal else "TIME=0"
        text = re.sub(
            r"(?:(?<=^)|(?<=[(+:|]))END(?=$|[)+:|])",
            end_formula,
            text,
            flags=re.IGNORECASE,
        )
        text = text.replace(":removeE", "+removeE").replace(":TIME=0", "+TIME=0")
        text = text.replace("removeE:", "removeE+").replace("TIME=0:", "TIME=0+")

    replacements = {
        "BLD": "INVVIS",
        "DFN": "INVHEAR",
        "VUL": "INVRES",
        "EXT": "INVIGN",
        "ENMY": "INVALLY",
        "NOMAG": "removeMagic",
        "NOTCARRY": "removeCARRY",
        "FX": "MagicE",
        "TOUCH": "0FT",
    }
    for legacy, formula in replacements.items():
        text = re.sub(
            rf"(?:(?<=^)|(?<=[+:|])){legacy}(?=$|[+:|])",
            formula,
            text,
            flags=re.IGNORECASE,
        )
    return text


def _augment_concrete_effects(spell: Any, graph: SpellLogicGraph) -> SpellLogicGraph:
    """Replace descriptive CSV tags with the concrete mechanic they obscured."""

    name = _norm_spell_name(_get(spell, "spell_name", "name"))
    veins = list(graph.veins)
    arteries = list(graph.arteries)

    def add_organs(vein_id: str, *organs: OrganSpec) -> None:
        nonlocal veins
        updated: list[VeinSpec] = []
        for vein in veins:
            if vein.id != vein_id:
                updated.append(vein)
                continue
            values = list(vein.organs)
            for organ in organs:
                _append_unique_organ(values, organ)
            updated.append(VeinSpec(vein.id, vein.role, tuple(values), vein.anchor_deg, vein.parent_id))
        veins = updated

    if name == "distort value":
        return SpellLogicGraph(
            veins=(
                VeinSpec("target", "target", (
                    OrganSpec("target", "1OBJ"),
                    OrganSpec("range", "0ft"),
                    OrganSpec("size", "<=1ft"),
                ), anchor_deg=25),
                VeinSpec("choice_value", "choice", (OrganSpec("choice_count", "1"),), anchor_deg=205),
                VeinSpec("choice_value_double", "effect", (
                    OrganSpec("option", "double"),
                    OrganSpec("value", "VALUE x2"),
                    OrganSpec("appearance", "illusion+polish"),
                ), anchor_deg=235, parent_id="choice_value"),
                VeinSpec("choice_value_half", "effect", (
                    OrganSpec("option", "half"),
                    OrganSpec("value", "VALUE/2"),
                    OrganSpec("appearance", "illusion+damage"),
                ), anchor_deg=265, parent_id="choice_value"),
                VeinSpec("inspect", "check", (
                    OrganSpec("check", "INT+Investigation+CHK+DCspell"),
                    OrganSpec("outcome", "S+reveal+VALUE"),
                ), anchor_deg=300, parent_id="choice_value"),
                VeinSpec("duration", "duration", (OrganSpec("duration", "28800time"),), anchor_deg=85),
            ),
            arteries=(
                ArterySpec("target", "choice_value", "choose"),
                ArterySpec("choice_value", "choice_value_double", "choose"),
                ArterySpec("choice_value", "choice_value_half", "choose"),
                ArterySpec("choice_value", "inspect", "apply"),
            ),
        )

    concrete: dict[str, tuple[OrganSpec, ...]] = {
        "blade ward": (
            OrganSpec("resistance", "RES:bludgeoning"),
            OrganSpec("resistance", "RES:piercing"),
            OrganSpec("resistance", "RES:slashing"),
            OrganSpec("constraint", "WPN+ATK"),
        ),
        "jump": (OrganSpec("distance", "JUMPx3"),),
        "purify food and drink": (OrganSpec("remove", "poison+disease"),),
        "remove curse": (
            OrganSpec("remove", "CURSE"),
            OrganSpec("conditional", "Magic+OBJ+remove+ATTUNE"),
        ),
        "speak with animals": (
            OrganSpec("communication", "UNDER+SPEAK+BST"),
            OrganSpec("knowledge", "PAST+86400time"),
        ),
        "speak with plants": (
            OrganSpec("communication", "COMM+PLT"),
            OrganSpec("command", "CMD+SIMPLE"),
            OrganSpec("knowledge", "PAST+86400time"),
        ),
        "control weather": (OrganSpec("control", "CONTROL+WEATHER"),),
        "magic jar": (OrganSpec("control", "CONTROL+BODY+SOUL"),),
        "otto s irresistible dance": (OrganSpec("control", "CONTROL+MV"),),
        "telekinesis": (OrganSpec("control", "CONTROL+CRE+OBJ"),),
    }
    if name in concrete:
        effect = next((vein for vein in veins if vein.role == "effect" and not vein.parent_id), None)
        if effect:
            add_organs(effect.id, *concrete[name])
        else:
            target = next((vein for vein in veins if vein.role in {"target", "target_area"}), None)
            effect = VeinSpec("effect", "effect", concrete[name], anchor_deg=235)
            veins.append(effect)
            if target:
                arteries.append(ArterySpec(target.id, effect.id, "apply"))

    if name == "purify food and drink":
        add_organs("zone", OrganSpec("target", "FOOD+DRINK"))

    if name == "skill empowerment":
        choice_skill = VeinSpec(
            "choice_skill",
            "choice",
            (
                OrganSpec("choice_count", "1"),
                OrganSpec("skill", "SKILL", parent="choice_skill"),
                OrganSpec("constraint", "PROF+remove+EXPERTISE"),
            ),
            anchor_deg=205,
        )
        skill_effect = VeinSpec(
            "skill_effect",
            "effect",
            (OrganSpec("proficiency", "PROFx2"), OrganSpec("check", "CHK+SKILL")),
            anchor_deg=245,
        )
        duration_index = next(
            (index for index, vein in enumerate(veins) if vein.role == "duration" and not vein.parent_id),
            len(veins),
        )
        veins[duration_index:duration_index] = [choice_skill, skill_effect]
        target = next((vein for vein in veins if vein.role == "target" and not vein.parent_id), None)
        if target:
            arteries.append(ArterySpec(target.id, "choice_skill", "choose"))
        arteries.append(ArterySpec("choice_skill", "skill_effect", "apply"))

    if name == "ensnaring strike":
        add_organs(
            "condition",
            OrganSpec("machimi", _machimi_display_text(machimi.MATERIAL_RECIPES["vegetal rope"])),
        )

    if name == "find greater steed":
        removed_choices = {vein.id for vein in veins if vein.role == "choice"}
        veins = [vein for vein in veins if vein.id not in removed_choices]
        arteries = [
            artery for artery in arteries
            if artery.source not in removed_choices and artery.target not in removed_choices
        ]
        summon = next((vein for vein in veins if vein.role == "summon"), None)
        if summon:
            veins = [
                VeinSpec(
                    vein.id,
                    vein.role,
                    tuple(
                        OrganSpec(organ.kind, "SPI", organ.skin, organ.parent)
                        if vein.id == summon.id and organ.kind == "entity" else organ
                        for organ in vein.organs
                    ),
                    vein.anchor_deg,
                    vein.parent_id,
                )
                for vein in veins
            ]
            form_choice = VeinSpec("choice_form", "choice", (OrganSpec("choice_count", "1"),), anchor_deg=190)
            insert_at = next(index for index, vein in enumerate(veins) if vein.id == summon.id)
            veins.insert(insert_at, form_choice)
            forms = ("Griffon", "Pegasus", "Peryton", "DireWolf", "Rhinoceros", "SaberToothedTiger")
            for index, form in enumerate(forms):
                branch_id = f"choice_form_{form.casefold()}"
                veins.append(VeinSpec(
                    branch_id,
                    "effect",
                    (OrganSpec("option", form), OrganSpec("stat", f"STAT:{form}")),
                    anchor_deg=220 + index * 24,
                    parent_id="choice_form",
                ))
                arteries.append(ArterySpec("choice_form", branch_id, "choose"))
                arteries.append(ArterySpec(branch_id, summon.id, "create"))
            veins.append(VeinSpec(
                "choice_spirit_type",
                "choice",
                (
                    OrganSpec("choice_count", "1"),
                    OrganSpec("type", "CEL", parent="choice_spirit_type"),
                    OrganSpec("type", "FEY", parent="choice_spirit_type"),
                    OrganSpec("type", "FND", parent="choice_spirit_type"),
                ),
                anchor_deg=285,
                parent_id=summon.id,
            ))
            arteries.append(ArterySpec(summon.id, "choice_spirit_type", "choose"))

    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(veins)),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


def _normalize_graph_grammar(spell: Any, graph: SpellLogicGraph) -> SpellLogicGraph:
    by_id = {vein.id: vein for vein in graph.veins}
    spell_name = _norm_spell_name(_get(spell, "spell_name", "name"))
    description = _description_before_scaling(spell)
    has_default_fire = any(
        organ.kind == "type"
        and organ.value.casefold() == "fire"
        and external_logic.implies("fire", "IGN")
        for vein in graph.veins
        for organ in vein.organs
    )
    has_material_fire_rule = bool(
        re.search(r"\bflammable\b", description, re.IGNORECASE)
        and any(organ.kind == "machimi" for vein in graph.veins for organ in vein.organs)
    )
    ignition_excludes_carried = bool(re.search(
        r"ignites?[^.]{0,100}(?:isn['’]?t|aren['’]?t|not)\s+(?:being\s+)?worn\s+or\s+carried",
        description,
        re.IGNORECASE,
    ))
    fire_suppresses_ignition = bool(re.search(
        r"\b(?:does\s+not|doesn['’]?t|cannot|can['’]?t)\s+(?:ignite|burn)\b",
        description,
        re.IGNORECASE,
    ))
    language_values = {
        "awaken": "1LANG+YOU",
        "command": "LANG+YOU",
        "comprehend languages": "ALLLANG",
        "detect thoughts": "LANG>=1",
        "find greater steed": "1LANG+CH+YOU",
        "find steed": "1LANG+CH+YOU",
        "illusory script": "1LANG+CH+YOU",
        "modify memory": "LANG+YOU",
        "soul cage": "ALLLANG",
        "tongues": "ALLLANG",
    }
    has_specific_stat = any(
        organ.value.casefold().startswith("stat:")
        for vein in graph.veins
        for organ in vein.organs
    )
    temp_life_amounts = [
        match.group(1)
        for vein in graph.veins
        for organ in vein.organs
        for match in [re.fullmatch(r"TLIFE\+(.+)", organ.value, re.IGNORECASE)]
        if match
    ]
    has_temp_heal = any(
        vein.role == "heal" and any(organ.kind == "temp_hp" for organ in vein.organs)
        for vein in graph.veins
    )

    def under_choice(vein: VeinSpec) -> bool:
        seen: set[str] = set()
        current = vein
        while current.parent_id and current.parent_id not in seen:
            seen.add(current.parent_id)
            parent = by_id.get(current.parent_id)
            if not parent:
                return False
            if parent.role == "choice":
                return True
            current = parent
        return False

    branch_keys = {
        (organ.kind.casefold(), organ.value.casefold(), bool(organ.skin))
        for vein in graph.veins
        if under_choice(vein)
        for organ in vein.organs
        if organ.kind != "option"
    }
    has_save_vein = any(vein.role == "save" for vein in graph.veins)
    has_check_vein = any(vein.role == "check" for vein in graph.veins)
    normalized: list[VeinSpec] = []
    removed_ids: set[str] = set()

    for vein in graph.veins:
        vein_organs = _normalized_damage_packets(vein.organs) if vein.role == "damage" else vein.organs
        role_symbol = ROLE_SYMBOLS.get(vein.role, "")
        organs: list[OrganSpec] = []
        roll_replacements = _normalized_roll_organs(vein_organs)
        vision_distances = {
            match.group(1).casefold()
            for organ in vein_organs
            for match in [re.fullmatch(r"(?:vis|vision)(\d+ft)", organ.value, re.IGNORECASE)]
            if match
        }
        specific_save = any(
            organ.kind == "save" and organ.value.casefold() not in {"sv", "abilitysv"}
            for organ in vein_organs
        )
        for organ_index, organ in enumerate(vein_organs):
            if organ_index in roll_replacements:
                replacement = roll_replacements[organ_index]
                if replacement is None:
                    continue
                organ = replacement
            if organ.kind == "tag":
                continue
            if organ.kind == "ignite" and organ.value.upper().startswith("IGNITE"):
                if vein.role == "status":
                    organ = OrganSpec(organ.kind, "2IGN", organ.skin, organ.parent)
                elif has_default_fire:
                    continue
                elif has_material_fire_rule:
                    continue
                elif ignition_excludes_carried:
                    organ = OrganSpec(organ.kind, "1IGN", organ.skin, organ.parent)
                else:
                    organ = OrganSpec(organ.kind, "2IGN", organ.skin, organ.parent)
            if organ.kind == "symbol" and role_symbol and organ.value.casefold() == role_symbol.casefold():
                continue
            if vein.id.startswith("detail") and not under_choice(vein):
                key = (organ.kind.casefold(), organ.value.casefold(), bool(organ.skin))
                if key in branch_keys:
                    continue

            value = str(organ.value)
            low = value.casefold()
            if organ.kind == "temp_life" and (has_temp_heal or low == "tlife" and temp_life_amounts):
                continue
            if vein.role == "heal" and organ.kind == "temp_hp" and low in {"thp", "tlife"} and temp_life_amounts:
                value = temp_life_amounts[0]
                low = value.casefold()
            if organ.kind == "range" and low in vision_distances:
                continue
            if low == "lang":
                value = language_values.get(spell_name, "1LANG")
                low = value.casefold()
            if low == "stat":
                if has_specific_stat:
                    continue
                value = "STAT:CH"
                low = value.casefold()
            if organ.kind in {"hp", "life", "armor", "temp_hp"} and low in {"hp", "ac", "life", "tlife"}:
                continue
            if vein.role == "heal" and organ.kind == "operator" and value == "+":
                continue
            if vein.role == "heal" and organ.kind == "heal":
                if value.upper() == "HEAL":
                    continue
                if value.upper().startswith("LIFE+"):
                    value = value[5:]
                    low = value.casefold()
            if organ.kind == "save":
                if low == "sv":
                    if specific_save or has_save_vein and vein.role != "save":
                        continue
                    value = "ABILITYSV"
                elif vein.role == "save" and re.fullmatch(r"STR|DEX|CON|INT|WIS|CHA", value, re.IGNORECASE):
                    value = value.upper() + "SV"
            if organ.kind == "check" and low == "chk":
                if has_check_vein and vein.role != "check":
                    continue
                value = "ABILITYCHK"
            if value == "APP=":
                value = "APP=CH"
            elif value == "VOICE=":
                value = "VOICE=CH"
            if spell_name == "lightning arrow" and organ.kind == "trigger" and "rangedmelee" in value.casefold():
                value = "ranged"
            temp_life = re.fullmatch(r"TLIFE=(.+)", value, re.IGNORECASE)
            if temp_life:
                value = "TLIFE+" + temp_life.group(1)
            pool = re.fullmatch(r"POOL=(.+)", value, re.IGNORECASE)
            if pool:
                value = "POOL+" + pool.group(1)
            value = _compose_legacy_symbol_value(value, organ.kind)
            _append_unique_organ(organs, OrganSpec(organ.kind, value, organ.skin, organ.parent))

        organs = _compact_counted_target_units(organs)
        if vein.role in {"target", "target_area"}:
            target_values = {
                organ.value.upper()
                for organ in organs
                if organ.kind == "target"
            }
            if {"CRE", "OBJ"} <= target_values:
                organs = [
                    organ for organ in organs
                    if not (organ.kind == "target" and organ.value.upper() in {"CRE", "OBJ"})
                ]
            organs = [
                organ for organ in organs
                if not (organ.kind == "target" and organ.value.upper() == "TGT")
            ]
            organs = [
                OrganSpec(organ.kind, re.sub(r"TGT$", "", organ.value, flags=re.IGNORECASE), organ.skin, organ.parent)
                if organ.kind == "count" and re.search(r"\dTGT$", organ.value, re.IGNORECASE)
                else organ
                for organ in organs
            ]
            if external_logic.TARGET_DEFAULTS["exclude_worn_or_carried_objects"]:
                organs = [
                    organ for organ in organs
                    if organ.value.casefold() not in {"removecarry", "notcarry"}
                ]
        if (
            vein.role == "damage"
            and fire_suppresses_ignition
            and any(organ.kind == "type" and organ.value.casefold() == "fire" for organ in organs)
        ):
            _append_unique_organ(organs, OrganSpec("exception", "0IGN"))
        if vein.role == "choice" and not organs:
            organs.append(OrganSpec("choice_count", "1"))
        if not organs and vein.id.startswith("detail"):
            removed_ids.add(vein.id)
            continue
        normalized.append(VeinSpec(vein.id, vein.role, tuple(organs), vein.anchor_deg, vein.parent_id))

    if removed_ids:
        normalized = [
            VeinSpec(
                vein.id,
                vein.role,
                vein.organs,
                vein.anchor_deg,
                None if vein.parent_id in removed_ids else vein.parent_id,
            )
            for vein in normalized
        ]
    repeat_targets = {
        artery.target for artery in graph.arteries
        if artery.operator == "repeat" and artery.target not in removed_ids
    }
    if repeat_targets:
        repeated: list[VeinSpec] = []
        for vein in normalized:
            if vein.id not in repeat_targets or any("cercle" in organ.value.casefold() for organ in vein.organs):
                repeated.append(vein)
                continue
            organs = list(vein.organs)
            timing_index = next((
                index for index, organ in enumerate(organs)
                if organ.kind in {"duration", "time", "repeat"}
                and re.fullmatch(r"\d+time", organ.value, re.IGNORECASE)
            ), None)
            if timing_index is not None:
                timing = organs[timing_index]
                organs[timing_index] = OrganSpec("repeat", timing.value + "cercle", timing.skin, timing.parent)
            else:
                organs.append(OrganSpec("repeat", "TIME+cercle"))
            repeated.append(VeinSpec(vein.id, vein.role, tuple(organs), vein.anchor_deg, vein.parent_id))
        normalized = repeated

    arteries = [
        ArterySpec(
            artery.source,
            artery.target,
            "apply" if artery.operator in {"repeat", "move"} else artery.operator,
        )
        for artery in graph.arteries
        if artery.source not in removed_ids and artery.target not in removed_ids
    ]
    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(normalized)),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


_TARGET_OWNER_ROLES = {"target", "target_area", "target_detail", "save", "choice"}
_TARGETED_EFFECT_ROLES = {
    "effect", "damage", "heal", "protect", "movement", "condition", "status",
    "check", "summon", "transform",
}


def _target_value_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).casefold())


def _is_target_count_organ(organ: OrganSpec) -> bool:
    return organ.kind == "count" and bool(re.search(
        r"(?:CRE|OBJ|PT|SPC|CRP|WPN|TGT|AREA|PEB|FAM|ROLL)$",
        organ.value,
        re.IGNORECASE,
    ))


def _separate_effect_targets(graph: SpellLogicGraph) -> SpellLogicGraph:
    """Make every new effect target an explicit pointer before its effect."""

    by_id = {vein.id: vein for vein in graph.veins}
    root_target_keys = {
        _target_value_key(organ.value)
        for vein in graph.veins
        if vein.role in {"target", "target_area"} and not vein.parent_id
        for organ in vein.organs
        if organ.kind == "target"
    }

    def inherited_target_keys(vein: VeinSpec) -> set[str]:
        keys = set(root_target_keys)
        seen: set[str] = set()
        parent_id = vein.parent_id
        while parent_id and parent_id not in seen:
            seen.add(parent_id)
            parent = by_id.get(parent_id)
            if not parent:
                break
            if parent.role in {"target", "target_area", "target_detail"}:
                keys.update(
                    _target_value_key(organ.value)
                    for organ in parent.organs
                    if organ.kind == "target"
                )
            parent_id = parent.parent_id
        return keys

    used_ids = set(by_id)
    split_effect_ids: dict[str, str] = {}
    output: list[VeinSpec] = []
    changed = False

    for vein in graph.veins:
        target_organs = [organ for organ in vein.organs if organ.kind == "target"]
        if vein.role not in _TARGETED_EFFECT_ROLES or not target_organs:
            output.append(vein)
            continue

        inherited = inherited_target_keys(vein)
        target_keys = {_target_value_key(organ.value) for organ in target_organs}
        if target_keys and target_keys <= inherited:
            changed = True
            output.append(VeinSpec(
                vein.id,
                vein.role,
                tuple(organ for organ in vein.organs if organ.kind != "target"),
                vein.anchor_deg,
                vein.parent_id,
            ))
            continue

        target_side: list[OrganSpec] = []
        effect_side: list[OrganSpec] = []
        for organ in vein.organs:
            belongs_to_target = (
                organ.kind == "option"
                or organ.kind == "target"
                or organ.kind in {"vision", "range", "target_constraint", "exclude"}
                or _is_target_count_organ(organ)
            )
            (target_side if belongs_to_target else effect_side).append(organ)

        target_vein = VeinSpec(
            vein.id,
            "target",
            tuple(target_side),
            vein.anchor_deg,
            vein.parent_id,
        )
        changed = True
        output.append(target_vein)
        if not effect_side:
            continue

        base_id = f"{vein.id}_effect"
        effect_id = base_id
        suffix = 2
        while effect_id in used_ids:
            effect_id = f"{base_id}{suffix}"
            suffix += 1
        used_ids.add(effect_id)
        split_effect_ids[vein.id] = effect_id
        output.append(VeinSpec(
            effect_id,
            vein.role,
            tuple(effect_side),
            None if vein.anchor_deg is None else vein.anchor_deg + 8,
            vein.id,
        ))

    if not changed:
        return graph

    remapped: list[VeinSpec] = []
    for vein in output:
        if vein.id in split_effect_ids.values():
            remapped.append(vein)
            continue
        parent_id = split_effect_ids.get(vein.parent_id or "", vein.parent_id)
        remapped.append(VeinSpec(vein.id, vein.role, vein.organs, vein.anchor_deg, parent_id))

    arteries: list[ArterySpec] = []
    for artery in graph.arteries:
        source = split_effect_ids.get(artery.source, artery.source)
        arteries.append(ArterySpec(source, artery.target, artery.operator))
    for target_id, effect_id in split_effect_ids.items():
        arteries.append(ArterySpec(target_id, effect_id, "apply"))

    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(remapped)),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


def _remove_empty_logic_veins(graph: SpellLogicGraph) -> SpellLogicGraph:
    veins = list(graph.veins)
    arteries = list(graph.arteries)
    # A role-bearing vein can be meaningful by itself.  In particular, an
    # empty heal vein already says "heal" and must not regain a HEAL organ.
    empty_ids = {
        vein.id for vein in veins
        if not vein.organs and vein.role not in {"heal"}
    }
    if not empty_ids:
        return graph

    for empty_id in empty_ids:
        empty = next(vein for vein in veins if vein.id == empty_id)
        incoming = [artery for artery in arteries if artery.target == empty_id and artery.source not in empty_ids]
        outgoing = [artery for artery in arteries if artery.source == empty_id and artery.target not in empty_ids]
        for before in incoming:
            for after in outgoing:
                operator = after.operator if after.operator != "apply" else before.operator
                arteries.append(ArterySpec(before.source, after.target, operator))
        fallback_parent = empty.parent_id or (incoming[0].source if len(incoming) == 1 else None)
        veins = [
            VeinSpec(vein.id, vein.role, vein.organs, vein.anchor_deg, fallback_parent)
            if vein.parent_id == empty_id else vein
            for vein in veins
        ]

    veins = [vein for vein in veins if vein.id not in empty_ids]
    arteries = [
        artery for artery in arteries
        if artery.source not in empty_ids and artery.target not in empty_ids
    ]
    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(veins)),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


def _place_spell_attack_modes(spell: Any, graph: SpellLogicGraph) -> SpellLogicGraph:
    """Put ranged beside its distance in target; keep melee directly on Body."""
    attack_veins = [vein for vein in graph.veins if vein.role == "attack"]
    if not attack_veins:
        return graph

    veins = list(graph.veins)
    arteries = list(graph.arteries)
    used_ids = {vein.id for vein in veins}
    description = _description_before_scaling(spell)

    def explicit_ranged_distance() -> str:
        attack_match = re.search(r"make\s+(?:a\s+)?ranged\s+(?:spell|weapon)\s+attack", description, re.IGNORECASE)
        if attack_match:
            before = description[max(0, attack_match.start() - 320):attack_match.start()]
            distances = re.findall(r"\bwithin\s+(\d+)\s*(?:feet|foot|ft)\b", before, re.IGNORECASE)
            if distances:
                return f"{distances[-1]}ft"
            after = description[attack_match.end():attack_match.end() + 240]
            stated_range = re.search(r"\brange\s+of\s+(\d+)\s*(?:feet|foot|ft)\b", after, re.IGNORECASE)
            if stated_range:
                return f"{stated_range.group(1)}ft"
            if re.search(r"ranged\s+weapon\s+attack", attack_match.group(0), re.IGNORECASE):
                return "WPNrange"
        return ""

    for attack_vein in attack_veins:
        attack_organ = next((organ for organ in attack_vein.organs if organ.kind == "attack"), None)
        if attack_organ is None:
            continue
        low = attack_organ.value.casefold()
        if "ranged" in low and "melee" in low:
            mode = "rangedmelee"
        elif "ranged" in low:
            mode = "ranged"
        elif "melee" in low:
            mode = "melee"
        else:
            mode = "ATK"

        extras = [organ for organ in attack_vein.organs if organ is not attack_organ]
        count_extras = [organ for organ in extras if organ.kind == "count"]
        other_extras = [
            OrganSpec(
                organ.kind,
                organ.value.replace("+", "") if organ.kind == "repeat" else organ.value,
                organ.skin,
                organ.parent,
            )
            for organ in extras
            if organ.kind != "count"
        ]
        downstream = next((
            artery.target for artery in arteries
            if artery.source == attack_vein.id and artery.operator == "apply"
        ), None)
        target_id = downstream if any(
            vein.id == downstream and vein.role in {"target", "target_area"}
            for vein in veins
        ) else next((
            vein.id for vein in veins
            if vein.role in {"target", "target_area"} and not vein.parent_id
        ), None)

        replacement_index = next(index for index, vein in enumerate(veins) if vein.id == attack_vein.id)
        replacements: list[VeinSpec] = []
        for index, count in enumerate(count_extras, start=1):
            count_id = f"{attack_vein.id}_count"
            while count_id in used_ids:
                count_id += str(index)
            used_ids.add(count_id)
            number = re.match(r"\d+", count.value)
            replacements.append(VeinSpec(
                count_id,
                "body_marker",
                (OrganSpec("count", number.group(0) if number else count.value),),
                None if attack_vein.anchor_deg is None else attack_vein.anchor_deg + 12,
            ))
        replacements.append(VeinSpec(
            attack_vein.id,
            "body_marker",
            (OrganSpec("attack", mode),),
            attack_vein.anchor_deg,
            attack_vein.parent_id,
        ))
        veins.pop(replacement_index)
        if target_id is not None:
            target_index = next(
                (
                    index for index, vein in enumerate(veins)
                    if vein.id == target_id
                ),
                replacement_index,
            )
            insert_index = target_index
        else:
            insert_index = min(replacement_index, len(veins))
        veins[insert_index:insert_index] = replacements

        if mode == "ranged" and target_id is not None:
            derived_distance = explicit_ranged_distance()
            if derived_distance == "WPNrange":
                derived_distance = ""
                target_id = None
        if mode == "ranged" and target_id is not None:
            updated: list[VeinSpec] = []
            for vein in veins:
                if vein.id != target_id:
                    updated.append(vein)
                    continue
                organs = list(vein.organs)
                organs = [
                    organ for organ in organs
                    if not (organ.kind == "attack" and organ.value.casefold() == "ranged")
                ]
                insert = []
                if derived_distance and not any(organ.value.casefold() == derived_distance.casefold() for organ in organs):
                    insert.append(OrganSpec("range", derived_distance))
                if insert:
                    distance_index = next((
                        index for index, organ in enumerate(organs)
                        if organ.kind in {"range", "vision", "distance", "area"}
                        and re.search(r"\d+ft", organ.value, re.IGNORECASE)
                    ), len(organs))
                    organs[distance_index:distance_index] = insert
                updated.append(VeinSpec(vein.id, vein.role, tuple(organs), vein.anchor_deg, vein.parent_id))
            veins = updated

        if downstream and other_extras:
            veins = [
                VeinSpec(
                    vein.id,
                    vein.role,
                    tuple((*vein.organs, *other_extras)) if vein.id == downstream else vein.organs,
                    vein.anchor_deg,
                    vein.parent_id,
                )
                for vein in veins
            ]

        arteries = [
            artery for artery in arteries
            if not (
                artery.source == attack_vein.id
                and artery.target == downstream
                and artery.operator == "apply"
            )
        ]

    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(veins)),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


def _target_count_body_marker_value(value: str) -> str:
    text = str(value if value is not None else "").strip()
    if not text:
        return ""
    if text.casefold() == "any":
        return "00"
    text = re.sub(
        r"(CRE|OBJ|PT|SPC|CRP|WPN|TGT|AREA|PEB|FAM|ROLL)$",
        "",
        text,
        flags=re.IGNORECASE,
    )
    return text or str(value).strip()


def _place_target_counts_on_body(graph: SpellLogicGraph) -> SpellLogicGraph:
    """Read target counts before the target vein instead of inside it."""

    used_ids = {vein.id for vein in graph.veins}
    output: list[VeinSpec] = []
    changed = False

    for vein in graph.veins:
        if vein.role not in {"target", "target_area"} or vein.parent_id:
            output.append(vein)
            continue

        count_organs = [
            organ for organ in vein.organs
            if organ.kind == "count"
        ]
        if not count_organs:
            output.append(vein)
            continue

        marker_organs = []
        for organ in count_organs:
            value = _target_count_body_marker_value(organ.value)
            if value:
                marker_organs.append(OrganSpec("count", value, organ.skin, organ.parent))
        if not marker_organs:
            output.append(vein)
            continue

        marker_id = f"{vein.id}_count"
        suffix = 2
        while marker_id in used_ids:
            marker_id = f"{vein.id}_count{suffix}"
            suffix += 1
        used_ids.add(marker_id)
        output.append(VeinSpec(
            marker_id,
            "body_marker",
            tuple(marker_organs),
            None if vein.anchor_deg is None else vein.anchor_deg + 18,
        ))
        output.append(VeinSpec(
            vein.id,
            vein.role,
            tuple(organ for organ in vein.organs if organ.kind != "count"),
            vein.anchor_deg,
            vein.parent_id,
        ))
        changed = True

    if not changed:
        return graph

    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(output)),
        arteries=graph.arteries,
    )


def _build_logic_graph_raw(spell: Any) -> SpellLogicGraph:
    """Build the Body logic graph for a spell row."""

    name = _get(spell, "spell_name", "name").casefold()
    if name == "awaken":
        return _enrich_graph_literals(spell, _build_awaken_graph())
    if name == "fireball":
        return _enrich_graph_literals(spell, _build_fireball_graph(spell))
    if name == "hold person":
        return _enrich_graph_literals(spell, _build_hold_person_graph(spell))
    if name == "chromatic orb":
        return _enrich_graph_literals(spell, _build_chromatic_orb_graph(spell))
    if name == "barkskin":
        return _enrich_graph_literals(spell, _build_barkskin_graph(spell))
    if name == "blindness/deafness":
        return _enrich_graph_literals(spell, _build_blindness_deafness_graph(spell))
    if name == "cure wounds":
        return _enrich_graph_literals(spell, _build_cure_wounds_graph(spell))
    if name == "counterspell":
        return _enrich_graph_literals(spell, _build_counterspell_graph(spell))
    if name == "magic missile":
        return _enrich_graph_literals(spell, _build_magic_missile_graph(spell))
    if name == "acid arrow":
        return _enrich_graph_literals(spell, _build_acid_arrow_graph(spell))
    if name == "thunderwave":
        return _enrich_graph_literals(spell, _build_thunderwave_graph(spell))
    if name == "shield":
        return _enrich_graph_literals(spell, _build_shield_graph(spell))
    if name == "bless":
        return _enrich_graph_literals(spell, _build_bless_graph(spell))
    if name == "minor illusion":
        return _build_minor_illusion_graph(spell)
    if name == "identify":
        return _build_identify_graph(spell)
    if name == "message":
        return _build_message_graph(spell)
    if name == "prestidigitation":
        return _build_prestidigitation_graph(spell)
    if name == "web":
        return _enrich_graph_literals(spell, _build_web_graph(spell))
    if name == "dimension door":
        return _build_dimension_door_graph(spell)
    if name == "flame arrows":
        return _build_flame_arrows_graph(spell)
    if name == "witch bolt":
        return _build_witch_bolt_graph(spell)
    if name == "heat metal":
        return _build_heat_metal_graph(spell)
    if name == "call lightning":
        return _build_call_lightning_graph(spell)
    if name == "jim's magic missile":
        return _build_jims_magic_missile_graph(spell)
    if name == "shadow blade":
        return _build_shadow_blade_graph(spell)
    if name == "shadow of moil":
        return _build_shadow_of_moil_graph(spell)
    if name == "life transference":
        return _build_life_transference_graph(spell)
    if name == "vampiric touch":
        return _build_vampiric_touch_graph(spell)
    if name == "enervation":
        return _build_enervation_graph(spell)
    if name == "delayed blast fireball":
        return _build_delayed_blast_fireball_graph(spell)
    if name == "etherealness":
        return _build_etherealness_graph(spell)
    if name == "temple of the gods":
        return _build_temple_of_the_gods_graph(spell)
    if name == "calm emotions":
        return _build_calm_emotions_graph(spell)
    if _is_temp_life_retaliation(spell):
        return _build_temp_life_retaliation_graph(spell)
    if _is_elemental_retaliation_shield(spell):
        return _build_elemental_retaliation_shield_graph(spell)
    if _is_absorb_and_release(spell):
        return _build_absorb_and_release_graph(spell)
    if _is_hit_point_pool_spell(spell):
        return _build_hit_point_pool_graph(spell)
    if _is_holy_weapon_pattern(spell):
        return _build_holy_weapon_graph(spell)
    if _is_split_start_end_damage(spell):
        return _build_split_start_end_damage_graph(spell)
    if _is_booming_weapon_pattern(spell):
        return _build_booming_weapon_graph(spell)
    if _is_leaping_flame_weapon_pattern(spell):
        return _build_leaping_flame_weapon_graph(spell)

    veins: list[VeinSpec] = []
    arteries: list[ArterySpec] = []
    detail_ids: list[str] = []
    detail_stages: dict[str, str] = {}

    range_value = _short_range(_get(spell, "range"))
    area_value = _short_area(_get(spell, "area"))
    external_area_value = _short_area(_external_area_text(spell))
    foundry_area_value = _short_area(_foundry_area_text(spell))
    if foundry_area_value and (not area_value or not _area_is_atomic(area_value)):
        area_value = foundry_area_value
    if external_area_value and (
        not area_value
        or not _area_is_atomic(area_value)
        or area_value.startswith("area")
    ):
        area_value = external_area_value
    if not area_value or not _area_is_atomic(area_value):
        description_area_value = _short_area(_description(spell))
        if (
            description_area_value
            and _area_is_atomic(description_area_value)
            and not description_area_value.startswith("area")
        ):
            area_value = description_area_value
    save_value = _short_save(spell)
    attack_organs = _attack_organs(spell)
    description = _description(spell)

    target_id = "zone" if area_value else "target"
    target_role = "target_area" if area_value else "target"
    target_organs: list[OrganSpec] = []
    target_organs.extend(_target_detail_organs(spell, has_area=bool(area_value)))
    target_organs.extend(_target_count_organs(spell))
    target_organs.extend(_target_constraint_organs(spell, range_value))
    if not any(organ.kind == "target" for organ in target_organs):
        target_organs.insert(
            0,
            OrganSpec(
                "target",
                get_symbol("entity", "area" if area_value else "generic_target", "AREA" if area_value else "TGT"),
            ),
        )
    target_organs = _compact_counted_target_units(target_organs)
    if range_value and not (range_value == "self" and _has_organ_value(target_organs, "SELF")):
        target_organs.append(OrganSpec("range", range_value))
    if area_value:
        target_organs.append(OrganSpec("area", area_value))
    if attack_organs:
        veins.append(VeinSpec("attack", "attack", attack_organs, anchor_deg=70))
    if target_organs:
        veins.append(VeinSpec(target_id, target_role, _dedupe_organs(target_organs), anchor_deg=25))

    machimi_recipe = _machimi_recipe_for_spell(spell)
    if machimi_recipe:
        veins.append(
            VeinSpec(
                "molecule",
                "molecule",
                (OrganSpec("machimi", _machimi_display_text(machimi_recipe)),),
                anchor_deg=105,
            )
        )

    if save_value:
        veins.append(
            VeinSpec(
                "save",
                "save",
                (
                    OrganSpec("symbol", ROLE_SYMBOLS.get("save", "SV")),
                    OrganSpec("save", save_value),
                ),
                anchor_deg=315,
            )
        )

    type_organs = _type_organs(spell)
    damage_values = _extract_damage_values(spell)
    damage_organs: list[OrganSpec] = []
    for damage_dice in damage_values:
        damage_organs.append(OrganSpec("damage", damage_dice))
    if damage_values:
        damage_organs.extend(type_organs)
    variable_damage_type = _variable_damage_type_marker(spell)

    heal_organs = _heal_organs(spell)
    summon_organs = _summon_organs(spell)
    transform_organs = _transform_organs(spell)
    condition_organs = _condition_organs(spell)
    choice_organs = _choice_organs(spell)
    timing_organs = _timing_organs(spell)
    semantic_organs = _semantic_effect_organs(spell)
    damage_precedes_save = _damage_then_save(spell)
    choice_selects_one_damage_type = any(
        organ.kind == "choice_count" and organ.value == "1"
        for organ in choice_organs
    ) and any(
        organ.kind == "type"
        for organ in choice_organs
    )
    if choice_selects_one_damage_type:
        damage_organs = [
            organ for organ in damage_organs
            if organ.kind != "type"
        ]
    elif variable_damage_type:
        damage_organs = [
            organ for organ in damage_organs
            if organ.kind != "type"
        ]
        if damage_values:
            damage_organs.append(OrganSpec("type_mode", variable_damage_type))

    main_id = ""
    tag_value = _clean(_get(spell, "tag")).casefold()
    damage_is_primary = bool(damage_organs) and tag_value == "damage"
    if damage_is_primary:
        main_id = "damage"
        veins.append(VeinSpec(main_id, "damage", _pack_resolution_organs(damage_organs, timing_organs), anchor_deg=145))
    elif damage_organs:
        main_id = "damage"
        veins.append(VeinSpec(main_id, "damage", _pack_resolution_organs(damage_organs, timing_organs), anchor_deg=145))
    elif heal_organs:
        main_id = "heal"
        veins.append(VeinSpec(main_id, "heal", _pack_resolution_organs(heal_organs, timing_organs), anchor_deg=145))
    elif summon_organs:
        main_id = "summon"
        veins.append(VeinSpec(main_id, "summon", _pack_resolution_organs(summon_organs, timing_organs), anchor_deg=145))
    elif transform_organs:
        main_id = "transform"
        veins.append(VeinSpec(main_id, "transform", _pack_resolution_organs(transform_organs, timing_organs), anchor_deg=145))
    else:
        tag = _clean(_get(spell, "tag"))
        if tag:
            role = "heal" if tag.casefold() in {"healing", "heal", "soin"} else "effect"
            effect_organs = [OrganSpec("tag", tag[:8])]
            effect_organs.extend(_effect_detail_organs(spell))
            effect_organs.extend(timing_organs)
            main_id = "effect"
            veins.append(
                VeinSpec(
                    main_id,
                    role,
                    _pack_resolution_organs(effect_organs, ()),
                    anchor_deg=145,
                )
            )

    support_ids: list[str] = []
    if summon_organs and main_id and main_id != "summon":
        support_ids.append("summon")
        veins.append(
            VeinSpec(
                "summon",
                "summon",
                _pack_resolution_organs(summon_organs, timing_organs),
                anchor_deg=70,
            )
        )
    if transform_organs and main_id and main_id != "transform":
        support_ids.append("transform")
        veins.append(
            VeinSpec(
                "transform",
                "transform",
                _dedupe_organs(transform_organs)[:8],
                anchor_deg=70 if "summon" not in support_ids else 350,
            )
        )

    if condition_organs and main_id != "condition":
        condition_parent_id = "save" if damage_precedes_save and save_value else (main_id or None)
        veins.append(
            VeinSpec(
                "condition",
                "condition",
                _dedupe_organs(condition_organs),
                anchor_deg=220,
                parent_id=condition_parent_id,
            )
        )

    if choice_organs:
        veins.append(
            VeinSpec(
                "choice",
                "choice",
                choice_organs,
                anchor_deg=265,
                parent_id=None,
            )
        )

    _append_detail_veins(
        spell,
        veins,
        semantic_organs=semantic_organs,
        main_id=main_id or None,
        detail_ids=detail_ids,
        detail_stages=detail_stages,
        semantic_grouping=True,
    )

    duration = _short_duration(_get(spell, "duration"))
    if duration and duration.lower() != "instant":
        veins.append(
            VeinSpec(
                "duration",
                "duration",
                (OrganSpec("duration", duration),),
                anchor_deg=220 if not condition_organs else 300,
                parent_id=None,
            )
        )

    vein_ids = {v.id for v in veins}
    has_target = target_id in vein_ids
    if "attack" in vein_ids and has_target:
        arteries.append(ArterySpec("attack", target_id, "apply"))
    if has_target and "molecule" in vein_ids:
        arteries.append(ArterySpec(target_id, "molecule", "create"))
        if "save" in vein_ids:
            arteries.append(ArterySpec("molecule", "save", "apply"))
        elif main_id:
            arteries.append(ArterySpec("molecule", main_id, "apply"))
    elif has_target and "save" in vein_ids:
        arteries.append(ArterySpec(target_id, "save", "apply"))
    for support_id in support_ids:
        if main_id:
            arteries.append(ArterySpec(support_id, main_id, "create"))

    main_entry = main_id
    if "choice" in vein_ids and main_id:
        if "save" in vein_ids:
            arteries.append(ArterySpec("save", "choice", "apply"))
            if main_id == "damage" and _has_half_success(spell):
                arteries.append(ArterySpec("save", main_id, "success_half"))
        arteries.append(ArterySpec("choice", main_id, _main_relation_operator(spell, main_id)))
        main_entry = "choice"
    elif main_id:
        if "save" in vein_ids:
            if damage_precedes_save and main_id == "damage":
                damage_source = "molecule" if "molecule" in vein_ids else target_id
                arteries.append(ArterySpec(damage_source, main_id, "apply"))
            else:
                operator = "success_half" if _has_half_success(spell) and main_id == "damage" else "fail"
                arteries.append(ArterySpec("save", main_id, operator))

    for detail_id in detail_ids:
        if detail_stages.get(detail_id) == "save_fail":
            arteries.append(ArterySpec("save", detail_id, "fail"))

    if "condition" in vein_ids:
        condition_operator = _condition_relation_operator(spell, condition_organs)
        if damage_precedes_save and "save" in vein_ids:
            arteries.append(ArterySpec("save", "condition", condition_operator))
        elif main_id and main_id != "condition":
            arteries.append(ArterySpec(main_id, "condition", condition_operator))
        elif "save" in vein_ids:
            arteries.append(ArterySpec("save", "condition", condition_operator))

    before_target_detail_ids = [
        detail_id for detail_id in detail_ids
        if detail_stages.get(detail_id) == "before_target"
    ]
    after_main_detail_ids = [
        detail_id for detail_id in detail_ids
        if detail_stages.get(detail_id) == "after_main"
    ]
    dependent_detail_ids = [
        detail_id for detail_id in detail_ids
        if detail_stages.get(detail_id) in {"dependent", "save_fail"}
    ]
    normal_resolution_order = [
        "save" if "save" in vein_ids else "",
        "choice" if "choice" in vein_ids else "",
        "summon" if "summon" in support_ids else "",
        "transform" if "transform" in support_ids else "",
        main_id,
    ]
    if damage_precedes_save and main_id == "damage":
        normal_resolution_order = [
            main_id,
            "save" if "save" in vein_ids else "",
            "choice" if "choice" in vein_ids else "",
            "summon" if "summon" in support_ids else "",
            "transform" if "transform" in support_ids else "",
        ]
    read_order = [
        *before_target_detail_ids,
        "attack" if "attack" in vein_ids else "",
        target_id if has_target else "",
        "molecule" if "molecule" in vein_ids else "",
        *normal_resolution_order,
        *dependent_detail_ids,
        "condition" if "condition" in vein_ids else "",
        *after_main_detail_ids,
        "duration" if "duration" in vein_ids else "",
    ]
    veins = _order_veins_for_reading(veins, read_order)

    graph = SpellLogicGraph(veins=tuple(veins), arteries=tuple(arteries))
    if _is_next_hit_enhancement(spell) or _is_continuous_hit_enhancement(spell):
        graph = _restructure_next_hit_graph(spell, graph)
    graph = _split_multi_damage_events(spell, graph)
    graph = _add_break_on_damage_dependency(spell, graph)
    graph = _annotate_timed_damage_triggers(spell, graph)
    return graph


def _normalize_damage_type_choice_trees(graph: SpellLogicGraph) -> SpellLogicGraph:
    veins = list(graph.veins)
    arteries = list(graph.arteries)
    by_id = {vein.id: vein for vein in veins}

    for choice in [vein for vein in veins if vein.role == "choice"]:
        choice_types = [
            organ for organ in choice.organs
            if organ.kind in {"type", "element"}
        ]
        if len(choice_types) < 2:
            continue

        directly_linked_damage = []
        for artery in arteries:
            other_id = None
            if artery.source == choice.id:
                other_id = artery.target
            elif artery.target == choice.id:
                other_id = artery.source
            other = by_id.get(other_id)
            if other is not None and other.role == "damage":
                directly_linked_damage.append(other)
        if not directly_linked_damage:
            continue
        damage = directly_linked_damage[0]
        if not any(organ.kind == "damage" for organ in damage.organs):
            continue

        connector = OrganSpec("connector", "PT", parent=choice.id)
        damage_organs = list(damage.organs)
        if not any(
            organ.kind == "connector" and organ.parent == choice.id
            for organ in damage_organs
        ):
            damage_organs.append(connector)
        damage = VeinSpec(
            damage.id,
            damage.role,
            tuple(damage_organs),
            damage.anchor_deg,
            damage.parent_id,
        )
        choice = VeinSpec(
            choice.id,
            choice.role,
            choice.organs,
            choice.anchor_deg,
            damage.id,
        )
        veins = [
            damage if vein.id == damage.id else choice if vein.id == choice.id else vein
            for vein in veins
        ]
        by_id[damage.id] = damage
        by_id[choice.id] = choice
        arteries = [
            artery for artery in arteries
            if {artery.source, artery.target} != {damage.id, choice.id}
        ]
        arteries.append(ArterySpec(damage.id, choice.id, "branch"))

    return SpellLogicGraph(
        veins=tuple(_parent_first_veins(veins)),
        arteries=tuple(_dedupe_arteries(arteries)),
    )


def build_logic_graph(spell: Any) -> SpellLogicGraph:
    """Build and normalize the complete Body logic graph for a spell row."""

    name = _get(spell, "spell_name", "name").casefold()
    graph = _expand_choice_trees(spell, _build_logic_graph_raw(spell))
    graph = _expand_summon_profile_choices(spell, graph)
    graph = _replace_known_choice_model(spell, graph)
    graph = _augment_concrete_effects(spell, graph)
    graph = _normalize_graph_grammar(spell, graph)
    graph = _normalize_damage_type_choice_trees(graph)
    graph = _place_spell_attack_modes(spell, graph)
    graph = _place_target_counts_on_body(graph)
    if name == "lightning arrow":
        graph = SpellLogicGraph(
            veins=tuple(
                vein for vein in graph.veins
                if not (
                    vein.role == "body_marker"
                    and any(
                        organ.kind == "attack"
                        and organ.value.casefold() == "ranged"
                        for organ in vein.organs
                    )
                )
            ),
            arteries=graph.arteries,
        )
    if name not in {"identify", "message", "prestidigitation"}:
        graph = _separate_effect_targets(graph)
    return _remove_empty_logic_veins(graph)

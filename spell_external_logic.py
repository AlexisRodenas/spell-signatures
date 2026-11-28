"""World rules implied by a symbol and therefore omitted from spell figures."""

from __future__ import annotations


DAMAGE_TYPE_DEFAULTS = {
    "fire": {
        "effects": ("IGN",),
        "ignition_level": 1,
        "description": "Fire burns or ignites material unless an exception says otherwise.",
    },
}

IGNITION_LEVELS = {
    0: "Cannot ignite or sustain combustion.",
    1: "Ignites exposed combustible material, excluding worn or carried objects.",
    2: "Ignites and sustains combustion on a target, including worn or carried material.",
    3: "Forces normally resistant material into combustion.",
}

TARGET_DEFAULTS = {
    "entities": ("CRE", "OBJ"),
    "exclude_worn_or_carried_objects": True,
}


def implies(damage_type: str, effect: str) -> bool:
    rule = DAMAGE_TYPE_DEFAULTS.get(str(damage_type).casefold(), {})
    return str(effect).upper() in rule.get("effects", ())


def ignition_level(damage_type: str) -> int:
    rule = DAMAGE_TYPE_DEFAULTS.get(str(damage_type).casefold(), {})
    return int(rule.get("ignition_level", 0))

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from functools import reduce
from math import gcd
import re
from typing import Any, Iterable, Mapping


# Machimi V2.0 constants.
# The module intentionally stays independent from the spell graph renderer:
# it describes what a material/effect is, not its range, duration, area, or target.

POWER = {
    "T": {"die": 4, "rank": 1, "label": "trace"},
    "F": {"die": 6, "rank": 2, "label": "standard"},
    "P": {"die": 8, "rank": 3, "label": "powerful"},
    "I": {"die": 10, "rank": 4, "label": "intense"},
    "S": {"die": 12, "rank": 5, "label": "supreme"},
}

POWER_ORDER = ["T", "F", "P", "I", "S"]
POWER_BY_RANK = {spec["rank"]: code for code, spec in POWER.items()}

FORM_ORDER = ["LIN", "BRA", "CYC", "RAD", "POL", "SOL", "COM"]

FORM_INFO = {
    "LIN": {
        "verb": "transport",
        "role": "liquid, gas, diffusion, inhaled poison, potion",
    },
    "BRA": {
        "verb": "retain",
        "role": "surface, grease, glue, gel, resin, thick substance",
    },
    "CYC": {
        "verb": "stabilize",
        "role": "storage, conservation, delayed release, crystal stability",
    },
    "RAD": {
        "verb": "release",
        "role": "explosion, discharge, wave, breath, brutal release",
    },
    "POL": {
        "verb": "link",
        "role": "fiber, web, rope, membrane, repeated chain",
    },
    "SOL": {
        "verb": "solidify",
        "role": "solid network, stone, metal, glass, crystal, wall",
    },
    "COM": {
        "verb": "target",
        "role": "biological, mental, or precise interaction",
    },
}

FAMILY_ORDER = [
    "FE",
    "FR",
    "EL",
    "ON",
    "RE",
    "ST",
    "CO",
    "MA",
    "FL",
    "LI",
    "VI",
    "VE",
    "AR",
    "OM",
]

FAMILY_INFO = {
    "FE": {
        "name": "fire",
        "role": "heat, burn, flame, inflammation",
        "dnd_type": "fire",
        "opposed": "FR",
    },
    "FR": {
        "name": "cold",
        "role": "cold, frost, freezing, thermal weakening",
        "dnd_type": "cold",
        "opposed": "FE",
    },
    "EL": {
        "name": "electricity",
        "role": "charge, current, lightning, conduction",
        "dnd_type": "lightning",
        "opposed": None,
    },
    "ON": {
        "name": "wave",
        "role": "vibration, sound shock, pressure wave",
        "dnd_type": "thunder",
        "opposed": None,
    },
    "RE": {
        "name": "reaction",
        "role": "instability, combustion, fast transformation",
        "dnd_type": None,
        "opposed": "ST",
    },
    "ST": {
        "name": "stasis",
        "role": "stability, inertia, conservation, reaction neutralization",
        "dnd_type": None,
        "opposed": "RE",
    },
    "CO": {
        "name": "corrosion",
        "role": "acid, dissolution, erosion",
        "dnd_type": "acid",
        "opposed": "MA",
    },
    "MA": {
        "name": "matter",
        "role": "mass, cohesion, solidity, physical resistance",
        "dnd_type": "structure",
        "opposed": "CO",
    },
    "FL": {
        "name": "flux",
        "role": "fluidity, liquid, gas, vapor, diffusion, slipperiness",
        "dnd_type": "fluid",
        "opposed": "LI",
    },
    "LI": {
        "name": "link",
        "role": "adhesion, glue, attachment, restraint, tear resistance",
        "dnd_type": "restraint",
        "opposed": "FL",
    },
    "VI": {
        "name": "vitality",
        "role": "nutrition, healing, growth, regeneration, living matter",
        "dnd_type": "heal",
        "opposed": "VE",
    },
    "VE": {
        "name": "venom",
        "role": "poison, disease, biological necrosis, intoxication",
        "dnd_type": "poison",
        "opposed": "VI",
    },
    "AR": {
        "name": "arcane",
        "role": "magical activation, force, supernatural manifestation",
        "dnd_type": "force",
        "opposed": "OM",
    },
    "OM": {
        "name": "shadow",
        "role": "void, corruption, entropy, erasure",
        "dnd_type": "necrotic",
        "opposed": "AR",
    },
}

OPPOSED = {
    family: info["opposed"]
    for family, info in FAMILY_INFO.items()
    if info.get("opposed")
}

OPPOSITION_PAIRS = [
    ("FE", "FR"),
    ("RE", "ST"),
    ("CO", "MA"),
    ("FL", "LI"),
    ("VI", "VE"),
    ("AR", "OM"),
]

THRESHOLD_BANDS = [
    (1, 5, "1-5"),
    (6, 8, "6-8"),
    (9, 11, "9-11"),
    (12, 17, "12-17"),
    (18, 10_000_000, "18+"),
]

THRESHOLD_LABELS = {
    "FE": [
        "descriptive heat",
        "weak burn or hot object",
        "fire damage possible",
        "ignition possible",
        "extreme heat",
    ],
    "FR": [
        "descriptive cold",
        "frost or weak slowing",
        "cold damage possible",
        "freezing or thermal weakening",
        "extreme cold or stasis",
    ],
    "EL": [
        "spark",
        "weak current or conductor",
        "lightning damage possible",
        "violent discharge or disruption",
        "extreme lightning",
    ],
    "ON": [
        "vibration",
        "weak sound or pressure",
        "thunder damage possible",
        "push or prone possible",
        "destructive wave",
    ],
    "RE": [
        "descriptive reactivity",
        "flammable or unstable",
        "reliable reaction",
        "explosive if RAD",
        "chain reaction",
    ],
    "ST": [
        "briefly stable",
        "normally stable",
        "good conservation",
        "very stable",
        "nearly inert",
    ],
    "CO": [
        "corrosive irritant",
        "weak acid",
        "dangerous acid",
        "strong dissolution",
        "extreme destruction",
    ],
    "MA": [
        "fragile matter",
        "ordinary object",
        "solid material",
        "robust stone or metal",
        "exceptional material",
    ],
    "FL": [
        "weak moisture or fluid",
        "liquid",
        "very mobile liquid",
        "vapor or gas",
        "very diffuse cloud",
    ],
    "LI": [
        "descriptive stickiness",
        "difficult terrain",
        "escape test",
        "Restrained possible",
        "major restraint",
    ],
    "VI": [
        "trace nutrient",
        "viable organic matter",
        "strong healing or nutrition possible",
        "regeneration or restoration",
        "major vitality",
    ],
    "VE": [
        "irritant",
        "weak poison",
        "poison damage",
        "Poisoned or paralysis possible",
        "severe toxin",
    ],
    "AR": [
        "magical trace",
        "weak activation or minor force",
        "active force or magic",
        "strong supernatural manifestation",
        "major magic effect",
    ],
    "OM": [
        "weak shadow or entropy",
        "weak corruption",
        "necrotic or obscuring possible",
        "strong corruption or psychic effect",
        "major entropy",
    ],
}

MATERIAL_DC_BANDS = [
    (1, 2, 10),
    (3, 5, 11),
    (6, 8, 12),
    (9, 11, 13),
    (12, 14, 14),
    (15, 17, 15),
    (18, 20, 16),
    (21, 23, 17),
    (24, 26, 18),
    (27, 29, 19),
    (30, 10_000_000, 20),
]

DAMAGE_FAMILIES = {"FE", "FR", "EL", "ON", "CO", "VE", "AR", "OM"}
ACTIVE_RAD_FAMILIES = {"FE", "FR", "EL", "ON", "CO", "VE", "AR", "OM"}
LIN_TRANSPORTABLE_FAMILIES = {"FE", "FR", "EL", "ON", "RE", "CO", "VI", "VE", "AR", "OM"}
BRA_SUPPORT_FAMILIES = {"FL", "LI", "MA", "CO"}
CYC_STORABLE_FAMILIES = {"FE", "FR", "EL", "RE", "VI", "VE", "AR", "OM"}
COM_FAMILIES = {"VI", "VE", "AR", "OM"}

SUPPORT_RULES = {
    "heal": {"carrier": {"VI"}, "support": {"AR"}},
    "repair": {"carrier": {"MA"}, "support": {"AR", "ST"}},
    "alchemical_damage": {"carrier": DAMAGE_FAMILIES, "support": {"RE", "AR"}},
    "protection": {"carrier": {"MA"}, "support": {"ST"}},
    "purification": {"carrier": {"VI", "AR"}, "support": {"ST"}},
    "refined_poison": {"carrier": {"VE"}, "support": {"OM"}},
}

ATOM_RE = re.compile(
    r"^(?:(\d+))?(FE|FR|EL|ON|RE|ST|CO|MA|FL|LI|VI|VE|AR|OM)"
    r"\.([TFPIS])(\d+)"
    r"(?:(?::|\[)(carrier|support|threshold)\]?)?$",
    re.IGNORECASE,
)
PROPORTION_RE = re.compile(r"^p(\d+)$", re.IGNORECASE)
FORM_RE = r"(?:LIN|BRA|CYC|RAD|POL|SOL|COM)(?:/(?:LIN|BRA|CYC|RAD|POL|SOL|COM))*"


STANDARD_RECIPES = {
    "acid arrow": "LIN/RAD CO.P4 FL.F1",
    "acid splash": "RAD CO.F1 FL.T1",
    "alcohol light": "LIN FL.F3 RE.F1 VE.T1",
    "alcohol strong": "LIN FL.F3 RE.P2 VE.F2",
    "clean water": "LIN FL.F4 VI.T1",
    "cloudkill": "LIN FL.I3 VE.P5 AR.T1",
    "continual flame": "CYC FE.T1 AR.F2 ST.P2",
    "cure wounds": "COM VI.P1 AR.T1",
    "fog cloud": "LIN FL.I3 ST.T1",
    "fireball": "RAD FE.F8 RE.P2 AR.T1",
    "grease": "BRA FL.F3 ST.F1",
    "healing word": "RAD/COM VI.T1 AR.T1",
    "melf acid arrow": "LIN/RAD CO.P4 FL.F1",
    "non potable water": "LIN FL.F4 VE.T1",
    "potion of healing": "LIN VI.T2 AR.T2 / CYC ST.T1",
    "potion of greater healing": "LIN VI.T4 AR.T4 / CYC ST.F1",
    "stinking cloud": "LIN FL.I3 VE.F2 ST.T1",
    "web": "MIX / POL MA.P3 LI.F3 2RE.T1 / BRA LI.I3",
    "wall of fire": "RAD/SOL FE.F5 RE.F2 AR.T1",
    "wall of ice": "SOL MA.F2 FR.P4 ST.T1",
    "wall of stone": "SOL MA.I4 ST.F2",
}

MATERIAL_RECIPES = {
    "acid gel": "BRA LI.F1 CO.P3",
    "acid liquid": "LIN FL.F2 CO.P4",
    "black resin": "BRA LI.P3 OM.F1 ST.T1",
    "celestial steel": "SOL MA.I3 AR.F2 ST.F1",
    "created wood": "SOL/POL MA.F3 VI.F1 ST.T1",
    "crystal magic": "SOL MA.P3 ST.P2 AR.T1",
    "dense metal": "SOL MA.I4 EL.T1",
    "ember glass": "SOL MA.P3 FE.F2 RE.T1 / CYC ST.F1",
    "flammable oil": "BRA FL.F3 RE.F2",
    "force wall": "SOL AR.P4 ST.F2",
    "living ice": "SOL MA.F2 FR.P3 VI.F1 AR.T1",
    "mithral": "SOL MA.P3 AR.P2 FL.T1",
    "non flammable grease": "BRA FL.F3 ST.F1",
    "sand": "BRA MA.F2 FL.T1 ST.T1",
    "shadow solid": "SOL MA.T1 OM.P3 AR.T1",
    "simple food": "COM VI.P3 MA.F2 / CYC ST.F1",
    "stone": "SOL MA.I3 ST.F2",
    "toxic gas": "LIN FL.I3 VE.P5 AR.T1",
    "vegetal rope": "POL MA.F3 LI.T1 VI.T1",
    "water": "LIN FL.F4 ST.T1",
}


@dataclass(frozen=True)
class Atom:
    family: str
    power: str
    quantity: int
    role: str = ""

    @property
    def die(self) -> int:
        return POWER[self.power]["die"]

    @property
    def rank(self) -> int:
        return POWER[self.power]["rank"]

    @property
    def score(self) -> int:
        return self.quantity * self.rank

    @property
    def dice(self) -> str:
        return f"{self.quantity}d{self.die}"


@dataclass(frozen=True)
class Component:
    shapes: tuple[str, ...]
    atoms: tuple[Atom, ...]
    proportion: int = 1


@dataclass(frozen=True)
class Recipe:
    components: tuple[Component, ...]
    reactive_mix: bool = False
    source: str = ""


@dataclass(frozen=True)
class ValidationIssue:
    severity: str
    code: str
    message: str


@dataclass(frozen=True)
class ThresholdEvaluation:
    family: str
    score: int
    band: str
    material_dc: int
    consequence: str


@dataclass(frozen=True)
class ActiveEffect:
    kind: str
    family: str
    dnd_type: str | None
    dice: str
    score: int
    material_dc: int
    support_bonus: int = 0
    support_families: tuple[str, ...] = ()
    suggested_saves: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class ResolvedComponent:
    component: Component
    atoms: tuple[Atom, ...]
    opposition_log: tuple[str, ...] = ()

    @property
    def scores(self) -> dict[str, int]:
        return scores_by_family(self.atoms)

    @property
    def dominant_family(self) -> str | None:
        return dominant_family(self.scores)

    @property
    def thresholds(self) -> tuple[ThresholdEvaluation, ...]:
        return tuple(
            threshold_evaluation(family, score)
            for family, score in self.scores.items()
            if score > 0
        )

    @property
    def active_effects(self) -> tuple[ActiveEffect, ...]:
        return tuple(active_effects_for_component(self))

    @property
    def validation_issues(self) -> tuple[ValidationIssue, ...]:
        return tuple(validate_component(self.component, self.scores))


@dataclass(frozen=True)
class ResolvedRecipe:
    recipe: Recipe
    components: tuple[ResolvedComponent, ...]

    @property
    def atoms(self) -> tuple[Atom, ...]:
        all_atoms: list[Atom] = []
        for component in self.components:
            all_atoms.extend(component.atoms)
        return normalize_atoms(all_atoms)

    @property
    def scores(self) -> dict[str, int]:
        if self.recipe.reactive_mix or len(self.components) <= 1:
            return scores_by_family(self.atoms)
        scores: dict[str, int] = defaultdict(int)
        for component in self.components:
            for family, score in component.scores.items():
                scores[family] = max(scores[family], score)
        return {family: scores[family] for family in FAMILY_ORDER if scores[family]}

    @property
    def dominant_family(self) -> str | None:
        return dominant_family(self.scores)

    @property
    def thresholds(self) -> tuple[ThresholdEvaluation, ...]:
        return tuple(
            threshold_evaluation(family, score)
            for family, score in self.scores.items()
            if score > 0
        )

    @property
    def active_effects(self) -> tuple[ActiveEffect, ...]:
        effects: list[ActiveEffect] = []
        for component in self.components:
            effects.extend(component.active_effects)
        return tuple(strongest_effects(effects))

    @property
    def validation_issues(self) -> tuple[ValidationIssue, ...]:
        issues: list[ValidationIssue] = []
        for component in self.components:
            issues.extend(component.validation_issues)
        return tuple(issues)

    @property
    def opposition_log(self) -> tuple[str, ...]:
        lines: list[str] = []
        for component in self.components:
            lines.extend(component.opposition_log)
        return tuple(lines)

    def score(self, family: str) -> int:
        return self.scores.get(family, 0)

    def dice_for_family(self, family: str) -> str:
        if not (self.recipe.reactive_mix or len(self.components) <= 1):
            best_atoms: tuple[Atom, ...] = ()
            best_score = 0
            for component in self.components:
                atoms = tuple(atom for atom in component.atoms if atom.family == family)
                score = sum(atom.score for atom in atoms)
                if score > best_score:
                    best_score = score
                    best_atoms = atoms
            return dice_for_atoms(best_atoms)
        atoms = [atom for atom in self.atoms if atom.family == family]
        return dice_for_atoms(atoms)

    def dnd_types(self) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for effect in self.active_effects:
            if effect.dnd_type and effect.dnd_type not in seen:
                seen.add(effect.dnd_type)
                result.append(effect.dnd_type)
        if result:
            return result
        for component in self.components:
            family = component.dominant_family
            dnd_type = family_dnd_type(family)
            if dnd_type and dnd_type not in seen:
                seen.add(dnd_type)
                result.append(dnd_type)
        return result


def parse_recipe(text: str) -> Recipe:
    cleaned = _prepare_recipe_text(text)
    reactive_mix = " REACTIVE " in f" {cleaned.upper()} "
    cleaned = re.sub(r"\bREACTIVE\b", "", cleaned, flags=re.IGNORECASE).strip()
    parts = [part.strip() for part in re.split(r"\s+/\s+", cleaned) if part.strip()]

    components: list[Component] = []
    for part in parts:
        upper = part.upper()
        if upper == "MIX":
            continue
        if upper.startswith("MIX "):
            part = part[4:].strip()
            if not part:
                continue
        components.append(parse_component(part))
    if not components:
        raise ValueError(f"Recipe has no component: {text!r}")
    return Recipe(tuple(normalize_component_proportions(components)), reactive_mix=reactive_mix, source=text)


def parse_component(text: str) -> Component:
    tokens = _clean_recipe_text(text).split()
    if not tokens:
        raise ValueError("Empty Machimi component")

    proportion = 1
    proportion_match = PROPORTION_RE.match(tokens[0])
    if proportion_match:
        proportion = int(proportion_match.group(1))
        tokens = tokens[1:]
    if not tokens:
        raise ValueError(f"Component without shape: {text!r}")

    shapes = tuple(shape for shape in tokens[0].upper().split("/") if shape)
    unknown_shapes = [shape for shape in shapes if shape not in FORM_ORDER and shape != "MIX"]
    if unknown_shapes:
        raise ValueError(f"Unknown Machimi shape(s): {', '.join(unknown_shapes)}")

    atoms = tuple(parse_atom_token(token) for token in tokens[1:])
    return Component(shapes=canonical_shapes(shapes), atoms=normalize_atoms(atoms), proportion=proportion)


def parse_atom_token(token: str) -> Atom:
    match = ATOM_RE.match(token.strip())
    if not match:
        raise ValueError(f"Invalid Machimi atom token: {token!r}")
    multiplier, family, power, quantity, role = match.groups()
    total_quantity = int(quantity) * int(multiplier or "1")
    return Atom(family.upper(), power.upper(), total_quantity, (role or "").lower())


def recipe_from_json(data: Mapping[str, Any]) -> Recipe:
    components: list[Component] = []
    for component_data in data.get("components", ()):
        shape_value = component_data.get("shape", component_data.get("shapes", ()))
        if isinstance(shape_value, str):
            shapes = tuple(shape for shape in shape_value.upper().split("/") if shape)
        else:
            shapes = tuple(str(shape).upper() for shape in shape_value)
        atoms = []
        for atom_data in component_data.get("atoms", ()):
            atoms.append(
                Atom(
                    str(atom_data["family"]).upper(),
                    str(atom_data["power"]).upper(),
                    int(atom_data["quantity"]),
                    str(atom_data.get("role", "")).lower(),
                )
            )
        components.append(
            Component(
                shapes=canonical_shapes(shapes),
                atoms=normalize_atoms(atoms),
                proportion=int(component_data.get("proportion", 1)),
            )
        )
    if not components:
        raise ValueError("Machimi JSON recipe has no components")
    return Recipe(
        components=tuple(normalize_component_proportions(components)),
        reactive_mix=bool(data.get("reactive_mix", False)),
        source=str(data.get("id", data.get("name", ""))),
    )


def recipe_to_json(recipe: Recipe | str) -> dict[str, Any]:
    if isinstance(recipe, str):
        recipe = parse_recipe(recipe)
    return {
        "version": "Machimi V2.0",
        "reactive_mix": recipe.reactive_mix,
        "components": [
            {
                "proportion": component.proportion,
                "shape": "/".join(component.shapes),
                "atoms": [
                    {
                        "family": atom.family,
                        "power": atom.power,
                        "quantity": atom.quantity,
                        **({"role": atom.role} if atom.role else {}),
                    }
                    for atom in component.atoms
                ],
            }
            for component in recipe.components
        ],
    }


def resolve_recipe(recipe: Recipe | str | Mapping[str, Any]) -> ResolvedRecipe:
    if isinstance(recipe, str):
        recipe = parse_recipe(recipe)
    elif isinstance(recipe, Mapping):
        recipe = recipe_from_json(recipe)

    components = tuple(resolve_component(component) for component in recipe.components)
    if recipe.reactive_mix:
        atoms: list[Atom] = []
        for component in components:
            atoms.extend(component.atoms)
        reactive_component = Component(("MIX",), normalize_atoms(atoms))
        components = (resolve_component(reactive_component),)
    return ResolvedRecipe(recipe=recipe, components=components)


def resolve_component(component: Component) -> ResolvedComponent:
    by_family: dict[str, list[Atom]] = defaultdict(list)
    for atom in normalize_atoms(component.atoms):
        by_family[atom.family].append(atom)

    log: list[str] = []
    for left, right in OPPOSITION_PAIRS:
        left_score = sum(atom.score for atom in by_family.get(left, ()))
        right_score = sum(atom.score for atom in by_family.get(right, ()))
        if not left_score or not right_score:
            continue
        if left_score == right_score:
            by_family[left] = []
            by_family[right] = []
            log.append(f"{left}{left_score} cancels {right}{right_score}")
        elif left_score > right_score:
            residual = left_score - right_score
            by_family[left] = _atoms_for_residual_score(left, by_family[left], residual)
            by_family[right] = []
            log.append(f"{left}{left_score} - {right}{right_score} => {left}{residual}")
        else:
            residual = right_score - left_score
            by_family[right] = _atoms_for_residual_score(right, by_family[right], residual)
            by_family[left] = []
            log.append(f"{right}{right_score} - {left}{left_score} => {right}{residual}")

    atoms: list[Atom] = []
    for family in FAMILY_ORDER:
        atoms.extend(by_family.get(family, ()))
    return ResolvedComponent(component=component, atoms=normalize_atoms(atoms), opposition_log=tuple(log))


def normalize_atoms(atoms: Iterable[Atom]) -> tuple[Atom, ...]:
    merged: dict[tuple[str, str, str], int] = defaultdict(int)
    for atom in atoms:
        if atom.quantity <= 0:
            continue
        family = atom.family.upper()
        power = atom.power.upper()
        if family not in FAMILY_ORDER:
            raise ValueError(f"Unknown Machimi family: {family!r}")
        if power not in POWER_ORDER:
            raise ValueError(f"Unknown Machimi power: {power!r}")
        merged[(family, power, atom.role.lower())] += atom.quantity
    result = [
        Atom(family, power, quantity, role)
        for (family, power, role), quantity in merged.items()
    ]
    return tuple(
        sorted(
            result,
            key=lambda atom: (
                FAMILY_ORDER.index(atom.family),
                POWER_ORDER.index(atom.power),
                atom.role,
            ),
        )
    )


def normalize_component_proportions(components: Iterable[Component]) -> tuple[Component, ...]:
    component_list = list(components)
    if not component_list:
        return ()
    divisor = reduce(gcd, (max(1, component.proportion) for component in component_list))
    if divisor <= 1:
        return tuple(component_list)
    return tuple(
        Component(component.shapes, component.atoms, max(1, component.proportion // divisor))
        for component in component_list
    )


def canonical_shapes(shapes: Iterable[str]) -> tuple[str, ...]:
    unique = {shape.upper() for shape in shapes if shape}
    if "MIX" in unique:
        return ("MIX",)
    return tuple(shape for shape in FORM_ORDER if shape in unique)


def scores_by_family(atoms: Iterable[Atom]) -> dict[str, int]:
    scores: dict[str, int] = defaultdict(int)
    for atom in atoms:
        scores[atom.family] += atom.score
    return {family: scores[family] for family in FAMILY_ORDER if scores[family]}


def dominant_family(scores: Mapping[str, int]) -> str | None:
    nonzero = {family: score for family, score in scores.items() if score > 0}
    if not nonzero:
        return None
    return max(nonzero, key=lambda family: (nonzero[family], -FAMILY_ORDER.index(family)))


def family_dnd_type(family: str | None) -> str | None:
    if family is None:
        return None
    return FAMILY_INFO.get(family, {}).get("dnd_type")


def material_dc(score: int) -> int:
    score = max(0, score)
    if score <= 0:
        return 10
    for low, high, dc in MATERIAL_DC_BANDS:
        if low <= score <= high:
            return dc
    return 20


def threshold_band(score: int) -> tuple[int, str]:
    if score <= 0:
        return 0, "0"
    for index, (low, high, label) in enumerate(THRESHOLD_BANDS):
        if low <= score <= high:
            return index, label
    return len(THRESHOLD_BANDS) - 1, "18+"


def threshold_evaluation(family: str, score: int) -> ThresholdEvaluation:
    index, band = threshold_band(score)
    labels = THRESHOLD_LABELS.get(family, ())
    consequence = labels[index] if labels and index < len(labels) else ""
    return ThresholdEvaluation(
        family=family,
        score=score,
        band=band,
        material_dc=material_dc(score),
        consequence=consequence,
    )


def active_effects_for_component(component: ResolvedComponent) -> list[ActiveEffect]:
    scores = component.scores
    family = component.dominant_family
    if not family:
        return []

    shapes = set(component.component.shapes)
    effects: list[ActiveEffect] = []

    if family in DAMAGE_FAMILIES and _component_can_deal_damage(shapes, family, scores):
        support_families = _support_families_for("alchemical_damage", family, scores)
        support = sum(scores.get(support_family, 0) for support_family in support_families)
        effects.append(
            ActiveEffect(
                kind="damage",
                family=family,
                dnd_type=family_dnd_type(family),
                dice=dice_for_family(component.atoms, family),
                score=scores.get(family, 0),
                material_dc=material_dc(scores.get(family, 0)),
                support_bonus=support,
                support_families=tuple(support_families),
                suggested_saves=tuple(suggested_saves(shapes, family, scores)),
                note=_damage_note(shapes, family, scores),
            )
        )

    if family == "VI" and _component_can_heal(shapes):
        support_families = _support_families_for("heal", family, scores)
        support = sum(scores.get(support_family, 0) for support_family in support_families)
        effects.append(
            ActiveEffect(
                kind="heal",
                family=family,
                dnd_type="heal",
                dice=dice_for_family(component.atoms, family),
                score=scores.get(family, 0),
                material_dc=material_dc(scores.get(family, 0)),
                support_bonus=support,
                support_families=tuple(support_families),
                note="fixed bonus is available only when the material/module uses support as bonus",
            )
        )

    structure_family = _structure_family(shapes, scores)
    if structure_family:
        support_families = _support_families_for("protection", structure_family, scores)
        support = sum(scores.get(support_family, 0) for support_family in support_families)
        effects.append(
            ActiveEffect(
                kind="structure",
                family=structure_family,
                dnd_type="structure",
                dice=dice_for_family(component.atoms, structure_family),
                score=scores.get(structure_family, 0),
                material_dc=material_dc(scores.get(structure_family, 0)),
                support_bonus=support,
                support_families=tuple(support_families),
                note="external shape decides AC/HP/weapon geometry",
            )
        )

    if scores.get("RE", 0) and "RAD" not in shapes and (shapes & {"LIN", "BRA", "POL", "SOL"}):
        effects.append(
            ActiveEffect(
                kind="burn",
                family="RE",
                dnd_type="fire",
                dice=dice_for_family(component.atoms, "RE"),
                score=scores.get("RE", 0),
                material_dc=material_dc(scores.get("RE", 0)),
                note="triggered by fire; consumes this material line unless a resistance rule prevents it",
            )
        )

    if family == "LI" and ("POL" in shapes or "BRA" in shapes):
        effects.append(
            ActiveEffect(
                kind="control",
                family=family,
                dnd_type="restraint",
                dice=dice_for_family(component.atoms, family),
                score=scores.get(family, 0),
                material_dc=material_dc(scores.get(family, 0)),
                suggested_saves=("STR", "Athletics"),
                note=threshold_evaluation("LI", scores.get("LI", 0)).consequence,
            )
        )

    if family == "FL" and ("LIN" in shapes or "BRA" in shapes):
        effects.append(
            ActiveEffect(
                kind="transport",
                family=family,
                dnd_type="fluid",
                dice=dice_for_family(component.atoms, family),
                score=scores.get(family, 0),
                material_dc=material_dc(scores.get(family, 0)),
                suggested_saves=("DEX",) if "BRA" in shapes else (),
                note=threshold_evaluation("FL", scores.get("FL", 0)).consequence,
            )
        )

    return effects


def strongest_effects(effects: Iterable[ActiveEffect]) -> list[ActiveEffect]:
    by_key: dict[tuple[str, str], ActiveEffect] = {}
    order: list[tuple[str, str]] = []
    for effect in effects:
        key = (effect.kind, effect.family)
        previous = by_key.get(key)
        if previous is None:
            by_key[key] = effect
            order.append(key)
        elif effect.score > previous.score:
            by_key[key] = effect
    return [by_key[key] for key in order]


def suggested_saves(shapes: set[str], family: str, scores: Mapping[str, int]) -> list[str]:
    if "RAD" in shapes and family in {"FE", "FR", "EL", "ON", "CO", "AR", "OM"}:
        if family == "ON" and scores.get("ON", 0) >= 12:
            return ["STR", "CON"]
        return ["DEX"]
    if family == "VE" or ("LIN" in shapes and family in {"FR", "CO"}):
        return ["CON"]
    if "COM" in shapes and family in {"AR", "OM"}:
        return ["WIS", "INT", "CHA"]
    if family == "LI":
        return ["STR", "Athletics"]
    if "BRA" in shapes and scores.get("FL", 0):
        return ["DEX"]
    return []


def validate_recipe(recipe: Recipe | str | Mapping[str, Any]) -> tuple[ValidationIssue, ...]:
    return resolve_recipe(recipe).validation_issues


def validate_component(component: Component, scores: Mapping[str, int] | None = None) -> list[ValidationIssue]:
    if scores is None:
        scores = scores_by_family(component.atoms)
    shapes = set(component.shapes)
    issues: list[ValidationIssue] = []

    for shape in shapes:
        if shape == "MIX":
            continue
        if shape not in FORM_ORDER:
            issues.append(ValidationIssue("error", "unknown_form", f"Unknown form {shape}."))

    if "LIN" in shapes and not (scores.get("FL") or any(scores.get(family) for family in LIN_TRANSPORTABLE_FAMILIES)):
        issues.append(
            ValidationIssue(
                "warning",
                "lin_without_transport",
                "LIN should contain FL or a family that can be transported by liquid/gas.",
            )
        )

    if "BRA" in shapes and not any(scores.get(family) for family in BRA_SUPPORT_FAMILIES):
        issues.append(
            ValidationIssue(
                "warning",
                "bra_without_support",
                "BRA should contain FL, LI, MA, or CO.",
            )
        )

    if "CYC" in shapes and not (scores.get("ST") or any(scores.get(family) for family in CYC_STORABLE_FAMILIES)):
        issues.append(
            ValidationIssue(
                "warning",
                "cyc_without_storage",
                "CYC should contain ST or a property to store.",
            )
        )

    if "RAD" in shapes:
        has_active = any(scores.get(family, 0) >= 2 for family in ACTIVE_RAD_FAMILIES)
        has_reactive_energy = bool(scores.get("RE", 0) >= 2 and any(scores.get(family) for family in DAMAGE_FAMILIES))
        has_projected_vitality = bool(scores.get("VI", 0) and (scores.get("AR", 0) or "COM" in shapes))
        if not (has_active or has_reactive_energy or has_projected_vitality):
            issues.append(
                ValidationIssue(
                    "warning",
                    "rad_without_active_release",
                    "RAD should contain an active family with score 2+, or RE with energy.",
                )
            )

    if "POL" in shapes and not any(scores.get(family) for family in ("MA", "LI", "VI")):
        issues.append(
            ValidationIssue(
                "warning",
                "pol_without_chain",
                "POL should contain MA, LI, or VI.",
            )
        )

    if "SOL" in shapes and not (scores.get("MA") or scores.get("AR")):
        issues.append(
            ValidationIssue(
                "warning",
                "sol_without_solid",
                "SOL should contain MA or AR with a solid-force function.",
            )
        )

    if "COM" in shapes and not any(scores.get(family) for family in COM_FAMILIES):
        issues.append(
            ValidationIssue(
                "warning",
                "com_without_interaction",
                "COM should contain VI, VE, AR, or OM.",
            )
        )

    return issues


def support_bonus(atoms: Iterable[Atom], family: str) -> int:
    return scores_by_family(atoms).get(family, 0)


def burn_resistance_score(recipe: Recipe | ResolvedRecipe | str | Mapping[str, Any]) -> int:
    resolved = recipe if isinstance(recipe, ResolvedRecipe) else resolve_recipe(recipe)
    return resolved.score("ST")


def burn_trigger_min_fire_damage(recipe: Recipe | ResolvedRecipe | str | Mapping[str, Any]) -> int:
    return burn_resistance_score(recipe)


def burn_consumes_material(recipe: Recipe | ResolvedRecipe | str | Mapping[str, Any]) -> bool:
    resolved = recipe if isinstance(recipe, ResolvedRecipe) else resolve_recipe(recipe)
    return resolved.score("RE") > burn_resistance_score(resolved)


def allowed_support_families(effect_kind: str, carrier_family: str) -> tuple[str, ...]:
    rule = SUPPORT_RULES.get(effect_kind)
    if not rule or carrier_family not in rule["carrier"]:
        return ()
    return tuple(family for family in FAMILY_ORDER if family in rule["support"])


def format_atom(atom: Atom, *, include_role: bool = False) -> str:
    role = f":{atom.role}" if include_role and atom.role else ""
    return f"{atom.family}.{atom.power}{atom.quantity}{role}"


def format_component(component: Component, *, include_roles: bool = False) -> str:
    atoms = " ".join(format_atom(atom, include_role=include_roles) for atom in normalize_atoms(component.atoms))
    prefix = "" if component.proportion == 1 else f"p{component.proportion} "
    shape = "/".join(component.shapes)
    return f"{prefix}{shape} {atoms}".strip()


def format_recipe(recipe: Recipe | ResolvedRecipe | str, *, include_roles: bool = False) -> str:
    if isinstance(recipe, str):
        recipe = parse_recipe(recipe)
    if isinstance(recipe, ResolvedRecipe):
        return " / ".join(
            format_component(
                Component(component.component.shapes, component.atoms, component.component.proportion),
                include_roles=include_roles,
            )
            for component in recipe.components
        )
    return " / ".join(format_component(component, include_roles=include_roles) for component in recipe.components)


def dice_for_atoms(atoms: Iterable[Atom]) -> str:
    normalized = list(normalize_atoms(atoms))
    if not normalized:
        return "0"
    return "+".join(format_dice(atom) for atom in normalized)


def dice_for_family(atoms: Iterable[Atom], family: str) -> str:
    return dice_for_atoms(atom for atom in atoms if atom.family == family)


def format_dice(atom: Atom) -> str:
    return f"{atom.quantity}d{atom.die}"


def exact_fingerprint(recipe: Recipe | ResolvedRecipe | str | Mapping[str, Any]) -> tuple[Any, ...]:
    if not isinstance(recipe, ResolvedRecipe):
        resolved = resolve_recipe(recipe)
    else:
        resolved = recipe
    return tuple(
        (
            component.component.proportion,
            component.component.shapes,
            tuple((atom.family, atom.power, atom.quantity, atom.role) for atom in component.atoms),
        )
        for component in resolved.components
    )


def mechanical_fingerprint(recipe: Recipe | ResolvedRecipe | str | Mapping[str, Any]) -> tuple[Any, ...]:
    resolved = recipe if isinstance(recipe, ResolvedRecipe) else resolve_recipe(recipe)
    thresholds = tuple(
        (threshold.family, threshold.band, threshold.consequence)
        for threshold in resolved.thresholds
    )
    effects = tuple(
        (
            effect.kind,
            effect.family,
            effect.dnd_type,
            effect.dice,
            effect.support_bonus,
            effect.suggested_saves,
        )
        for effect in resolved.active_effects
    )
    shapes = tuple(component.component.shapes for component in resolved.components)
    return shapes, thresholds, effects


def collision_kind(left: Recipe | str, right: Recipe | str) -> str:
    if exact_fingerprint(left) == exact_fingerprint(right):
        return "exact"
    if mechanical_fingerprint(left) == mechanical_fingerprint(right):
        return "mechanical"
    return "distinct"


def describe_recipe(recipe: Recipe | ResolvedRecipe | str | Mapping[str, Any]) -> str:
    resolved = recipe if isinstance(recipe, ResolvedRecipe) else resolve_recipe(recipe)
    lines = [
        f"recipe: {format_recipe(resolved)}",
        f"scores: {resolved.scores}",
        f"dominant: {resolved.dominant_family or 'none'}",
        f"types: {', '.join(resolved.dnd_types()) or 'none'}",
    ]
    if resolved.opposition_log:
        lines.append("oppositions:")
        lines.extend(f"  {line}" for line in resolved.opposition_log)
    if resolved.thresholds:
        lines.append("thresholds:")
        for threshold in resolved.thresholds:
            lines.append(
                f"  {threshold.family} {threshold.score} [{threshold.band}] "
                f"DD{threshold.material_dc}: {threshold.consequence}"
            )
    if resolved.active_effects:
        lines.append("effects:")
        for effect in resolved.active_effects:
            bonus = f" support_score={effect.support_bonus}" if effect.support_bonus else ""
            support = f" support={','.join(effect.support_families)}" if effect.support_families else ""
            saves = f" saves={','.join(effect.suggested_saves)}" if effect.suggested_saves else ""
            note = f" ({effect.note})" if effect.note else ""
            lines.append(
                f"  {effect.kind} {effect.dice} {effect.dnd_type or effect.family} "
                f"DD{effect.material_dc}{support}{saves}{note}"
                f"{bonus}"
            )
    if resolved.validation_issues:
        lines.append("validation:")
        for issue in resolved.validation_issues:
            lines.append(f"  {issue.severity}:{issue.code}: {issue.message}")
    return "\n".join(lines)


def _component_can_deal_damage(shapes: set[str], family: str, scores: Mapping[str, int]) -> bool:
    if family in {"FE", "FR", "EL", "ON", "AR", "OM"}:
        return "RAD" in shapes or "COM" in shapes
    if family == "CO":
        return bool(shapes & {"LIN", "BRA", "RAD", "COM"})
    if family == "VE":
        return bool(shapes & {"LIN", "BRA", "COM", "RAD"})
    return family in DAMAGE_FAMILIES and scores.get(family, 0) >= 2


def _component_can_heal(shapes: set[str]) -> bool:
    return bool(shapes & {"LIN", "COM", "RAD"})


def _structure_family(shapes: set[str], scores: Mapping[str, int]) -> str | None:
    if not (shapes & {"SOL", "POL", "BRA"}):
        return None
    if scores.get("MA", 0):
        return "MA"
    if "SOL" in shapes and scores.get("AR", 0):
        return "AR"
    return None


def _support_families_for(effect_kind: str, carrier_family: str, scores: Mapping[str, int]) -> list[str]:
    allowed = allowed_support_families(effect_kind, carrier_family)
    return [family for family in allowed if scores.get(family, 0) > 0 and family != carrier_family]


def _damage_note(shapes: set[str], family: str, scores: Mapping[str, int]) -> str:
    if family == "FE" and scores.get("RE", 0):
        return "RE may justify ignition or durable combustion"
    if family == "CO" and "BRA" in shapes:
        return "adhesive corrosive gel"
    if family == "VE" and "LIN" in shapes:
        return "inhaled or diffused poison"
    return ""


def _prepare_recipe_text(text: str) -> str:
    cleaned = _clean_recipe_text(text)
    cleaned = re.sub(r"\bMIXp(\d+)\b", r"MIX / p\1", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(rf"(?<=\d)p(\d+)\s+({FORM_RE})\b", r" / p\1 \2", cleaned, flags=re.IGNORECASE)
    return _clean_recipe_text(cleaned)


def _clean_recipe_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def _atoms_for_residual_score(family: str, original_atoms: Iterable[Atom], residual_score: int) -> list[Atom]:
    if residual_score <= 0:
        return []
    original_list = list(original_atoms)
    max_rank = max((atom.rank for atom in original_list), default=5)
    atoms: list[Atom] = []
    remaining = residual_score
    for rank in range(max_rank, 0, -1):
        quantity, remaining = divmod(remaining, rank)
        if quantity:
            atoms.append(Atom(family, POWER_BY_RANK[rank], quantity))
    return atoms

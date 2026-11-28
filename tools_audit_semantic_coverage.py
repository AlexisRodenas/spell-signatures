from __future__ import annotations

import csv
import pathlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Callable

import pandas as pd

import spell_logic_graph as logic
import spell_external_logic as external_logic


CSV_PATH = pathlib.Path("spells_with_descriptions.csv")
if not CSV_PATH.exists():
    CSV_PATH = pathlib.Path("data/spells_srd.csv")  # free SRD 5.1 spells
REPORT_PATH = pathlib.Path("external_data/spell_semantic_coverage_report.csv")
BY_SPELL_PATH = pathlib.Path("external_data/spell_semantic_coverage_by_spell.csv")
SUMMARY_PATH = pathlib.Path("external_data/spell_semantic_coverage_summary.txt")


def clean(value: Any) -> str:
    text = str(value if value is not None else "").strip()
    if text.casefold() in {"", "none", "nan", "null", "n/a", "-"}:
        return ""
    return re.sub(r"\s+", " ", text)


def norm(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", clean(value).casefold()).strip()


def text_before_scaling(spell: dict[str, Any]) -> str:
    text = clean(spell.get("description", ""))
    text = logic._normalise_text_dice(text)
    return re.split(r"\bAt Higher Levels\b", text, maxsplit=1, flags=re.IGNORECASE)[0]


def graph_items(graph: logic.SpellLogicGraph) -> list[tuple[str, str, str]]:
    return [
        (vein.role.casefold(), organ.kind.casefold(), clean(organ.value).casefold())
        for vein in graph.veins
        for organ in vein.organs
    ]


def graph_blob(graph: logic.SpellLogicGraph) -> str:
    parts: list[str] = []
    for vein in graph.veins:
        parts.append(vein.role)
        parts.append(vein.id)
        for organ in vein.organs:
            parts.append(organ.kind)
            parts.append(str(organ.value))
    for artery in graph.arteries:
        parts.extend([artery.source, artery.operator, artery.target])
    return " ".join(parts).casefold()


def has_kind(graph: logic.SpellLogicGraph, *kinds: str) -> bool:
    wanted = {kind.casefold() for kind in kinds}
    return any(kind in wanted for _role, kind, _value in graph_items(graph))


def has_role(graph: logic.SpellLogicGraph, *roles: str) -> bool:
    wanted = {role.casefold() for role in roles}
    return any(vein.role.casefold() in wanted for vein in graph.veins)


def has_value(graph: logic.SpellLogicGraph, *values: str) -> bool:
    wanted = {value.casefold() for value in values}
    return any(value in wanted for _role, _kind, value in graph_items(graph))


def value_contains(graph: logic.SpellLogicGraph, *needles: str) -> bool:
    needles_low = [needle.casefold() for needle in needles if needle]
    return any(
        any(needle in value for needle in needles_low)
        for _role, _kind, value in graph_items(graph)
    )


def has_number_ft(graph: logic.SpellLogicGraph, number: str) -> bool:
    wanted = f"{number}ft".casefold()
    return any(value == wanted or wanted in value for _role, _kind, value in graph_items(graph))


def extract_ft_numbers(text: str) -> list[str]:
    found: list[str] = []
    for match in re.finditer(r"\b(\d[\d,]*)\s*(?:feet|foot|ft)\b|\b(\d[\d,]*)[- ]foot\b", text, re.IGNORECASE):
        number = (match.group(1) or match.group(2) or "").replace(",", "")
        if number and number not in found:
            found.append(number)
    return found


@dataclass(frozen=True)
class ExpectedRule:
    category: str
    severity: str
    pattern: str
    present: Callable[[logic.SpellLogicGraph, dict[str, Any], str], bool]
    detail: str
    flags: int = re.IGNORECASE

    def expected(self, text: str) -> bool:
        return bool(re.search(self.pattern, text, self.flags))


def present_any(*tokens: str) -> Callable[[logic.SpellLogicGraph, dict[str, Any], str], bool]:
    return lambda graph, _spell, _text: value_contains(graph, *tokens)


def present_kind_or_token(kinds: tuple[str, ...], tokens: tuple[str, ...]) -> Callable[[logic.SpellLogicGraph, dict[str, Any], str], bool]:
    return lambda graph, _spell, _text: has_kind(graph, *kinds) or value_contains(graph, *tokens)


def present_target_constraint(*tokens: str) -> Callable[[logic.SpellLogicGraph, dict[str, Any], str], bool]:
    return lambda graph, _spell, _text: any(
        role in {"target", "target_area"} and any(token.casefold() in value for token in tokens)
        for role, _kind, value in graph_items(graph)
    )


def present_distance_numbers(graph: logic.SpellLogicGraph, _spell: dict[str, Any], text: str) -> bool:
    movement_text = " ".join(
        match.group(0)
        for match in re.finditer(
            r"[^.]{0,80}\b(?:speed|move|moves|movement|push|pushed|pull|pulled|closer)\b[^.]{0,100}",
            text,
            re.IGNORECASE,
        )
    )
    numbers = extract_ft_numbers(movement_text)
    if not numbers:
        return True
    # If at least one distance in the relevant sentence is present, the spell is
    # not totally blind to distances. A separate visual pass can optimize which
    # distances deserve target vs effect placement.
    return any(has_number_ft(graph, number) for number in numbers)


def present_damage_type_choice(graph: logic.SpellLogicGraph, _spell: dict[str, Any], _text: str) -> bool:
    return has_role(graph, "choice") and any(
        kind in {"type", "type_mode"} for _role, kind, _value in graph_items(graph)
    )


def present_damage_override(graph: logic.SpellLogicGraph, _spell: dict[str, Any], _text: str) -> bool:
    if has_kind(graph, "damage_rule", "damage_mod", "damage_min") or value_contains(graph, "d=0", "d-", "d+", "no:res", "removemagicmissile"):
        return True
    by_id = {vein.id: vein for vein in graph.veins}
    return any(
        vein.role == "damage"
        and vein.parent_id
        and (
            (by_id.get(vein.parent_id) and by_id[vein.parent_id].role in {"trigger", "save", "condition", "status"})
            or any(artery.source == vein.parent_id and artery.target == vein.id for artery in graph.arteries)
        )
        for vein in graph.veins
    )


EXPECTED_RULES: tuple[ExpectedRule, ...] = (
    ExpectedRule(
        "target_visibility",
        "HIGH",
        r"\b(?:you|caster)\s+can\s+see\b|\bthat\s+you\s+can\s+see\b|\bwithin\s+(?:line\s+of\s+)?sight\b",
        present_kind_or_token(("vision", "sight", "sense"), ("vision", "vis", "sight", "see")),
        "La cible/zone depend de la vision ou ligne de vue.",
    ),
    ExpectedRule(
        "target_hearing",
        "HIGH",
        r"\bcan\s+hear\s+you\b|\bthat\s+can\s+hear\b|\bif\s+.*\bhear\b",
        present_kind_or_token(("hear", "sense"), ("hear", "sound")),
        "La cible doit entendre.",
    ),
    ExpectedRule(
        "target_willing",
        "HIGH",
        r"\bwilling\s+creatures?\b|\bwilling\s+target\b",
        present_target_constraint("wil"),
        "La cible doit etre volontaire.",
    ),
    ExpectedRule(
        "target_unwilling",
        "MED",
        r"\bunwilling\s+creatures?\b|\bunwilling\s+target\b",
        present_target_constraint("unw", "invwil"),
        "La cible est explicitement non volontaire.",
    ),
    ExpectedRule(
        "target_friend_or_charmed",
        "HIGH",
        r"\bfriendly\s+to\s+you\b|\bcharmed\s+by\s+you\b",
        present_kind_or_token(("target", "condition"), ("friend", "friendly", "chm", "charm")),
        "La cible exige friendly/charmed.",
    ),
    ExpectedRule(
        "target_not_worn_carried",
        "HIGH",
        r"\bnot\s+(?:being\s+)?worn\s+or\s+carried\b|\bisn't\s+being\s+worn\s+or\s+carried\b",
        lambda _graph, _spell, _text: bool(
            external_logic.TARGET_DEFAULTS.get("exclude_worn_or_carried_objects")
        ),
        "Objet cible non porte/non transporte.",
    ),
    ExpectedRule(
        "target_nonmagical",
        "MED",
        r"\bnonmagical\b(?!\s+means\b)",
        present_kind_or_token(("constraint",), ("nomag", "nonmagic", "nonmag", "mundane")),
        "Cible/objet non magique.",
    ),
    ExpectedRule(
        "target_size_limit",
        "HIGH",
        r"\b(?:tiny|small|medium|large|huge|gargantuan)\s+or\s+smaller\b|\bsize\s+(?:large|huge|medium)\b",
        present_kind_or_token(("size",), ("sz", "tiny", "small", "medium", "large", "huge", "garg")),
        "Limite de taille de cible.",
    ),
    ExpectedRule(
        "advantage",
        "HIGH",
        r"\badvantage\b",
        present_kind_or_token(("advantage", "roll_mod"), ("adv",)),
        "Avantage sur un jet.",
    ),
    ExpectedRule(
        "disadvantage",
        "HIGH",
        r"\bdisadvantage\b",
        present_kind_or_token(("disadvantage", "roll_mod"), ("dis", "dsv")),
        "Desavantage sur un jet.",
    ),
    ExpectedRule(
        "resistance",
        "HIGH",
        r"\bresistance\s+to\b|\bresistant\s+to\b|\bhas\s+resistance\b",
        present_kind_or_token(("resistance",), ("resist", "res:")),
        "Resistance a un type de degats.",
    ),
    ExpectedRule(
        "immunity",
        "HIGH",
        r"\bimmune\s+to\b|\bimmunity\s+to\b",
        present_kind_or_token(("immunity", "exception"), ("immune", "imm:", "immchm")),
        "Immunite a un type de degats/condition.",
    ),
    ExpectedRule(
        "vulnerability",
        "MED",
        r"\bvulnerability\s+to\b|\bvulnerable\s+to\b",
        present_kind_or_token(("vulnerability",), ("vuln", "vul:")),
        "Vulnerabilite.",
    ),
    ExpectedRule(
        "speed_or_movement",
        "HIGH",
        r"\bspeed\b|\bwalking\s+speed\b|\bflying\s+speed\b|\bswimming\s+speed\b|\bclimbing\s+speed\b|\bburrowing\s+speed\b|\bmove(?:s|ment)?\b|\bpushed?\b|\bpulled?\b",
        present_kind_or_token(("speed", "move", "movement", "terrain"), ("mv", "speed", "fly", "swim", "climb", "push", "pull", "force", "dt")),
        "Mouvement, vitesse, push/pull.",
    ),
    ExpectedRule(
        "movement_distance",
        "MED",
        r"\b(?:speed|move|push|pull|pushed|pulled|closer)\b[^.]{0,90}\b\d[\d,]*\s*(?:feet|foot|ft)\b",
        present_distance_numbers,
        "Distance de mouvement/vitesse.",
    ),
    ExpectedRule(
        "difficult_terrain",
        "HIGH",
        r"\bdifficult\s+terrain\b",
        present_kind_or_token(("terrain",), ("difficult", "diffter", "dt")),
        "Terrain difficile.",
    ),
    ExpectedRule(
        "light_radius",
        "MED",
        r"\bbright\s+light\b|\bdim\s+light\b|\bsheds?\s+light\b",
        present_kind_or_token(("light",), ("bright", "dim", "light")),
        "Lumiere et rayon lumineux.",
    ),
    ExpectedRule(
        "sense_special",
        "HIGH",
        r"\bdarkvision\b|\bblindsight\b|\btruesight\b|\btremorsense\b|\bsee\s+invisible\b|\bsee\s+invisibility\b",
        present_kind_or_token(("sense",), ("darkvision", "blindsight", "truesight", "tremorsense", "seeinv")),
        "Sens special.",
    ),
    ExpectedRule(
        "obscurement",
        "HIGH",
        r"\bheavily\s+obscured\b|\blightly\s+obscured\b|\bobscures?\b",
        present_kind_or_token(("obscure", "vision"), ("obsc", "heavily", "lightly")),
        "Obscurcissement/vision bloquee.",
    ),
    ExpectedRule(
        "cover_or_barrier",
        "HIGH",
        r"\bcover\b|\bbarrier\b|\bwall\b|\bblocked\b|\bblocks\b|\bpass\s+through\b",
        present_kind_or_token(("cover", "barrier", "wall", "shape"), ("cover", "bar", "wall", "block")),
        "Couverture/barriere/passage bloque.",
    ),
    ExpectedRule(
        "silence_sound",
        "HIGH",
        r"\bsilence\b|\bsilent\b|\bno\s+sound\b|\bdeafened\b",
        present_kind_or_token(("sound", "condition"), ("silence", "sound", "dfn")),
        "Son/silence/deafened.",
    ),
    ExpectedRule(
        "ignite_or_burn",
        "HIGH",
        r"\bignite(?:s|d)?\b|\bflammable\b|\bcatches?\s+fire\b|\bburns?\b|\bburned\b",
        present_kind_or_token(("ignite", "burn", "machimi"), ("ignite", "burn", "fire", "fe.", "re.")),
        "Inflammation/combustion.",
    ),
    ExpectedRule(
        "extinguish",
        "MED",
        r"\bextinguish(?:es|ed)?\b|\bput\s+out\s+fire\b",
        present_kind_or_token(("extinguish",), ("extinguish", "snuff")),
        "Extinction du feu.",
    ),
    ExpectedRule(
        "creation_material",
        "HIGH",
        r"\bcreate(?:s|d)?\b|\bconjure(?:s|d)?\b|\bsummon(?:s|ed)?\b|\bmanifest(?:s|ed)?\b|"
        r"\bappears?\b|\bforms?\b|\bcause\s+[^.]{0,80}\bto\s+form\b|\bblows?\s+around\b",
        lambda graph, _spell, _text: has_role(graph, "molecule", "summon", "shape") or has_kind(graph, "machimi", "material", "shape", "entity", "create") or value_contains(graph, "cr", "sm", "wall", "cloud", "fog", "web"),
        "Creation/conjuration/matiere visible.",
    ),
    ExpectedRule(
        "created_object_stats",
        "HIGH",
        r"\bAC\s+\d+\b|\barmor\s+class\b|\bstat\s+block\b|\bstatistics\b|"
        r"\b(?:has|with)\s+\d+\s+hit\s+points?\b|\bhit\s+points?\s+(?:of|equal\s+to)\s+\d+\b",
        present_kind_or_token(("armor", "life", "life_trigger", "target_constraint", "stat"), ("ac", "life", "stat")),
        "Stats d'objet/creature creee.",
    ),
    ExpectedRule(
        "teleport_or_plane",
        "HIGH",
        r"\bteleport\b|\btransported?\b|\bplane\s+of\s+existence\b|\bportal\b|\bdemiplane\b|\bbanish(?:ed|es)?\b",
        present_kind_or_token(("teleport", "plane", "destination"), ("tp", "plane", "portal", "banish")),
        "Teleportation/plan/destination.",
    ),
    ExpectedRule(
        "communication_language",
        "HIGH",
        r"\bspeak\b|\bunderstand\b|\bread\b|\btelepathic(?:ally)?\b|\bmessage\b|\bcommunicate\b|"
        r"\b(?:spoken|written|common|one|any)\s+language\b|\blanguage\s+you\s+know\b",
        present_kind_or_token(
            ("lang", "language_rule", "communication", "communication_rule", "telepathy", "target_constraint", "action_rule", "exception"),
            ("lang", "speak", "read", "under", "tele", "message", "communic", "no_under"),
        ),
        "Langage/lecture/telepathie/message.",
    ),
    ExpectedRule(
        "command_control",
        "MED",
        r"\bobey\b|\bcommand\b|\bcontrol\b|\bverbal\s+command\b|\bmentally\s+command\b",
        present_kind_or_token(("command", "control"), ("cmd", "control", "obey")),
        "Commandement/controle continu.",
    ),
    ExpectedRule(
        "repeat_or_trigger",
        "HIGH",
        r"\bat\s+the\s+(?:start|end)\s+of\b|\beach\s+of\s+its\s+turns\b|\bon\s+each\s+of\s+your\s+turns\b|\bwhenever\b|\bthe\s+first\s+time\b",
        present_kind_or_token(("trigger", "repeat", "duration", "roll_rule"), ("trg", "6time", "act", "repeat", "rollx")),
        "Boucle/trigger temporel.",
    ),
    ExpectedRule(
        "end_condition",
        "MED",
        r"\bspell\s+ends?\s+if\b|\bends?\s+early\b|\buntil\s+you\b|\buntil\s+the\s+target\b|\buntil\s+.*destroyed\b",
        present_kind_or_token(("end", "trigger"), ("end", "stop", "destroy", "break")),
        "Condition d'arret du sort.",
    ),
    ExpectedRule(
        "unaffected_or_no_effect",
        "HIGH",
        r"\baren'?t affected\b|\bisn'?t affected\b|\bunaffected\b|\bhas no effect on\b|\bno effect on\b|\bspell has no effect\b",
        present_kind_or_token(("exception",), ("nofx", "unaffected", "removeundcst")),
        "Exception: cible/type non affecte ou sort sans effet.",
    ),
    ExpectedRule(
        "action_economy",
        "HIGH",
        r"\bbonus action\b|\breaction\b|\buse (?:your|its|an|a) action\b|\bas (?:a|an) action\b|\bmust use (?:its|their|your)?\s*(?:action|movement|reaction)\b",
        present_kind_or_token(("action", "action_rule"), ("act", "ba", "rea", "must")),
        "Action/bonus action/reaction necessaire ou interdite.",
    ),
    ExpectedRule(
        "reaction_denied",
        "HIGH",
        r"\bcan'?t take reactions?\b|\bcannot take reactions?\b",
        present_kind_or_token(("action_rule",), ("no:rea", "norea")),
        "Reaction interdite.",
    ),
    ExpectedRule(
        "restricted_actions",
        "HIGH",
        r"\bcan'?t cast spells?\b|\bcannot cast spells?\b|\bcan'?t speak\b|\bcannot speak\b|\bcan'?t move\b|\bcannot move\b",
        present_kind_or_token(("action_rule",), ("no:cst", "no:speak", "no:mv")),
        "Actions interdites: parler, lancer, bouger.",
    ),
    ExpectedRule(
        "no_need_or_breath",
        "MED",
        r"\bdoesn'?t need food\b|\bdoesn'?t need .*air\b|\bdoesn'?t need to breathe\b|\bbreathe underwater\b|\bcan breathe water\b|\bdoesn'?t age\b",
        present_kind_or_token(("need_rule",), ("no:food", "no:air", "breathe:water", "no:age")),
        "Besoin physiologique annule ou respiration speciale.",
    ),
    ExpectedRule(
        "special_save_resolution",
        "HIGH",
        r"\bdoesn'?t make a saving throw\b|\bwithout a saving throw\b|\bcan willingly fail\b|\bif either save succeeds\b|\bif both saves fail\b",
        present_kind_or_token(("save_rule",), ("nosv", "wilfailsv", "anys:nofx", "allf")),
        "Resolution speciale de sauvegarde.",
    ),
    ExpectedRule(
        "critical_or_auto_roll",
        "MED",
        r"\bcritical hit if\b|\bnumber on the d20 is\s+\d+\s+or higher\b|\bautomatically miss(?:es)?\b|\bautomatically hit(?:s)?\b|\bautomatically succeeds?\b|\bautomatically fails?\b",
        present_kind_or_token(("crit", "auto"), ("crit", "autos", "autof")),
        "Critique special ou succes/echec automatique.",
    ),
    ExpectedRule(
        "maximum_amount",
        "MED",
        r"\bmaximum damage\b|\bdeals maximum damage\b|\bmaximum number of hit points\b|\bmaximum hit points possible\b",
        present_kind_or_token(("amount_rule",), ("maxd", "maxheal")),
        "Maximum de degats ou de soin.",
    ),
    ExpectedRule(
        "linked_damage_heal",
        "HIGH",
        r"\bsame damage is dealt\b|\bsame amount of damage\b|\bsame number of hit points\b|\bsame amount of hit points\b",
        present_kind_or_token(("link",), ("link:d", "link:life")),
        "Lien de degats ou de soin entre cibles.",
    ),
    ExpectedRule(
        "reroll_rule",
        "MED",
        r"\breroll\b|\bforcing a reroll\b|\bforce the reroll\b",
        present_kind_or_token(("roll_rule", "choice_rule"), ("reroll", "ch:reroll")),
        "Regle de relance.",
    ),
    ExpectedRule(
        "form_state_transfer",
        "HIGH",
        r"\bexcess damage carries over\b|\bassumes? the hit points of\b|\bhit points of its new form\b|\bstatistics are replaced\b|\bgame statistics\b[^.]{0,80}\breplaced\b|\bretains? .*mental ability scores\b",
        present_kind_or_token(("damage_rule", "hp_rule", "stat_rule"), ("excessd", "life=form", "stat=form", "ret:mental")),
        "Transfert d'etat/statistiques dans une transformation.",
    ),
    ExpectedRule(
        "weapon_or_proficiency_rule",
        "MED",
        r"\bweapon is magic\b|\bweapon counts as magical\b|\bnatural weapon is magic\b|\bproficient with\b|\bproficiency with\b",
        present_kind_or_token(("weapon_rule", "prof_rule"), ("wpn:magic", "prof")),
        "Arme magique ou proficiency accordee.",
    ),
    ExpectedRule(
        "temporary_or_max_life",
        "HIGH",
        r"\btemporary hit points?\b|\bhit point maximum\b",
        present_kind_or_token(("temp_hp", "temp_life", "max_life"), ("tlife", "maxlife")),
        "Vie temporaire ou modification du maximum de vie.",
    ),
    ExpectedRule(
        "healing_denied",
        "HIGH",
        r"\bcan'?t regain hit points?\b|\bcannot regain hit points?\b",
        present_kind_or_token(("heal_rule",), ("no:heal",)),
        "Regain de vie interdit.",
    ),
    ExpectedRule(
        "damage_override",
        "HIGH",
        r"\btakes? no damage\b|\breduc(?:e|es|ed|ing) (?:the )?damage\b|\bextra \d+d\d+ [^.]{0,30}damage\b|\b\d+d\d+ less damage\b|\bignore(?:s|d)? (?:the target'?s )?resistance\b",
        present_damage_override,
        "Annulation, reduction, ajout ou contournement de resistance aux degats.",
    ),
    ExpectedRule(
        "roll_replacement_or_extra",
        "HIGH",
        r"\breplace (?:the number )?(?:you|it|the target) roll|\broll an? additional d\d+\b|\broll twice\b|\broll (?:can'?t|cannot) be (?:lower|less) than\b",
        present_kind_or_token(("roll_rule",), ("roll=", "roll+", "rollx", "roll>=")),
        "Jet remplace, ajoute, repete ou borne.",
    ),
    ExpectedRule(
        "access_or_target_prohibition",
        "HIGH",
        r"\bcan'?t be targeted\b|\bcannot be targeted\b|\bcan'?t enter\b|\bcannot enter\b|\bcan'?t pass through\b|\bcannot pass through\b|\bdoesn'?t provoke opportunity attacks?\b",
        present_kind_or_token(("access_rule",), ("no:tgt", "no:enter", "no:pass", "no:oa")),
        "Ciblage, entree, passage ou attaque d'opportunite interdit.",
    ),
    ExpectedRule(
        "revealed_information",
        "HIGH",
        r"\byou (?:learn|know|sense|determine|identify|become aware)\b|\breveals? to you\b",
        present_kind_or_token(("knowledge",), ("know",)),
        "Information apprise, detectee ou identifiee.",
    ),
    ExpectedRule(
        "size_weight_or_equipment",
        "HIGH",
        r"\bsize (?:doubles|is halved|increases|decreases)\b|\bweight (?:is multiplied|is divided|is reduced)\b|\bequipment[^.]{0,80}\bmelds?\b|\bcan'?t activate,? wield,? or otherwise benefit\b",
        present_kind_or_token(("size_rule", "weight_rule", "equipment_rule"), ("size+", "size-", "size x", "size/", "weight", "equip")),
        "Taille, poids ou equipement modifies.",
    ),
    ExpectedRule(
        "limited_uses",
        "MED",
        r"\buse [^.]{0,60}\bup to (?:one|two|three|four|five|six|seven|eight|nine|ten|\d+) times?\b|\bonce per round\b",
        present_kind_or_token(("use_rule",), ("use<=",)),
        "Nombre d'utilisations limite.",
    ),
    ExpectedRule(
        "magic_suppression",
        "HIGH",
        r"\bspells? and (?:other )?magical effects?[^.]{0,100}\bsuppressed\b|\bmagic items?[^.]{0,80}\bsuppressed\b",
        present_kind_or_token(("magic_rule",), ("suppress:magic",)),
        "Magie ou objets magiques supprimes temporairement.",
    ),
    ExpectedRule(
        "ability_score_set",
        "HIGH",
        r"\b(?:strength|dexterity|constitution|intelligence|wisdom|charisma)(?: and (?:strength|dexterity|constitution|intelligence|wisdom|charisma))? scores? (?:becomes?|is set to) \d+\b",
        present_kind_or_token(("stat_rule",), ("str=", "dex=", "con=", "int=", "wis=", "cha=")),
        "Valeur de caracteristique imposee.",
    ),
    ExpectedRule(
        "long_repeat_interval",
        "HIGH",
        r"\b(?:at the (?:start|end) of )?every \d[\d,]* (?:rounds?|minutes?|hours?|days?|weeks?|months?|years?)\b",
        present_kind_or_token(("repeat",), ("time+cercle",)),
        "Boucle avec intervalle explicite.",
    ),
    ExpectedRule(
        "named_end_effects",
        "MED",
        r"\b(?:spell|effect) can (?:also )?be ended by\b",
        present_kind_or_token(("end",), ("end:",)),
        "Effets ou sorts nommes capables de terminer le sort.",
    ),
    ExpectedRule(
        "choice_damage_type",
        "HIGH",
        r"\bchoose\s+(?:acid|cold|fire|lightning|poison|thunder|necrotic|radiant|psychic)\b|\bchoose\s+(?:a|one)\s+damage\s+type\b|\bone\s+damage\s+type\s+of\s+your\s+choice\b",
        present_damage_type_choice,
        "Choix de type de degats.",
    ),
)


def rule_matches(rule: ExpectedRule, graph: logic.SpellLogicGraph, spell: dict[str, Any], text: str) -> dict[str, str] | None:
    if not rule.expected(text):
        return None
    if rule.present(graph, spell, text):
        return None
    name = clean(spell.get("spell_name") or spell.get("name"))
    return {
        "severity": rule.severity,
        "category": rule.category,
        "spell": name,
        "level": clean(spell.get("level")),
        "school": clean(spell.get("school")),
        "tag": clean(spell.get("tag")),
        "detail": rule.detail,
        "graph_roles": " ".join(vein.role for vein in graph.veins),
    }


def exception_clause_is_encoded(organ: logic.OrganSpec, graph: logic.SpellLogicGraph) -> bool:
    clause = clean(organ.value).casefold()
    values = " ".join(clean(value).casefold() for _role, _kind, value in graph_items(graph))
    if any(token in clause for token in ("describe by stating distance", "straight downward", "45- degree", "300 feet")):
        return "describe" in values and "pt" in values
    if "weight doesn't exceed" in clause:
        return "carry<=cap" in values
    if any(token in clause for token in ("outdoors in stormy", "control over the existing storm", "creating a new one")):
        return "out+storm" in values and "control+existing+storm" in values and "+1d10" in values
    if any(token in clause for token in ("critical hit", "5d4 force damage", "rolling damage twice")):
        return "crit" in values and "5d4" in values and "instead" in values
    if "can't see anything more than 60 feet" in clause:
        return "see+hear60ft" in values
    if any(token in clause for token in ("only affect and be affected", "other creatures on that plane")):
        return "only:ethereal" in values
    if any(token in clause for token in ("aren't on the ethereal plane can't perceive", "can't interact with you", "ability or magic", "ability to do so")):
        return "removeperceive+interact:nonethereal" in values and "magic|ability" in values
    if any(token in clause for token in ("creatures you designate", "open or close the door")):
        return "self+designatedcre:door" in values
    if any(token in clause for token in ("sensors created by divination", "inside the temple")):
        return "no:divsensor+inside" in values
    if any(token in clause for token in ("becomes hostile again", "dm rules otherwise")):
        return "time=0+hostile+unlessgm" in values
    if any(token in clause for token in ("circle affects a creature", "can't willingly enter", "nonmagical means")) or clause == "rule+:means.":
        return "remove+enter" in values and all(token in values for token in ("cel", "elm", "fey", "fnd", "und"))
    if "targets within the cylinder can't be charmed" in clause:
        return all(token in values for token in ("charm", "frighten", "possess"))
    if "doesn't have enough force to cause damage" in clause:
        return "d=0" in values
    if "gets only one of the three" in clause:
        return all(token in values for token in ("mv", "act", "ba")) and "1" in values
    if "damage can't be reduced or prevented" in clause:
        return all(token in values for token in ("remove", "reduce", "prevent"))
    if any(token in clause for token in ("spell might simply fail", "partly achieved", "villain were dead", "forward in time", "removing you from the game")):
        return "wish:gm" in values and all(token in values for token in ("fail", "partial", "consequence"))
    return False


def audit() -> list[dict[str, str]]:
    df = pd.read_csv(CSV_PATH, sep=";", engine="python", encoding="utf-8-sig")
    rows: list[dict[str, str]] = []
    for _, row in df.iterrows():
        spell = row.to_dict()
        text = text_before_scaling(spell)
        graph = logic.build_logic_graph(spell)
        for rule in EXPECTED_RULES:
            issue = rule_matches(rule, graph, spell, text)
            if issue:
                rows.append(issue)
        graph_values = {clean(value).casefold() for _role, _kind, value in graph_items(graph)}
        for organ in logic._unparsed_exception_organs(text):
            if clean(organ.value).casefold() in graph_values or exception_clause_is_encoded(organ, graph):
                continue
            rows.append({
                "severity": "HIGH",
                "category": "unparsed_exception_not_visible",
                "spell": clean(spell.get("spell_name") or spell.get("name")),
                "level": clean(spell.get("level")),
                "school": clean(spell.get("school")),
                "tag": clean(spell.get("tag")),
                "detail": f"Clause de securite absente du graphe: {clean(organ.value)}",
                "graph_roles": " ".join(vein.role for vein in graph.veins),
            })
    return rows


def write_reports(rows: list[dict[str, str]]) -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fields = ["severity", "category", "spell", "level", "school", "tag", "detail", "graph_roles"]
    with REPORT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)

    by_spell: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        by_spell[row["spell"]][row["severity"]] += 1
        by_spell[row["spell"]][row["category"]] += 1

    by_spell_rows: list[dict[str, str]] = []
    for spell, counts in sorted(
        by_spell.items(),
        key=lambda item: (-(item[1].get("HIGH", 0) * 100 + item[1].get("MED", 0)), item[0]),
    ):
        categories = [
            category for category, _count in counts.most_common()
            if category not in {"HIGH", "MED", "LOW"}
        ]
        by_spell_rows.append({
            "spell": spell,
            "high": str(counts.get("HIGH", 0)),
            "med": str(counts.get("MED", 0)),
            "categories": ",".join(categories),
        })

    with BY_SPELL_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["spell", "high", "med", "categories"], delimiter=";")
        writer.writeheader()
        writer.writerows(by_spell_rows)

    category_counts = Counter(row["category"] for row in rows)
    severity_counts = Counter(row["severity"] for row in rows)
    lines = [
        f"spells_with_issues={len(by_spell)}",
        f"issues={len(rows)}",
        "",
        "severity_counts:",
    ]
    for key in ("HIGH", "MED", "LOW"):
        if severity_counts.get(key):
            lines.append(f"{key};{severity_counts[key]}")
    lines.extend(["", "top_categories:"])
    for category, count in category_counts.most_common(40):
        lines.append(f"{category};{count}")
    lines.extend(["", "worst_spells:"])
    for row in by_spell_rows[:40]:
        lines.append(f"{row['spell']};HIGH={row['high']};MED={row['med']};{row['categories']}")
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

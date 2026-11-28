from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import re

import machimi_v2 as machimi
import signatures_wizard_V6 as renderer
from spell_symbols import SYMBOLS


OUTPUT_PATH = Path("external_data/symbol_inventory.md")


def _is_number_token(value: str) -> bool:
    return bool(re.fullmatch(r"\d+", value.strip()))


def _add(rows: dict[str, dict[str, list[str]]], category: str, meaning: str, token: str) -> None:
    value = str(token).strip()
    if not value or _is_number_token(value):
        return
    meanings = rows[category].setdefault(value, [])
    if meaning not in meanings:
        meanings.append(meaning)


def _atomic_tokens(token: str) -> list[str]:
    """Expand a registered formula and retain only its actual glyph atoms."""
    parsed = renderer._split_numeric_logic_tokens(str(token))
    if not parsed:
        return [str(token)]

    atoms: list[str] = []

    def add(kind: str, value: str) -> None:
        value = str(value)
        if kind != "number" and value and not _is_number_token(value):
            atoms.append(value)

    for item in parsed:
        kind = item[0]
        if kind == "formula_chain":
            for child_kind, child_value in item[1]:
                add(child_kind, child_value)
        elif kind == "symbol":
            add("symbol", item[1])
        elif kind == "number_unit":
            add("symbol", item[2])
        elif kind == "number_quantifier":
            add("symbol", item[2])
        elif kind == "number_quantifier_unit":
            add("symbol", item[2])
            add("symbol", item[3])
        elif kind == "symbol_unit":
            add("symbol", item[1])
            add("symbol", item[2])
        else:
            return [str(token)]
    return list(dict.fromkeys(atoms))


def inventory() -> dict[str, dict[str, list[str]]]:
    rows: dict[str, dict[str, list[str]]] = defaultdict(dict)

    for category, mapping in SYMBOLS.items():
        for meaning, token in mapping.items():
            atoms = _atomic_tokens(str(token))
            for atom in atoms:
                detail = str(meaning) if len(atoms) == 1 else f"{meaning} (compose: {token})"
                _add(rows, category, detail, atom)

    registered = {
        token
        for category in rows.values()
        for token in category
    }
    for token in renderer._COMPOUND_LOGIC_TOKENS:
        if token in renderer._SPELL_REF_SYMBOLS:
            continue
        if token not in registered:
            _add(rows, "composition", token, token)

    for form in machimi.FORM_ORDER:
        info = machimi.FORM_INFO[form]
        _add(rows, "machimi_form", f"{info['verb']} - {info['role']}", form)
    for family in machimi.FAMILY_ORDER:
        info = machimi.FAMILY_INFO[family]
        _add(rows, "machimi_family", f"{info['name']} - {info['role']}", family)
    for power in machimi.POWER_ORDER:
        info = machimi.POWER[power]
        _add(rows, "machimi_power", f"{info['label']} - d{info['die']}", power)

    type_dir = Path("Skin/type")
    if type_dir.exists():
        for path in sorted(type_dir.glob("*.png")):
            if path.stem.casefold() == "earth":
                continue
            _add(rows, "damage_type_skin", path.stem, path.stem)

    return dict(rows)


def write_inventory(rows: dict[str, dict[str, list[str]]]) -> None:
    category_counts = {
        category: len(tokens)
        for category, tokens in rows.items()
    }
    all_tokens = {
        token
        for tokens in rows.values()
        for token in tokens
    }

    lines = [
        "# Inventaire des symboles",
        "",
        "Les glyphes `Number` sont volontairement exclus. Les textes libres, noms de sorts et references `STAT:` ne sont pas des symboles atomiques et ne sont pas comptes.",
        "",
        f"- Categories : {len(rows)}",
        f"- Entrees par categorie : {sum(category_counts.values())}",
        f"- Symboles atomiques uniques : {len(all_tokens)}",
        "",
        "## Comptes par categorie",
        "",
        "| Categorie | Nombre |",
        "|---|---:|",
    ]
    for category in sorted(rows):
        lines.append(f"| `{category}` | {category_counts[category]} |")

    for category in sorted(rows):
        lines.extend([
            "",
            f"## {category} ({category_counts[category]})",
            "",
            "| Symbole | Sens / clefs |",
            "|---|---|",
        ])
        for token, meanings in sorted(rows[category].items(), key=lambda item: item[0].casefold()):
            lines.append(f"| `{token}` | {', '.join(meanings)} |")

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    rows = inventory()
    write_inventory(rows)
    print(OUTPUT_PATH)
    print(f"categories={len(rows)}")
    print(f"entries={sum(len(tokens) for tokens in rows.values())}")
    print(f"unique_symbols={len({token for tokens in rows.values() for token in tokens})}")


if __name__ == "__main__":
    main()

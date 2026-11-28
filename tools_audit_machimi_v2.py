from __future__ import annotations

import csv
from itertools import combinations
import pathlib

import machimi_v2 as mc


REPORT_PATH = pathlib.Path("external_data/machimi_v2_audit_report.csv")
SUMMARY_PATH = pathlib.Path("external_data/machimi_v2_audit_summary.txt")


def add_issue(rows: list[dict[str, str]], name: str, category: str, severity: str, detail: str) -> None:
    rows.append(
        {
            "recipe": name,
            "category": category,
            "severity": severity,
            "detail": detail,
        }
    )


def recipe_book() -> dict[str, str]:
    return {
        **{f"spell:{name}": recipe for name, recipe in mc.STANDARD_RECIPES.items()},
        **{f"material:{name}": recipe for name, recipe in mc.MATERIAL_RECIPES.items()},
    }


def audit_recipes(book: dict[str, str]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for name, recipe in book.items():
        try:
            resolved = mc.resolve_recipe(recipe)
        except Exception as exc:
            add_issue(rows, name, "parse_or_resolve_error", "error", str(exc))
            continue

        for issue in resolved.validation_issues:
            add_issue(rows, name, issue.code, issue.severity, issue.message)

        if not resolved.thresholds:
            add_issue(rows, name, "missing_threshold", "warning", "Recipe resolves to no threshold.")

        if not resolved.active_effects and resolved.dominant_family not in {"ST"}:
            add_issue(rows, name, "missing_active_effect", "info", "No active effect is inferred from this recipe.")

        for effect in resolved.active_effects:
            if effect.kind in {"damage", "burn"} and not effect.dnd_type:
                add_issue(rows, name, "damage_without_type", "warning", f"{effect.kind} {effect.family}")
            if effect.kind == "burn" and effect.dice == "0":
                add_issue(rows, name, "burn_without_dice", "warning", "Burn effect has no RE dice.")

    return rows


def audit_collisions(book: dict[str, str]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for left, right in combinations(book, 2):
        try:
            collision = mc.collision_kind(book[left], book[right])
        except Exception as exc:
            add_issue(rows, f"{left} <> {right}", "collision_check_error", "error", str(exc))
            continue
        if collision == "exact":
            add_issue(rows, f"{left} <> {right}", "exact_collision", "info", "Same normalized Machimi recipe.")
        elif collision == "mechanical":
            add_issue(rows, f"{left} <> {right}", "mechanical_collision", "info", "Different recipe, same inferred mechanics.")
    return rows


def main() -> None:
    book = recipe_book()
    rows = audit_recipes(book)
    rows.extend(audit_collisions(book))

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["recipe", "category", "severity", "detail"], delimiter=";")
        writer.writeheader()
        writer.writerows(rows)

    errors = [row for row in rows if row["severity"] == "error"]
    warnings = [row for row in rows if row["severity"] == "warning"]
    infos = [row for row in rows if row["severity"] == "info"]
    lines = [
        f"recipes={len(book)}",
        f"errors={len(errors)}",
        f"warnings={len(warnings)}",
        f"infos={len(infos)}",
    ]
    if errors or warnings:
        lines.append("")
        lines.append("problems:")
        for row in [*errors, *warnings][:80]:
            lines.append(f"{row['severity']};{row['recipe']};{row['category']};{row['detail']}")
    if infos:
        lines.append("")
        lines.append("review_infos:")
        for row in infos[:80]:
            lines.append(f"{row['recipe']};{row['category']};{row['detail']}")

    SUMMARY_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(SUMMARY_PATH)
    print(REPORT_PATH)
    print("\n".join(lines))


if __name__ == "__main__":
    main()

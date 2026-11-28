from __future__ import annotations

import pathlib

import machimi_v2 as mc


SUMMARY_PATH = pathlib.Path("external_data/machimi_v2_test_summary.txt")


def expect_equal(label: str, actual, expected) -> None:
    if actual != expected:
        raise AssertionError(f"{label}: expected {expected!r}, got {actual!r}")


def expect_scores(name: str, recipe: str, expected: dict[str, int]) -> mc.ResolvedRecipe:
    resolved = mc.resolve_recipe(recipe)
    for family, score in expected.items():
        expect_equal(f"{name} {family} score", resolved.score(family), score)
    return resolved


def recipe_line(name: str, recipe: str) -> str:
    resolved = mc.resolve_recipe(recipe)
    dice_parts = []
    for family in mc.FAMILY_ORDER:
        dice = resolved.dice_for_family(family)
        if dice != "0":
            dice_parts.append(f"{family}={dice}")
    return (
        f"{name}: {recipe}\n"
        f"  resolved: {mc.format_recipe(resolved)}\n"
        f"  scores: {resolved.scores}\n"
        f"  dice: {', '.join(dice_parts)}\n"
        f"  types: {', '.join(resolved.dnd_types()) or 'none'}\n"
        f"  dominant: {resolved.dominant_family or 'none'}\n"
        f"  thresholds: {', '.join(f'{t.family}:{t.band}:{t.consequence}' for t in resolved.thresholds)}\n"
        f"  effects: {', '.join(f'{e.kind}:{e.dice}:{e.dnd_type or e.family}' for e in resolved.active_effects) or 'none'}"
    )


def run_tests() -> list[str]:
    lines: list[str] = []

    fireball = expect_scores(
        "fireball",
        mc.STANDARD_RECIPES["fireball"],
        {"FE": 16, "RE": 6, "AR": 1},
    )
    expect_equal("fireball FE dice", fireball.dice_for_family("FE"), "8d6")
    expect_equal("fireball FE material dc", mc.material_dc(fireball.score("FE")), 15)
    expect_equal("fireball types", fireball.dnd_types(), ["fire"])
    expect_equal("fireball effect dice", fireball.active_effects[0].dice, "8d6")
    expect_equal("fireball save advice", fireball.active_effects[0].suggested_saves, ("DEX",))

    web = expect_scores(
        "web",
        mc.STANDARD_RECIPES["web"],
        {"MA": 9, "LI": 12, "RE": 2},
    )
    expect_equal("web dominant family", web.dominant_family, "LI")
    expect_equal("web LI material dc", mc.material_dc(web.score("LI")), 14)
    web_li_threshold = [t for t in web.thresholds if t.family == "LI"][0]
    expect_equal("web LI threshold", web_li_threshold.consequence, "Restrained possible")
    web_burn = [effect for effect in web.active_effects if effect.kind == "burn"][0]
    expect_equal("web burn dice", web_burn.dice, "2d4")
    expect_equal("web burns without resistance", mc.burn_consumes_material(web), True)
    resistant_web = mc.resolve_recipe("MIX / POL MA.P3 LI.F3 2RE.T1 / BRA LI.I3 / CYC ST.P1")
    expect_equal("resistant web fire threshold", mc.burn_trigger_min_fire_damage(resistant_web), 3)
    expect_equal("resistant web persists", mc.burn_consumes_material(resistant_web), False)

    grease = expect_scores(
        "grease",
        mc.STANDARD_RECIPES["grease"],
        {"FL": 6, "ST": 2},
    )
    expect_equal("grease dominant family", grease.dominant_family, "FL")

    potion = expect_scores(
        "potion of healing",
        mc.STANDARD_RECIPES["potion of healing"],
        {"VI": 2, "AR": 2, "ST": 1},
    )
    expect_equal("potion VI dice", potion.dice_for_family("VI"), "2d4")
    expect_equal("potion AR support", mc.support_bonus(potion.atoms, "AR"), 2)
    expect_equal("potion heal support", potion.active_effects[0].support_bonus, 2)

    cure = expect_scores(
        "cure wounds",
        mc.STANDARD_RECIPES["cure wounds"],
        {"VI": 3, "AR": 1},
    )
    expect_equal("cure wounds VI dice", cure.dice_for_family("VI"), "1d8")

    cloudkill = expect_scores(
        "cloudkill",
        mc.STANDARD_RECIPES["cloudkill"],
        {"FL": 12, "VE": 15, "AR": 1},
    )
    expect_equal("cloudkill VE dice", cloudkill.dice_for_family("VE"), "5d8")

    acid_arrow = expect_scores(
        "acid arrow",
        mc.STANDARD_RECIPES["acid arrow"],
        {"CO": 12, "FL": 2},
    )
    expect_equal("acid arrow shape", acid_arrow.recipe.components[0].shapes, ("LIN", "RAD"))
    expect_equal("acid arrow CO dice", acid_arrow.dice_for_family("CO"), "4d8")

    water = expect_scores(
        "water",
        mc.MATERIAL_RECIPES["water"],
        {"FL": 8, "ST": 1},
    )
    expect_equal("water form", water.recipe.components[0].shapes, ("LIN",))

    sand = expect_scores(
        "sand",
        mc.MATERIAL_RECIPES["sand"],
        {"MA": 4, "FL": 1, "ST": 1},
    )
    expect_equal("sand form", sand.recipe.components[0].shapes, ("BRA",))

    stone = expect_scores(
        "stone",
        mc.MATERIAL_RECIPES["stone"],
        {"MA": 12, "ST": 4},
    )
    expect_equal("stone form", stone.recipe.components[0].shapes, ("SOL",))

    opposed = mc.resolve_recipe("RAD FE.P6 FR.F3")
    expect_equal("FE.P6 vs FR.F3", mc.format_recipe(opposed), "RAD FE.P4")
    expect_equal("FE.P6 vs FR.F3 score", opposed.score("FE"), 12)

    degraded = mc.resolve_recipe("RAD FE.P6 FR.T1")
    expect_equal("FE.P6 vs FR.T1", mc.format_recipe(degraded), "RAD FE.F1 FE.P5")
    expect_equal("FE.P6 vs FR.T1 score", degraded.score("FE"), 17)

    cancelled = mc.resolve_recipe("RAD AR.F2 OM.T4")
    expect_equal("AR.F2 vs OM.T4", mc.format_recipe(cancelled), "RAD")
    expect_equal("AR.F2 vs OM.T4 score", cancelled.scores, {})

    proportions = mc.parse_recipe("MIX / p4 LIN FL.F4 VI.T1 / p2 LIN RE.F1 VE.T1")
    expect_equal("proportion normalization", mc.format_recipe(proportions), "p2 LIN FL.F4 VI.T1 / LIN RE.F1 VE.T1")

    json_recipe = mc.recipe_from_json(
        {
            "id": "potion_soin_standard",
            "components": [
                {
                    "proportion": 1,
                    "shape": "LIN",
                    "atoms": [
                        {"family": "VI", "power": "T", "quantity": 2, "role": "carrier"},
                        {"family": "AR", "power": "T", "quantity": 2, "role": "support"},
                    ],
                },
                {
                    "proportion": 1,
                    "shape": "CYC",
                    "atoms": [
                        {"family": "ST", "power": "T", "quantity": 1, "role": "threshold"},
                    ],
                },
            ],
        }
    )
    json_resolved = mc.resolve_recipe(json_recipe)
    expect_equal("json VI score", json_resolved.score("VI"), 2)
    expect_equal("json role retained", mc.format_recipe(json_resolved, include_roles=True), "LIN VI.T2:carrier AR.T2:support / CYC ST.T1:threshold")

    invalid = mc.validate_recipe("SOL FL.F4")
    expect_equal("invalid SOL issue", invalid[0].code, "sol_without_solid")

    exact_collision = mc.collision_kind("SOL MA.P3 AR.P2", "SOL AR.P2 MA.P3")
    expect_equal("exact collision", exact_collision, "exact")
    mechanical_collision = mc.collision_kind("CYC ST.F3", "CYC ST.P2")
    expect_equal("mechanical collision", mechanical_collision, "mechanical")
    distinct_collision = mc.collision_kind("RAD FE.F1", "RAD FR.F1")
    expect_equal("distinct collision", distinct_collision, "distinct")

    all_standard = {**mc.STANDARD_RECIPES, **mc.MATERIAL_RECIPES}
    validation_failures = {
        name: [issue.code for issue in mc.validate_recipe(recipe) if issue.severity == "warning"]
        for name, recipe in all_standard.items()
    }
    validation_failures = {name: issues for name, issues in validation_failures.items() if issues}
    expect_equal("standard recipe validation warnings", validation_failures, {})

    for name in [
        "fireball",
        "web",
        "grease",
        "potion of healing",
        "cure wounds",
        "cloudkill",
        "acid arrow",
    ]:
        lines.append(recipe_line(name, mc.STANDARD_RECIPES[name]))
    for name in ["water", "sand", "stone"]:
        lines.append(recipe_line(name, mc.MATERIAL_RECIPES[name]))

    lines.append("opposition FE.P6 vs FR.F3 -> " + mc.format_recipe(opposed))
    lines.append("opposition FE.P6 vs FR.T1 -> " + mc.format_recipe(degraded))
    lines.append("opposition AR.F2 vs OM.T4 -> " + mc.format_recipe(cancelled))
    lines.append("proportions -> " + mc.format_recipe(proportions))
    lines.append("json -> " + mc.format_recipe(json_resolved, include_roles=True))
    lines.append("collision exact -> " + exact_collision)
    lines.append("collision mechanical -> " + mechanical_collision)
    lines.append("validation SOL FL.F4 -> " + invalid[0].code)
    lines.append("\nfull fireball analysis:\n" + mc.describe_recipe(mc.STANDARD_RECIPES["fireball"]))
    lines.append("\nfull web analysis:\n" + mc.describe_recipe(mc.STANDARD_RECIPES["web"]))
    return lines


def main() -> None:
    lines = run_tests()
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text("\n\n".join(lines), encoding="utf-8")
    print(SUMMARY_PATH)
    print("machimi_v2_tests=OK")
    print("\n\n".join(lines))


if __name__ == "__main__":
    main()

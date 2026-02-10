# update_spell_types_csv.py
# -*- coding: utf-8 -*-
import os
import re
import csv
import pandas as pd

# ----------------- FICHIERS -----------------
SPELLS_IN = "spells.csv"                     # base à respecter (ordre/colonnes)
REF_CSV   = "DnD 5e Spells - Copie.csv"      # enrichissement texte (optionnel)
ATTRS_PATH = "attributes_list.csv"
OUT_PATH   = "spells_updated.csv"            # mets "spells.csv" si tu veux écraser

# ----------------- PARAMS -------------------
N_EXTRAS = 11  # type1..type11

# -------------- LECTURE ROBUSTE -------------
def read_csv_smart(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    for sep in (";", ","):
        for enc in ("utf-8-sig", "latin-1"):
            try:
                df = pd.read_csv(path, sep=sep, engine="python", encoding=enc)
                df = df.loc[:, ~df.columns.str.match(r"(?i)^unnamed")]  # vire Unnamed existants
                return df
            except Exception:
                pass
    raise RuntimeError(f"Impossible de lire {path} (séparateur/encodage)")

# -------------- TYPES AUTORISÉS -------------
def load_allowed_types():
    if os.path.exists(ATTRS_PATH):
        try:
            attrs = read_csv_smart(ATTRS_PATH)
            if "type" in attrs.columns:
                s = attrs["type"].dropna().astype(str).str.strip().str.lower().unique().tolist()
                return {t for t in s if t}
        except Exception:
            pass
    # fallback minimal
    return {
        "acid","cold","fire","lightning","thunder","poison",
        "necrotic","radiant","psychic","force",
        "bludgeoning","slashing","piercing",
        "earth"
    }

allowed_types = load_allowed_types()
EARTH_IN_ALLOWED = "earth" in allowed_types

# ----------------- RÈGLES -------------------
rules_all = [
    ("acid",       r"\b(acid(ic)?|corrosion|corrode|dissolv(e|es|ed|ing)?|caustic|melt|etch)\b"),
    ("cold",       r"\b(cold|froid|frost|ice|icy|glacial|freez(e|ing)?|chill|frostbite|hail|snow|blizzard)\b"),
    ("fire",       r"\b(fire|flame|flaming|burn|ignite|ember|blaze|inferno|heat|sear|scorch|pyre|magma|lava)\b"),
    ("lightning",  r"\b(lightning|éclair|electric|electr(ic|ify|icity)|shock|volt|arc|storm|thunderbolt)\b"),
    ("thunder",    r"\b(thunder|sonic|boom|roar|rumble|peal|drum|resonance|echo|son|musique|sound|music|chant|song|sonor|sonore)\b"),
    ("poison",     r"\b(poison|toxic|venom|venomous|toxique|toxin|noxious|poisonous gas|fumes)\b"),
    ("necrotic",   r"\b(necrotic|n[eé]cro|wither|decay|rot|blight|drain (?:life|vigor)|life drain|shadow|tenebr|obscur|darkness|grave|curse|hex|bane|undead|zombie|vampire|ghoul|animate dead)\b"),
    ("radiant",    r"\b(radiant|holy|sacred|sacr[ée]|divine|lumi[eè]re|light|sun(light)?|daylight|gleam|halo|dawn|sunbeam|sunburst|celestial|star|moonlight|angel|archangel|bless|sacred flame|hallow)\b"),
    ("psychic",    r"\b(psychic|mental|mind|telepath(y|ic)?|insan|phantasm(al)?|nightmare|dream|confusion|insanity|feeblemind|charm|charmed|charme|charmer|dominate|domination|fear|frighten(ed|ing)?)\b"),
    ("force",      r"\b(force(?!\s*of nature)|pure energy|telekinetic|repulse|impact|magic missile|eldritch blast|force cage|bigby'?s hand|wall of force)\b"),
    ("bludgeoning",r"\b(bludgeon(ing)?|club|mace|hammer|slam|impact|crush|forceful blow|maul)\b"),
    ("slashing",   r"\b(slash(ing)?|cut|slice|cleave|sword|axe|scimitar|gash|blade)\b"),
    ("piercing",   r"\b(pierce|stab|spear|arrow|bolt|jab|spike|needle|quill|dagger)\b"),
    # combos
    ("fire",     r"(flame blade|flame strike)"),
    ("slashing", r"(flame blade|shadow blade)"),
    ("cold",     r"(ice knife|cone of cold|frostbite)"),
    ("piercing", r"(ice knife)"),
    ("radiant",  r"(moonbeam|sunbeam|sunburst)"),
    # earth élargi
    ("earth",     r"(?:\b|_)(?:beast|animal|plant|plante|tree|arbre|root|racine|vine|vigne|thorn|ronce|bark|e?corce|forest|for[eê]t|jungle|wood|bois|branch|branche|leaf|feuille|moss|mousse|nature|natural|terre|earth|soil|sol|stone|pierre|rock|roche|boulder|caillou|gravel|gravier|clay|argile|sand|sable|dust|poussi[eè]re|mud|boue|loam|quak|tremor|tremblement|fissure|faille|burrow|terrier|entangle|spike growth|wall of stone|earthbind|move earth|stone shape|meld into stone|bones of the earth|terrain|ground)(?:\b|_)"),
]

RE_WATER = re.compile(r"(wall of water|water|wave|tidal|tsunami|geyser|torrent|flood|deluge|spray|mist|steam|rain|rainfall|downpour|aquatic)", re.IGNORECASE)
RE_WIND  = re.compile(r"\b(wind|gust|gale|air|breeze|cyclone|hurricane)\b", re.IGNORECASE)
# éviter 'metal' générique; garder indices d'arme
RE_METAL_WEAPON = re.compile(r"\b(steel|iron|sword|axe|blade|scythe)\b", re.IGNORECASE)

rules = [(t, re.compile(pat, re.IGNORECASE)) for (t, pat) in rules_all]

split_re = re.compile(r"\s*(?:/|,|\+|&| and | et )\s*", re.IGNORECASE)
def split_types_field(s: str) -> list[str]:
    s = str(s or "").strip()
    if not s:
        return []
    parts = [p.strip().lower() for p in split_re.split(s) if p.strip()]
    cleaned = []
    for p in parts:
        p2 = re.sub(r"\b(damage|dmg|type|de|des|du)\b", "", p).strip()
        if p2 and p2 not in cleaned:
            cleaned.append(p2)
    return cleaned

def is_none_like(s: str) -> bool:
    return str(s or "").strip().lower() in {"", "none", "null", "n/a", "-"}

# ---------- 1) LIRE EXACTEMENT spells.csv ----------
spells_df = read_csv_smart(SPELLS_IN)
original_cols = spells_df.columns.tolist()

# s’assurer que 'type' existe (au cas où)
if "type" not in spells_df.columns:
    spells_df["type"] = ""

# colonnes “texte” (pour la détection, sur la base)
text_cols = [c for c in spells_df.columns if spells_df[c].dtype == "object"]
name_col   = next((c for c in spells_df.columns if c.lower() in ("name","spell_name","spell","nom","title")), spells_df.columns[0])
school_col = next((c for c in spells_df.columns if c.strip().lower() == "school"), None)

# ---------- 2) CHARGER (OPTIONNEL) le CSV de référence pour enrichir le texte ----------
ref_text_by_name = {}
if os.path.exists(REF_CSV):
    try:
        ref_df = read_csv_smart(REF_CSV)
        # on construit un gros “blob texte” par nom (case-insensitive)
        ref_name_col = next((c for c in ref_df.columns if c.lower() in ("name","spell_name","spell","nom","title")), ref_df.columns[0])
        ref_text_cols = [c for c in ref_df.columns if ref_df[c].dtype == "object"]
        for _, r in ref_df.iterrows():
            nm = str(r.get(ref_name_col, "")).strip()
            if not nm:
                continue
            blobs = []
            for c in ref_text_cols:
                v = r.get(c, "")
                if pd.isna(v): 
                    continue
                s = str(v)
                blobs.append(s[:20000] if len(s) > 20000 else s)
            ref_text_by_name[nm.lower()] = " | ".join(blobs).lower()
    except Exception:
        pass

# ---------- 3) PRÉPARER type1..type11 (vides) ----------
extra_cols = [f"type{i}" for i in range(1, N_EXTRAS+1)]
for col in extra_cols:
    if col in spells_df.columns:
        spells_df[col] = ""  # on réinitialise (pas d'héritage de vieilles valeurs)
    else:
        spells_df[col] = ""

# ---------- 4) DÉTECTION & REMPLISSAGE ----------
priority = [
    "acid","cold","fire","lightning","thunder","poison",
    "necrotic","radiant","psychic","force",
    *(["earth"] if EARTH_IN_ALLOWED else []),
    "bludgeoning","slashing","piercing",
]

for idx, row in spells_df.iterrows():
    name = str(row.get(name_col, f"row_{idx}")).strip()
    name_low = name.lower()

    school = str(row.get(school_col, "")).strip().lower() if school_col else ""
    is_divination = (school == "divination")
    is_detect = ("detect" in name_low)

    base_type_raw = row.get("type", "")
    base_types = [t for t in split_types_field(base_type_raw) if t in allowed_types]

    # blob depuis spells.csv
    parts = []
    for c in text_cols:
        v = row.get(c, "")
        if pd.isna(v): 
            continue
        s = str(v)
        parts.append(s[:20000] if len(s) > 20000 else s)
    blob = " | ".join(parts).lower()

    # + enrichissement si dispo
    if name_low in ref_text_by_name:
        blob = (blob + " | " + ref_text_by_name[name_low]).strip(" |")

    # détection (règles principales)
    found = []
    for t, rgx in rules:
        m = rgx.search(blob)
        if not m:
            continue
        if t == "earth" and not EARTH_IN_ALLOWED:
            # earth non autorisé -> map bludgeoning
            if "bludgeoning" not in found:
                found.append("bludgeoning")
        else:
            found.append(t)

    # synonymes => physiques
    if RE_WATER.search(blob) and "bludgeoning" not in found:
        found.append("bludgeoning")
    if RE_WIND.search(blob) and "piercing" not in found:
        found.append("piercing")
    if (not is_divination) and (not is_detect) and RE_METAL_WEAPON.search(blob) and "slashing" not in found:
        found.append("slashing")

    # fusion + filtre autorisés + dédup
    merged = []
    for t in base_types + [ft for ft in found if ft in allowed_types]:
        if t not in merged:
            merged.append(t)

    # tri par priorité
    ranked = [t for t in priority if t in merged] + [t for t in merged if t not in priority]

    # Sortie :
    if is_none_like(base_type_raw):
        out_type = ranked[0] if ranked else ""
        extras_source = [t for t in ranked if t != out_type]
    else:
        out_type = base_type_raw  # EXACT du CSV
        extras_source = [t for t in ranked if t not in base_types]

    # tronque/pad à 11 extras
    extras = (extras_source + [""] * N_EXTRAS)[:N_EXTRAS]

    # applique
    spells_df.at[idx, "type"] = out_type
    for i, col in enumerate(extra_cols):
        spells_df.at[idx, col] = extras[i]

# ---------- 5) ORDONNANCEMENT COLONNES ----------
if "type" in original_cols:
    pos = original_cols.index("type")
    new_cols_order = original_cols[:pos+1] + extra_cols + original_cols[pos+1:]
else:
    new_cols_order = original_cols + extra_cols

new_cols_order = [c for c in new_cols_order if c in spells_df.columns]
spells_df = spells_df.loc[:, new_cols_order]

# ---------- 6) ÉCRITURE (compat Windows/Excel) ----------
spells_df.to_csv(
    OUT_PATH,
    sep=";",
    index=False,
    encoding="utf-8-sig",
    lineterminator="\r\n",
    quoting=csv.QUOTE_MINIMAL,
)
print(f"✅ Fichier écrit : {OUT_PATH}  (lignes: {len(spells_df)})")
print("   Colonnes:", ", ".join(spells_df.columns))
print("   Astuce: le script a utilisé le texte de référence si présent pour booster la détection.")

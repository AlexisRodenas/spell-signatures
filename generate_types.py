# generate_types.py
# -*- coding: utf-8 -*-
import os
import re
import pandas as pd

# --- Fichiers à lire / écrire ---
SPELLS_PATHS = [
    "DnD 5e Spells - Copie.csv",
    "spells.csv",
]
ATTRS_PATH = "attributes_list.csv"
OUT_PATH = "spell_types_suggested.csv"

# --- nombre de colonnes supplémentaires (en plus de 'type') ---
N_EXTRAS = 11  # type1..type11

# ---------- Utils lecture robuste CSV ----------
def read_csv_smart(path: str) -> pd.DataFrame:
    """Essaie plusieurs combinaisons (sep, encodage) pour lire un CSV hétérogène."""
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    attempts = [
        (";", "utf-8-sig"),
        (",", "utf-8-sig"),
        (";", "latin-1"),
        (",", "latin-1"),
    ]
    last_err = None
    for sep, enc in attempts:
        try:
            return pd.read_csv(path, sep=sep, engine="python", encoding=enc)
        except Exception as e:
            last_err = e
    raise last_err or RuntimeError(f"Impossible de lire {path}")

# ---------- Types autorisés (depuis attributes_list si présent) ----------
allowed_types = set()
if os.path.exists(ATTRS_PATH):
    try:
        attrs_df = read_csv_smart(ATTRS_PATH)
        if "type" in attrs_df.columns:
            allowed_types = {
                str(v).strip().lower()
                for v in attrs_df["type"].dropna().unique()
                if str(v).strip()
            }
    except Exception:
        pass

if not allowed_types:
    allowed_types = {
        "acid","cold","fire","lightning","thunder","poison",
        "necrotic","radiant","psychic","force",
        "bludgeoning","slashing","piercing",
    }

EARTH_IN_ALLOWED = "earth" in allowed_types  # <- on saura si on peut sortir 'earth'

# ---------- Règles (élargies + tes mots-clés) ----------
# NOTE : 'earth' est inclus ici. S'il n'est pas autorisé, on le mappe ensuite vers 'bludgeoning'.
rules_all = [
    ("acid",       r"\b(acid(ic)?|corrosion|corrode|dissolv(e|es|ed|ing)?|caustic|melt|etch)\b"),
    ("cold",       r"\b(cold|froid|frost|ice|icy|glacial|freez(e|ing)?|chill|frostbite|hail|snow|blizzard)\b"),
    ("fire",       r"\b(fire|flame|flaming|burn|ignite|ember|blaze|inferno|heat|sear|scorch|pyre|magma|lava)\b"),
    ("lightning",  r"\b(lightning|éclair|electric|electr(ic|ify|icity)|shock|volt|arc|storm|thunderbolt)\b"),
    ("thunder",    r"\b(thunder|sonic|boom|roar|rumble|peal|drum|resonance|echo|son|musique|sound|music|chant|song|sonor|sonore)\b"),
    ("poison",     r"\b(poison|toxic|venom|venomous|toxique|toxin|noxious|poisonous gas|fumes)\b"),
    ("necrotic",   r"\b(necrotic|n[eé]cro|wither|decay|rot|blight|drain (?:life|vigor)|life drain|shadow|tenebr|obscur|darkness|grave|curse|hex|bane|undead|zombie|vampire|ghoul|animate dead)\b"),
    ("radiant",    r"\b(radiant|holy|sacred|sacr[ée]|divine|lumi[eè]re|light|sun(light)?|daylight|gleam|halo|dawn|sunbeam|sunburst|celestial|star|moonlight|angel|archangel|bless|sacred flame|hallow)\b"),
    # Ajout : dominate, fear => psychic (déjà charm)
    ("psychic",    r"\b(psychic|mental|mind|telepath(y|ic)?|insan|phantasm(al)?|nightmare|dream|confusion|insanity|feeblemind|charm|charmed|charme|charmer|dominate|domination|fear|frighten(ed|ing)?)\b"),
    ("force",      r"\b(force(?!\s*of nature)|pure energy|telekinetic|repulse|impact|magic missile|eldritch blast|force cage|bigby'?s hand|wall of force)\b"),
    # Physiques (indications réelles)
    ("bludgeoning",r"\b(bludgeon(ing)?|club|mace|hammer|slam|impact|crush|forceful blow|maul)\b"),
    ("slashing",   r"\b(slash(ing)?|cut|slice|cleave|sword|axe|scimitar|gash|blade)\b"),
    ("piercing",   r"\b(pierce|stab|spear|arrow|bolt|jab|spike|needle|quill|dagger)\b"),
    # Combos / noms usuels
    ("fire",     r"(flame blade|flame strike)"),
    ("slashing", r"(flame blade|shadow blade)"),
    ("cold",     r"(ice knife|cone of cold|frostbite)"),
    ("piercing", r"(ice knife)"),
    ("radiant",  r"(moonbeam|sunbeam|sunburst)"),
    # EARTH : gros set FR/EN (animaux/plantes/sol/roche/terre… + sorts connus)
    ("earth",     r"(?:\b|_)(?:"
                  r"beast|animal|plant|plante|tree|arbre|root|racine|vine|vigne|thorn|ronce|bark|e?corce|forest|for[eê]t|jungle|wood|bois|branch|branche|leaf|feuille|moss|mousse|nature|natural|terre|earth|soil|sol|stone|pierre|rock|roche|boulder|caillou|gravel|gravier|clay|argile|sand|sable|dust|poussi[eè]re|mud|boue|loam|quak|tremor|tremblement|fissure|faille|burrow|terrier|entangle|spike growth|wall of stone|earthbind|move earth|stone shape|meld into stone|bones of the earth|terrain|ground"
                  r")(?:\b|_)"),
]

# Mots-clés “synonymes” => types physiques (sans émettre water/metal/wind)
WATER_TO_BLUDGEONING = r"(wall of water|water|wave|tidal|tsunami|geyser|torrent|flood|deluge|spray|mist|steam|rain|rainfall|downpour|aquatic)"
WIND_TO_PIERCING    = r"\b(wind|gust|gale|air|breeze|cyclone|hurricane)\b"
# IMPORTANT : on retire 'metal' générique pour éviter les faux positifs (ex: Detect Magic).
METAL_TO_SLASHING   = r"\b(steel|iron|sword|axe|blade|scythe)\b"

# Compiler
rules = [(t, re.compile(pat, flags=re.IGNORECASE)) for (t, pat) in rules_all]
re_water = re.compile(WATER_TO_BLUDGEONING, flags=re.IGNORECASE)
re_wind  = re.compile(WIND_TO_PIERCING,    flags=re.IGNORECASE)
re_metal = re.compile(METAL_TO_SLASHING,   flags=re.IGNORECASE)

# ---------- Helpers ----------
split_re = re.compile(r"\s*(?:/|,|\+|&| and | et )\s*", flags=re.IGNORECASE)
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

# ---------- Chargement spells ----------
spells_df = None
used_path = None
for p in SPELLS_PATHS:
    if os.path.exists(p):
        try:
            spells_df = read_csv_smart(p)
            used_path = p
            break
        except Exception:
            continue

if spells_df is None or spells_df.empty:
    raise SystemExit("Aucun fichier de sorts trouvé (cherche: 'DnD 5e Spells - Copie.csv' ou 'spells.csv').")

# Colonnes cibles
name_col = next((c for c in spells_df.columns if c.lower() in ("name","spell_name","spell","nom","title")), spells_df.columns[0])
type_col = next((c for c in spells_df.columns if c.strip().lower() == "type"), None)
school_col = next((c for c in spells_df.columns if c.strip().lower() == "school"), None)
text_cols = [c for c in spells_df.columns if spells_df[c].dtype == "object"]

# ---------- Traitement ----------
rows = []
for idx, row in spells_df.iterrows():
    name = str(row.get(name_col, f"row_{idx}")).strip()
    name_lower = name.lower()

    # base depuis CSV
    base_type_raw = row.get(type_col, "") if type_col else ""
    base_types = split_types_field(base_type_raw)
    base_types = [t for t in base_types if t in allowed_types]  # garder seulement connus

    # contexte
    school = str(row.get(school_col, "")).strip().lower() if school_col else ""
    is_divination = (school == "divination")
    is_detect = ("detect" in name_lower)

    # blob texte (toutes les colonnes text)
    texts = []
    for c in text_cols:
        val = row.get(c, "")
        if pd.isna(val):
            continue
        s = str(val)
        texts.append(s[:20000] if len(s) > 20000 else s)
    blob = " | ".join(texts).lower()

    # détection par règles
    found, justifs = [], []
    for t, regex in rules:
        m = regex.search(blob)
        if m:
            # 'earth' : si non autorisé, map vers bludgeoning
            if t == "earth" and not EARTH_IN_ALLOWED:
                if "bludgeoning" not in found:
                    found.append("bludgeoning")
                    justifs.append("bludgeoning: 'earth-like keyword (mapped)'")
            else:
                found.append(t)
                justifs.append(f"{t}: '{m.group(0)}'")

    # synonymes → types physiques
    if re_water.search(blob) and "bludgeoning" not in found:
        found.append("bludgeoning")
        justifs.append("bludgeoning: 'water-like keyword'")
    if re_wind.search(blob) and "piercing" not in found:
        found.append("piercing")
        justifs.append("piercing: 'wind-like keyword'")
    # metal -> slashing (mais PAS pour divination/detect, pour éviter faux-positifs 'metal' générique)
    if not is_divination and not is_detect and re_metal.search(blob) and "slashing" not in found:
        found.append("slashing")
        justifs.append("slashing: 'metal-like keyword (weaponish)'")

    # fusion (base en premier), dédup + filtre sur types autorisés
    merged = []
    for t in base_types + found:
        if t in allowed_types and t not in merged:
            merged.append(t)

    # tri par priorité (inclure earth si autorisé)
    priority = [
        "acid","cold","fire","lightning","thunder","poison","necrotic","radiant","psychic","force",
        *(["earth"] if EARTH_IN_ALLOWED else []),
        "bludgeoning","slashing","piercing",
    ]
    ranked = [t for t in priority if t in merged]
    for t in merged:
        if t not in ranked:
            ranked.append(t)

    # --- Remplissage des colonnes de sortie ---
    # 'type' reprend CSV sauf si none => remplace par le 1er détecté
    if is_none_like(base_type_raw):
        out_type = ranked[0] if ranked else ""
        extras_source = [t for t in ranked if t != out_type]
    else:
        out_type = str(base_type_raw)  # conserver tel quel
        extras_source = [t for t in ranked if t not in base_types]

    # Remplir type1..type11
    extras = (extras_source + [""] * N_EXTRAS)[:N_EXTRAS]
    out_row = {"name": name, "type": out_type}
    for i in range(N_EXTRAS):
        out_row[f"type{i+1}"] = extras[i]

    justification = "; ".join(filter(None, [
        f"base_type={base_types}" if base_types else "",
        "; ".join(justifs)
    ]))
    out_row["justification"] = justification

    rows.append(out_row)

# Colonnes dans l'ordre demandé
columns = ["name"] + [f"type{i+1}" for i in range(N_EXTRAS)] + ["type", "justification"]
out_df = pd.DataFrame(rows, columns=columns)
out_df.to_csv(OUT_PATH, sep=";", index=False, encoding="utf-8-sig")

print(f"✅ Fichier généré : {OUT_PATH}")
print(f"   Source lue : {used_path}")
print(f"   Lignes : {len(out_df)}")
print("   Exemple (5 premières lignes) :")
print(out_df.head(5).to_string(index=False))

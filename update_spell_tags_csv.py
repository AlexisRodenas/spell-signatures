# update_spell_tags_csv.py
# -*- coding: utf-8 -*-
import os
import re
import csv
import pandas as pd

# ----------------- FICHIERS -----------------
SPELLS_IN = "spells.csv"                  # base à respecter (ordre/colonnes)
REF_CSV   = "DnD 5e Spells - Copie.csv"   # enrichissement texte (optionnel)
OUT_PATH  = "spells_tags_updated.csv"     # mets "spells.csv" si tu veux écraser

# ----------------- PARAMS -------------------
EXTRA_TAGS = ["tag2", "tag3", "tag4"]     # nouvelles colonnes

# -------------- LECTURE ROBUSTE -------------
def read_csv_smart(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    for sep in (";", ","):
        for enc in ("utf-8-sig", "latin-1"):
            try:
                df = pd.read_csv(path, sep=sep, engine="python", encoding=enc)
                df = df.loc[:, ~df.columns.str.match(r"(?i)^unnamed")]  # retire colonnes Unnamed
                return df
            except Exception:
                pass
    raise RuntimeError(f"Impossible de lire %s (séparateur/encodage)" % path)

# -------------- Utils -----------------------
def is_none_like(s: str) -> bool:
    return str(s or "").strip().lower() in {"", "none", "null", "n/a", "-"}

def clean_tag_value(s: str) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip())

def split_multi(s: str) -> list[str]:
    s = str(s or "")
    if not s.strip():
        return []
    parts = re.split(r"\s*(?:/|,|\+|&| and | et )\s*", s, flags=re.IGNORECASE)
    out = []
    for p in parts:
        p = p.strip()
        if p and p.lower() not in {"none", "null", "n/a", "-"}:
            out.append(p)
    return out

# ----- Domaines “divins” (cibles) -----
# retiré: "grâce"
# renommé: "commandement" -> "rêve"
DOMAIN_PRIORITY = [
    "war", "Love", "mensonge/fourberie", "justice", "connaissance",
    "nature", "tempête", "lumière", "ténèbres", "vie", "mort",
    "forge", "espace", "soin", "reality", "illusion", "rêve",
]

# ----- Mapping direct depuis tags initiaux → domaine principal -----
DIRECT_MAP = {
    # combat / dégâts → war
    r"\b(combat|damage|dég[aâ]t[s]?)\b": "war",
    r"\b(attaque|attacking|offense)\b": "war",

    # charme → Love (+ ajouts)
    r"\b(charm|charme|charmed)\b": "Love",
    r"\b(command)\b": "Love",
    r"\b(hold person|hold\s+person)\b": "Love",
    r"\b(hold monster|hold\s+monster)\b": "Love",
    r"\b(dominate|domination)\b": "Love",

    # illusion → mensonge/fourberie
    r"\b(illusion|phantasm)\b": "mensonge/fourberie",

    # soin → vie
    r"\b(heal|healing|soin|cure|restoration)\b": "vie",

    # protection → justice
    r"\b(protect|protection|ward|barrier|shield)\b": "justice",

    # connaissance / divination → connaissance
    r"\b(divination|detect|identify|knowledge|lore|vision|clairvoyance)\b": "connaissance",

    # nature (+ ajouts: web, entangle)
    r"\b(nature|beast|animal|plant|plante|wood|forest|for[eê]t|web|entangle)\b": "nature",

    # tempête
    r"\b(storm|tempest|tempête|thunder|lightning|wind|gust)\b": "tempête",

    # lumière
    r"\b(light|lumi[eè]re|daylight|sunbeam|radiant)\b": "lumière",

    # ténèbres
    r"\b(dark|shadow|obscur|tenebr)\b": "ténèbres",

    # mort
    r"\b(necromanc|undead|death|mort|wither|decay)\b": "mort",

    # forge
    r"\b(forge|metal|iron|steel|anvil|hammer|fire|flame|forgefire)\b": "forge",

    # voyage → espace (+ ajouts: banish / restrain / slow)
    r"\b(teleport|travel|voyage|plane shift|blink|dimension door|fly|banish|banishment|restrain|slow)\b": "espace",

    # transformation → reality
    r"\b(polymorph|shapechange|alter self|transformation|metamorph)\b": "reality",
}

# ----- Détection supplémentaire depuis le texte → domaines additionnels -----
DETECTION_RULES = [
    ("war",      r"\b(weapon|strike|smite|smash|sunder|barrage|volley|hail of thorns|scorching ray|fire bolt|magic missile)\b"),
    ("Love",     r"\b(charm|friends|enthrall|suggestion|geas|calm emotions|command|hold person|hold\s+person|hold monster|hold\s+monster|dominate|domination)\b"),
    ("mensonge/fourberie", r"\b(illusion|phantasm|disguise|invisibility|mirror image|mislead|major image)\b"),
    ("justice",  r"\b(shield|ward|protection|sanctuary|absorb elements|counterspell|globe of invulnerability)\b"),
    ("connaissance", r"\b(identify|detect|scry|clairvoy|augury|commune|legend lore|tongues|true seeing)\b"),
    ("nature",   r"\b(spike growth|entangle|web|barkskin|beast|goodberry|plant|thorn|insect|summon beast|conjure animals)\b"),
    ("tempête",  r"\b(thunder|lightning|gust|wind|storm|call lightning|chain lightning|shatter|thunderwave)\b"),
    ("lumière",  r"\b(light|daylight|sunbeam|sunburst|radiance|sacred flame|dawn)\b"),
    ("ténèbres", r"\b(darkness|shadow|shadow blade|umbral|gloom|black tentacles)\b"),
    ("vie",      r"\b(heal|healing|cure wounds|prayer of healing|aid|lesser restoration|greater restoration|revivify)\b"),
    ("mort",     r"\b(necromanc|animate dead|blight|finger of death|raise dead|spare the dying)\b"),
    ("forge",    r"\b(iron|steel|metal|heat metal|fabricate|stone shape|wall of stone|flame blade|flame strike)\b"),
    # espace : inclure teleport ET banish / restrain / slow
    ("espace",   r"\b(teleport|misty step|dimension door|blink|plane shift|transport|fly|water walk|pass without trace|banish|banishment|restrain|slow)\b"),
    # rêve : peur/sommeil/tasha/etc. (ex-« crainte », sans command/hold/dominate/banish/slow/restrain)
    ("rêve",     r"\b(fear|cause fear|phantasmal killer|sleep|tasha|hideous laughter|dissonant whispers|scare|terror|nightmare|dream)\b"),
    ("reality",  r"\b(polymorph|shapechange|alter self|enlarge|reduce|gaseous form|meld into stone|true polymorph)\b"),
]

# ----- Règles de promotion selon l'école -----
SCHOOL_HINTS = {
    "abjuration":   "justice",
    "conjuration":  "espace",
    "divination":   "connaissance",
    "enchantment":  "Love",
    "evocation":    "war",
    "illusion":     "mensonge/fourberie",
    "necromancy":   "mort",
    "transmutation":"reality",
}

# ----------------- Pipeline -----------------
spells = read_csv_smart(SPELLS_IN)
original_cols = spells.columns.tolist()

# colonnes utiles
name_col = next((c for c in spells.columns if c.lower() in ("name","spell_name","spell","nom","title")), spells.columns[0])
school_col = next((c for c in spells.columns if c.strip().lower() == "school"), None)

# enrichissement texte (optionnel)
ref_text_by_name = {}
if os.path.exists(REF_CSV):
    try:
        ref_df = read_csv_smart(REF_CSV)
        rname = next((c for c in ref_df.columns if c.lower() in ("name","spell_name","spell","nom","title")), ref_df.columns[0])
        rtext_cols = [c for c in ref_df.columns if ref_df[c].dtype == "object"]
        for _, r in ref_df.iterrows():
            nm = str(r.get(rname, "")).strip()
            if not nm:
                continue
            blobs = []
            for c in rtext_cols:
                v = r.get(c, "")
                if pd.isna(v): 
                    continue
                s = str(v)
                blobs.append(s[:20000] if len(s) > 20000 else s)
            ref_text_by_name[nm.lower()] = " | ".join(blobs).lower()
    except Exception:
        pass

# préparer colonnes tag2..tag4 (vides)
for col in EXTRA_TAGS:
    if col in spells.columns:
        spells[col] = ""
    else:
        spells[col] = ""

# helpers compilés
_direct_map = [(re.compile(pat, re.IGNORECASE), dom) for pat, dom in DIRECT_MAP.items()]
_detect_rules = [(dom, re.compile(pat, re.IGNORECASE)) for dom, pat in DETECTION_RULES]

def pick_primary_domain_from_initial(tag_text: str) -> str | None:
    """Mappe un tag initial vers un domaine 'divin' canonique."""
    if not tag_text:
        return None
    for part in split_multi(tag_text):
        p = part.lower()
        for rgx, dom in _direct_map:
            if rgx.search(p):
                return dom
        # alias simples
        if p in {"damage","dégât","dégâts","attack"}:
            return "war"
        if p in {"charm","charme"}:
            return "Love"
        if p in {"illusion"}:
            return "mensonge/fourberie"
        if p in {"heal","healing","soin"}:
            return "vie"
    return None

def detect_extra_domains(blob_text: str, school: str) -> list[str]:
    """Renvoie des domaines additionnels (texte + école)."""
    out = []
    school = (school or "").strip().lower()
    if school in SCHOOL_HINTS:
        out.append(SCHOOL_HINTS[school])
    for dom, rgx in _detect_rules:
        if rgx.search(blob_text):
            out.append(dom)
    # dédup
    seen = set(); res = []
    for d in out:
        if d not in seen:
            seen.add(d); res.append(d)
    return res

def sort_domains(domains: list[str]) -> list[str]:
    """Trie selon DOMAIN_PRIORITY puis alpha."""
    prio = {d:i for i,d in enumerate(DOMAIN_PRIORITY)}
    return sorted(domains, key=lambda d: (prio.get(d, 999), d))

# traitement
text_cols = [c for c in spells.columns if spells[c].dtype == "object"]
for idx, row in spells.iterrows():
    name = str(row.get(name_col, f"row_{idx}")).strip()
    school = str(row.get(school_col, "")).strip() if school_col else ""

    # blob texte depuis spells.csv
    parts = []
    for c in text_cols:
        v = row.get(c, "")
        if pd.isna(v): 
            continue
        s = str(v)
        parts.append(s[:20000] if len(s) > 20000 else s)
    blob = " | ".join(parts).lower()

    # enrichir si ref
    ref = ref_text_by_name.get(name.lower())
    if ref:
        blob = (blob + " | " + ref).strip(" |")

    # 1) domaine principal depuis tag initial
    old_tag = clean_tag_value(row.get("tag", ""))
    primary = pick_primary_domain_from_initial(old_tag)

    # fallback école
    if not primary and school:
        primary = SCHOOL_HINTS.get(school.strip().lower())

    # fallback règles texte
    if not primary:
        ex = detect_extra_domains(blob, school)
        primary = ex[0] if ex else ""

    # 2) domaines additionnels
    extras = detect_extra_domains(blob, school)
    extras = [d for d in extras if d and d != primary]

    # tri global
    final = [d for d in [primary] + extras if d]
    final = sort_domains(final)
    primary = final[0] if final else ""
    extras = final[1:]

    # tronquer/padder tag2..tag4
    extras = (extras + [""]*len(EXTRA_TAGS))[:len(EXTRA_TAGS)]

    # appliquer
    spells.at[idx, "tag"] = primary
    for k, col in enumerate(EXTRA_TAGS):
        spells.at[idx, col] = extras[k]

# réordonner : original + tag2..tag4 juste après 'tag'
if "tag" in original_cols:
    pos = original_cols.index("tag")
    new_cols = original_cols[:pos+1] + EXTRA_TAGS + original_cols[pos+1:]
else:
    new_cols = original_cols + EXTRA_TAGS

new_cols = [c for c in new_cols if c in spells.columns]
spells = spells.loc[:, new_cols]

# écriture
spells.to_csv(
    OUT_PATH,
    sep=";",
    index=False,
    encoding="utf-8-sig",
    lineterminator="\r\n",
    quoting=csv.QUOTE_MINIMAL,
)
print(f"✅ Fichier écrit : {OUT_PATH} (lignes: {len(spells)})")
print("   Colonnes:", ", ".join(spells.columns))

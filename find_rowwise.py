#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import pandas as pd
import re
import csv
from pathlib import Path

# ---------- Lecture robuste ----------

def read_csv_sniff(path: Path):
    """
    Lit un CSV en essayant plusieurs encodages et en 'sniffant' le séparateur.
    """
    encodings = ["utf-8", "utf-8-sig", "cp1252", "latin1"]
    last_err = None
    for enc in encodings:
        try:
            with open(path, "r", encoding=enc, errors="strict", newline="") as f:
                sample = f.read(8192)
                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=[",",";","\t","|"])
                    sep = dialect.delimiter
                except Exception:
                    sep = ";" if sample.count(";") >= sample.count(",") else ","
            df = pd.read_csv(path, encoding=enc, sep=sep, engine="python")
            return df
        except Exception as e:
            last_err = e
    # Repli permissif
    df = pd.read_csv(path, encoding="latin1", engine="python", sep=None, on_bad_lines="skip")
    return df

def find_col_case_insensitive(df: pd.DataFrame, target_lower: str) -> str | None:
    for c in df.columns:
        if str(c).strip().lower() == target_lower:
            return c
    return None

# ---------- Lexique & synonymes ----------

ABILITY_MAP = {
    "STR": "Strength",
    "DEX": "Dexterity",
    "CON": "Constitution",
    "INT": "Intelligence",
    "WIS": "Wisdom",
    "CHA": "Charisma",
}

def is_meaningful_term(term: str) -> bool:
    """
    Conserve les termes qui contiennent au moins UNE lettre (évite les '5' tout seuls).
    """
    return re.search(r"[A-Za-z]", term) is not None

def build_lexicon_terms(lex_df: pd.DataFrame) -> list[str]:
    """
    Prend toutes les colonnes du lexique, dédoublonne (clé = lower + espaces réduits),
    et garde seulement les termes 'significatifs'.
    """
    terms: list[str] = []
    seen_norm = set()
    for col in lex_df.columns:
        for val in lex_df[col].dropna().astype(str):
            v = val.strip()
            if not v:
                continue
            k = re.sub(r"\s+", " ", v.lower())
            if k in seen_norm:
                continue
            seen_norm.add(k)
            if is_meaningful_term(v):
                terms.append(v)
    return terms

def build_synonym_cores_for_term(term: str) -> list[str]:
    """
    Renvoie des coeurs de regex (sans flags) qui matchent le terme OU ses synonymes.
    Règles:
      - Espaces internes -> \\s*
      - 'ft' -> (?:ft\\.?|feet|foot)
      - '<ABIL> Save' -> (?:ABIL|FullWord)\\s*(?:Save|Saving\\s*Throw)
    """
    tokens = re.split(r"\s+", term.strip())
    tokens_clean = [t for t in tokens if t]

    cores = []

    # Cas spécial "<ABIL> Save"
    if len(tokens_clean) >= 2 and tokens_clean[1].lower().startswith("save"):
        abil = tokens_clean[0].upper()
        if abil in ABILITY_MAP:
            full = ABILITY_MAP[abil]
            core1 = rf"(?:{re.escape(abil)}|{re.escape(full)})\s*(?:save|saving\s*throw)"
            cores.append(core1)

    # Transformation générique (avec 'ft' élargi)
    parts = []
    for t in tokens_clean:
        if t.lower() == "ft":
            parts.append(r"(?:ft\.?|feet|foot)")
        else:
            parts.append(re.escape(t))
    if parts:
        cores.append(r"\s*".join(parts))

    # Si le terme est exactement 'ft', ajoute le coeur unitaire
    if len(tokens_clean) == 1 and tokens_clean[0].lower() == "ft":
        cores.append(r"(?:ft\.?|feet|foot)")

    # Dédoublonnage
    dedup, seen = [], set()
    for c in cores:
        if c not in seen:
            seen.add(c)
            dedup.append(c)
    return dedup

def compile_patterns_for_terms(terms: list[str]):
    compiled = []
    for t in terms:
        for core in build_synonym_cores_for_term(t):
            pat = re.compile(rf"\b{core}\b", flags=re.IGNORECASE)
            compiled.append((t, pat))
    return compiled

# ---------- Programme principal ----------

def main():
    ap = argparse.ArgumentParser(
        description="Pour chaque ligne (Name/Details), liste les termes du lexique (avec synonymes) trouvés dans Details. Sortie 2 colonnes: Name;liste."
    )
    ap.add_argument("--lexicon", required=True, help="CSV du lexique (toutes colonnes prises en compte).")
    ap.add_argument("--data", required=True, help="CSV des sorts (doit contenir 'Name' et 'Details').")
    ap.add_argument("--out", default="resultats_par_ligne.csv", help="CSV de sortie.")
    ap.add_argument("--out-sep", default=";", help="Séparateur du CSV de sortie (par défaut ';').")
    args = ap.parse_args()

    # Lecture
    lex_df = read_csv_sniff(Path(args.lexicon))
    data_df = read_csv_sniff(Path(args.data))

    name_col = find_col_case_insensitive(data_df, "name")
    details_col = find_col_case_insensitive(data_df, "details")
    if not name_col or not details_col:
        raise SystemExit(f"Colonnes 'Name'/'Details' introuvables. Colonnes: {list(data_df.columns)}")

    # Lexique + patterns (avec synonymes)
    terms = build_lexicon_terms(lex_df)
    compiled = compile_patterns_for_terms(terms)

    # Parcours ligne par ligne (sans doublons, ordre du lexique)
    names, listes = [], []
    for _, row in data_df.iterrows():
        text = row[details_col]
        text = "" if pd.isna(text) else str(text)
        matched = set()
        for canon, pat in compiled:
            if canon in matched:
                continue
            if pat.search(text):
                matched.add(canon)
        ordered = [t for t in terms if t in matched]
        names.append(row[name_col])
        listes.append(", ".join(ordered) if ordered else "")

    # Écriture (exactement 2 colonnes)
    out_df = pd.DataFrame({"Name": names, "liste": listes})
    out_df.to_csv(Path(args.out), index=False, sep=args.out_sep, quoting=csv.QUOTE_MINIMAL)
    print(f"OK. Sortie: {args.out} (sep='{args.out_sep}')")

if __name__ == "__main__":
    main()

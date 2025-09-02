# merge_spells_types_and_tags.py
# -*- coding: utf-8 -*-
import os
import re
import csv
import pandas as pd

TYPES_CSV = "spells_updated.csv"        # <- ton fichier types (ex: spells_updated.csv)
TAGS_CSV  = "spells_tags_updated.csv"   # <- ton fichier tags  (ex: spells_tags_updated.csv)
OUT_CSV   = "spells_merged.csv"         # <- sortie fusionnée

TYPE_EXTRAS = [f"type{i}" for i in range(1, 12)]
TAG_EXTRAS  = ["tag2", "tag3", "tag4"]

def read_csv_smart(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    for sep in (";", ","):
        for enc in ("utf-8-sig", "latin-1"):
            try:
                df = pd.read_csv(path, sep=sep, engine="python", encoding=enc)
                # supprime d'éventuelles colonnes Unnamed déjà présentes
                df = df.loc[:, ~df.columns.str.match(r"(?i)^unnamed")]
                return df
            except Exception:
                pass
    raise RuntimeError(f"Impossible de lire {path} (séparateur/encodage)")

def guess_name_col(df: pd.DataFrame) -> str:
    cand = [c for c in df.columns if c.lower() in ("name","spell_name","spell","nom","title")]
    return cand[0] if cand else df.columns[0]

def merge_frames(types_df: pd.DataFrame, tags_df: pd.DataFrame) -> pd.DataFrame:
    # clés de jointure
    name_types = guess_name_col(types_df)
    name_tags  = guess_name_col(tags_df)

    # on normalise une clé join_key (minuscule, trim)
    def mk_key(s):
        return str(s).strip().lower()

    types_df = types_df.copy()
    tags_df  = tags_df.copy()
    types_df["__join_key__"] = types_df[name_types].map(mk_key)
    tags_df["__join_key__"]  = tags_df[name_tags].map(mk_key)

    # on part de TAGS comme base, puis on y injecte TYPES
    base = tags_df.copy()

    # colonnes type à récupérer du fichier "types"
    type_cols_present = [c for c in ["type"] + TYPE_EXTRAS if c in types_df.columns]

    # on prépare un DataFrame réduit des colonnes types + clé
    types_small = types_df[["__join_key__"] + type_cols_present].drop_duplicates("__join_key__")

    # merge left sur la clé
    merged = base.merge(types_small, on="__join_key__", how="left", suffixes=("", "__types"))

    # Remplacer / injecter les colonnes type :
    # - si 'type' (du fichier types) non nul → remplace 'type' de base
    # - injecter type1..type11 (même quand vide, on crée la colonne si non présente)
    if "type" in type_cols_present:
        # la colonne issue du merge s'appelle 'type' (provenant de types_small),
        # et celle de base s'appelle aussi 'type' (pas de suffixe car on a pris base=tags)
        # Pour éviter toute collision, on renomme avant merge ? On a fait suffixes=("", "__types"),
        # mais comme 'type' est dans "types_small" et pas dans base, il s'est ajouté sans suffixe.
        # -> On garde simple : si 'type_y' n’existe pas, on a déjà la bonne colonne à droite.
        pass

    # Si la base avait déjà 'type', et qu’on a aussi 'type' du merge :
    # (en pratique, c’est le cas : on veut écraser la base par celle de types quand non vide)
    if "type_x" in merged.columns and "type_y" in merged.columns:
        # pandas 2.x style d’auto-suffixes: mais comme on a mis suffixes, on ne devrait pas être ici.
        # gestion défensive
        merged["type"] = merged["type_y"].where(merged["type_y"].notna() & (merged["type_y"].astype(str).str.strip() != ""),
                                                merged["type_x"])
        merged.drop(columns=["type_x","type_y"], inplace=True)

    # cas normal (suffixes=("", "__types")) : la base avait 'type',
    # le merge a ajouté 'type' (des types) sans suffixe car absent dans base -> en fait il était présent.
    # alors gérons explicitement :
    if "type__types" in merged.columns:  # par précaution si suffixe appliqué
        merged["type"] = merged["type__types"].where(
            merged["type__types"].notna() & (merged["type__types"].astype(str).str.strip() != ""),
            merged["type"]
        )
        merged.drop(columns=["type__types"], inplace=True)

    # Injecter type1..type11 à partir des colonnes importées (avec suffixage éventuel)
    for col in TYPE_EXTRAS:
        col_types = col
        col_types_suf = f"{col}__types"
        if col_types in merged.columns and col not in tags_df.columns:
            # cette colonne vient de types_small directement (pas de suffixe possible si absente dans base)
            pass
        elif col_types_suf in merged.columns:
            # le DF de base avait déjà {col}, on écrase si valeur types non vide
            merged[col] = merged[col_types_suf].where(
                merged[col_types_suf].notna() & (merged[col_types_suf].astype(str).str.strip() != ""),
                merged.get(col, "")
            )
            merged.drop(columns=[col_types_suf], inplace=True)
        else:
            # si ni col_types ni col_types_suf, s’assurer que la colonne existe quand même
            if col not in merged.columns:
                merged[col] = ""

    # --- ORDONNANCEMENT DES COLONNES ---
    # on conserve l'ordre du fichier TAGS comme base
    base_cols = [c for c in tags_df.columns if c != "__join_key__"]

    # s'assurer que TAG_EXTRAS sont bien après 'tag'
    cols = base_cols.copy()
    if "tag" in cols:
        pos_tag = cols.index("tag")
        # retirer déjà présents pour les réinsérer au bon endroit
        for c in TAG_EXTRAS:
            if c in cols:
                cols.remove(c)
        cols = cols[:pos_tag+1] + TAG_EXTRAS + cols[pos_tag+1:]
    else:
        for c in TAG_EXTRAS:
            if c not in cols:
                cols.append(c)

    # insérer types après 'type'
    for c in TYPE_EXTRAS:
        if c not in cols:
            cols.append(c)
    if "type" in cols:
        pos_type = cols.index("type")
        # extraire tous les TYPE_EXTRAS présents
        present_type_extras = [c for c in TYPE_EXTRAS if c in merged.columns]
        # supprimer s'ils existent déjà dans cols
        for c in present_type_extras:
            if c in cols:
                cols.remove(c)
        cols = cols[:pos_type+1] + present_type_extras + cols[pos_type+1:]

    # ajouter join_key si resté, puis l’enlever
    cols = [c for c in cols if c in merged.columns and c != "__join_key__"]

    merged = merged.loc[:, cols]

    return merged

def main():
    types_df = read_csv_smart(TYPES_CSV)
    tags_df  = read_csv_smart(TAGS_CSV)

    merged = merge_frames(types_df, tags_df)

    merged.to_csv(
        OUT_CSV,
        sep=";",
        index=False,
        encoding="utf-8-sig",
        lineterminator="\r\n",
        quoting=csv.QUOTE_MINIMAL,
    )
    print(f"✅ Fusion terminée : {OUT_CSV} (lignes: {len(merged)})")
    print("   Colonnes:", ", ".join(merged.columns))

if __name__ == "__main__":
    main()

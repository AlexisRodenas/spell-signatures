"""Construit data/spells.js (public) et data/spells.full.js (local) pour l'application.

Les fichiers produits ne contiennent que des donnees brutes normalisees (champs
d'en-tete + texte de description). Toute la traduction vers le langage
graphique est faite par js/encoder.js, qui accepte exactement le meme format
pour les sorts personnalises : aucun sort n'a de traitement particulier.

- data/spells.js (publie) : les sorts du SRD 5.1 (texte libre, CC-BY-4.0) et les
  sorts de test de ../data/test_spells.json.
- data/spells.full.js (jamais publie) : la liste complete tiree de
  "DnD 5e Spells.csv" + les sorts de test. index.html le charge s'il existe.

Sans le CSV complet (clone du depot), seuls les sorts de test sont mis a jour.

Usage : python tools/build_data.py
"""
import csv
import io
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent            # Star/ ou sceau/
PROJECT = ROOT.parent         # spell_signature_V4/
SRC = PROJECT / "DnD 5e Spells.csv"
SRD_JSON = PROJECT / "external_data" / "dnd5eapi_spells_2014.json"
TEST_JSON = PROJECT / "data" / "test_spells.json"
OUT = ROOT / "data" / "spells.js"
OUT_FULL = ROOT / "data" / "spells.full.js"
SRD_SOURCE = "SRD 5.1"
TEST_SOURCE = "Sort de test"
HEADER = "(typeof window !== 'undefined' ? window : globalThis).SCEAU_SPELLS = "

SCHOOLS = {
    "abjuration", "conjuration", "divination", "enchantment",
    "evocation", "illusion", "necromancy", "transmutation",
}


def slug(name):
    s = name.lower().replace("'", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def clean(s):
    return (s or "").replace("\r", "").strip()


def build_full():
    """Tous les sorts du CSV complet, doublons fusionnes (sans id)."""
    raw = SRC.read_bytes().decode("cp1252")
    rows = list(csv.reader(io.StringIO(raw), delimiter=";"))
    header = rows[0]
    col = {h: i for i, h in enumerate(header) if h}

    def get(row, key):
        i = col[key]
        return clean(row[i]) if i < len(row) else ""

    records = []
    for row in rows[1:]:
        if not row or not clean(row[0]):
            continue
        desc = get(row, "Details")
        trigger = ""
        # La ligne "* - which you take when ..." precise le declencheur d'une reaction.
        m = re.search(r"\n\*\s*-\s*(which you take when[^\n]*)\s*$", desc)
        if m:
            trigger = m.group(1).strip()
            desc = desc[: m.start()].rstrip()
        material = get(row, "Material*").strip()
        material = material.strip("()").strip()
        save = get(row, "Save").replace("Save", "").strip()
        rec = {
            "name": clean(row[0]),
            "level": int(get(row, "Level") or 0),
            "school": get(row, "School").lower(),
            "castingTime": get(row, "Casting Time").replace("*", "").strip(),
            "trigger": trigger,
            "range": get(row, "Range"),
            "area": get(row, "Area"),
            "duration": get(row, "Duration"),
            "concentration": get(row, "Concentration") == "Y",
            "ritual": get(row, "Ritual") == "Y",
            "components": {
                "v": get(row, "Verbal") == "Y",
                "s": get(row, "Somatic") == "Y",
                "m": get(row, "Material") == "Y",
            },
            "material": material,
            "attack": get(row, "Attack"),
            "save": save,
            "category": get(row, "Damage/Effect").replace("(...)", "").strip(),
            "source": get(row, "Source"),
            "description": desc,
        }
        assert rec["school"] in SCHOOLS, rec
        records.append(rec)

    def dkey(rec):
        return re.sub(r"\W+", "", rec["description"].lower())[:400]

    def last_word(name):
        return re.sub(r"[^a-z]", "", name.lower().split()[-1])

    # 1) Ligne mal etiquetee : un nom present deux fois, dont l'une des copies a
    #    exactement la description d'un sort au nom sans rapport -> on l'ecarte.
    name_count = {}
    for rec in records:
        name_count[rec["name"].lower()] = name_count.get(rec["name"].lower(), 0) + 1
    words_by_desc = {}
    for rec in records:
        words_by_desc.setdefault(dkey(rec), set()).add(last_word(rec["name"]))
    dropped = [r for r in records
               if name_count[r["name"].lower()] > 1 and len(words_by_desc[dkey(r)]) > 1]
    records = [r for r in records if r not in dropped]
    for r in dropped:
        print(f"ligne ecartee (description d'un autre sort) : {r['name']}")

    # 2) Doublons : le meme sort existe sous son nom SRD et son nom "a personnage"
    #    (ex. "Acid Arrow" / "Melf's Acid Arrow"). Meme description et meme dernier
    #    mot -> une seule entree, l'autre nom devient un alias de recherche.
    groups = []
    for rec in records:
        for g in groups:
            if dkey(g[0]) == dkey(rec) and last_word(g[0]["name"]) == last_word(rec["name"]):
                g.append(rec)
                break
        else:
            groups.append([rec])
    final = []
    for group in groups:
        # on prefere le nom avec possessif (nom du livre du joueur)
        group.sort(key=lambda r: ("'" not in r["name"], -len(r["name"])))
        keep = dict(group[0])
        keep["aliases"] = sorted({r["name"] for r in group[1:]} - {keep["name"]})
        final.append(keep)
    print(f"CSV complet : {len(final)} sorts ({len(records) - len(final)} doublons fusionnes)")
    return final


def norm(name):
    return re.sub(r"[^a-z0-9]+", " ", name.lower().replace("’", "'")).strip()


def srd_text(paragraphs):
    """Paragraphes du SRD -> texte au format du CSV.

    Les tables Markdown ("| 2-6 | The creature... |") deviennent des lignes
    "2-6 \\tThe creature..." collees au paragraphe qui les precede, comme dans le CSV.
    """
    out = []
    for p in paragraphs:
        cells = [c.strip() for c in p.strip().strip("|").split("|")] if p.lstrip().startswith("|") else None
        if cells is None:
            out.append(p)
        elif all(re.fullmatch(r":?-+:?", c) for c in cells):
            continue  # ligne de separation |---|---|
        else:
            row = cells[0] + " \t" + " \t".join(cells[1:])
            if out:
                out[-1] += "\n" + row
            else:
                out.append(row)
    return "\n\n".join(out)


def srd_spells(full):
    """Les sorts du SRD 5.1, avec le texte libre du SRD a la place de celui des livres.

    Les champs d'en-tete (portee, zone, sauvegarde...) viennent du CSV complet ; les
    noms "a personnage" (Melf's...) ne sont pas dans le SRD : seul le nom SRD est garde.
    """
    srd = {norm(s["name"]): s for s in json.loads(SRD_JSON.read_text(encoding="utf-8"))}
    out = []
    for rec in full:
        names = [rec["name"]] + rec.get("aliases", [])
        key = next((norm(n) for n in names if norm(n) in srd), None)
        if key is None:
            continue
        s = srd[key]
        desc = srd_text(s.get("desc", []))
        if s.get("higher_level"):
            desc += "\n\nAt Higher Levels. " + " ".join(s["higher_level"])
        material = (s.get("material") or "").rstrip(".")
        if material:
            material = material[0].lower() + material[1:]
        out.append(dict(rec, name=s["name"], description=desc, material=material,
                        source=SRD_SOURCE, aliases=[]))
    return out


def test_spells():
    """Sorts de test originaux (../data/test_spells.json), sans les champs propres aux autres outils."""
    spells = json.loads(TEST_JSON.read_text(encoding="utf-8"))
    keep = ("name", "level", "school", "castingTime", "trigger", "range", "area", "duration",
            "concentration", "ritual", "components", "material", "attack", "save", "category",
            "description")
    out = []
    for s in spells:
        rec = {k: s[k] for k in keep}
        assert rec["school"] in SCHOOLS, rec["name"]
        rec["source"] = TEST_SOURCE
        rec["aliases"] = []
        out.append(rec)
    return out


def committed_srd():
    """Sans le CSV complet : on reprend les sorts SRD deja presents dans data/spells.js."""
    if not OUT.exists():
        return []
    text = OUT.read_text(encoding="utf-8")
    data = json.loads(text[text.index(HEADER) + len(HEADER):].rstrip().rstrip(";"))
    return [r for r in data if r.get("source") == SRD_SOURCE]


def write(path, spells, note):
    spells = sorted((dict(r) for r in spells), key=lambda r: r["name"].lower())
    seen = set()
    for rec in spells:
        rec.pop("id", None)
        base = slug(rec["name"])
        sid, k = base, 2
        while sid in seen:
            sid, k = f"{base}-{k}", k + 1
        seen.add(sid)
        rec["id"] = sid
    payload = json.dumps(spells, ensure_ascii=False, indent=0)
    path.write_text(
        "// Fichier genere par tools/build_data.py - ne pas modifier a la main.\n"
        f"// {note}\n" + HEADER + payload + ";\n",
        encoding="utf-8",
    )
    print(f"{len(spells)} sorts ecrits dans {path}")


def main():
    tests = test_spells()
    if SRC.exists():
        full = build_full()
        srd = srd_spells(full)
        write(OUT_FULL, full + tests, "Liste complete, locale : ne jamais publier ce fichier.")
    else:
        srd = committed_srd()
        print(f"{SRC.name} absent : {len(srd)} sorts SRD repris de {OUT.name}, sorts de test mis a jour.")
    write(OUT, srd + tests,
          "Sorts du SRD 5.1 (Wizards of the Coast, CC-BY-4.0) et sorts de test originaux.")


if __name__ == "__main__":
    main()

# Sceau — a graphic language for spells

**[▶ Open the Sceau in your browser / Ouvrir le Sceau dans le navigateur](https://alexisrodenas.github.io/spell-signatures/sceau/)**

![Sceau](../docs/sceau.png)

🇬🇧 [English](#english) · 🇫🇷 [Français](#français)

---

## English

Standalone web app, rebuilt from scratch (language, logic and technology). Open **`index.html`** in a browser (double-click): nothing to install. The interface is in French.

- **Left**: the spell list (search, filters by level and school) and "My spells".
- **Middle**: the figure of the chosen spell, a blank figure, or a figure being edited ("✎ Éditer", or click a part of the figure). A spell that leaves a choice has one figure per choice ("Versions" buttons).
- **Right**: what the figure says (read from the figure only), identification (which known spells have this figure, or the closest one), and the spell card to compare.

The full reading guide is in the app ("Guide & lexique") and in [LANGAGE.md](LANGAGE.md) (French).

### How it works

```
spell card (header + text)
      │  js/encoder.js     generic rules, no exception for any spell
      │  js/versions.js    one version per choice
      │  js/program.js     compiled into nested blocks (range, condition, timing…)
      ▼
spell program  ◄── built / changed by the block editor (js/editor.js)
      │                    │
      │ js/layout.js        │ js/describe.js
      ▼                    ▼
  SVG figure            reading in French
  (js/render.js)        js/match.js → identification
```

Custom spells are saved in the browser (localStorage); "Exporter → Tous mes sorts (JSON)" saves or moves them.

### Data

`data/spells.js` holds the 316 spells of the **SRD 5.1** (free text, CC-BY-4.0) and **16 original test spells** (`../data/test_spells.json`), shared with Star. A local `data/spells.full.js` (never published) replaces it when present.

### Tools (Node.js and Python, optional)

```
python tools/build_data.py         # rebuild data/spells.js (SRD + test spells), and data/spells.full.js with the CSV
node tools/test_spells.js [--read] # test spells: understood, no overlap, unique figure, stat block found
node tools/audit.js [--verbose]    # overlaps, duplicate figures, readability
node tools/peek.js "Fireball"      # print the encoded tree (all versions)
node tools/sheet.js out.html "Fireball"   # sheet of figures
node tools/gallery.js out.html     # sheet of every glyph
```

**Status (published data)**: 332 spells, 370 figures, 0 overlap, 0 figure shared by two different spells, 16/16 test spells, 21/21 interaction tests (`tools/selftest.html`).

---

## Français

Application autonome, refaite de zéro (langage, logique et technologie). Ouvrir **`index.html`** dans un navigateur (double-clic) : rien à installer.

- **Gauche** : la liste des sorts (recherche, filtres par niveau et par école) et « Mes sorts ».
- **Milieu** : la figure du sort choisi, une figure vierge, ou une figure en cours d'édition (« ✎ Éditer », ou clic sur une partie de la figure). Un sort qui laisse un choix a une figure par choix (boutons « Versions »).
- **Droite** : ce que dit la figure (lu uniquement à partir de la figure), l'identification (quels sorts connus ont cette figure, ou la figure la plus proche), et la fiche du sort pour comparer.

Le guide de lecture complet est dans l'app (bouton « Guide & lexique ») et dans [LANGAGE.md](LANGAGE.md).

### Fonctionnement

```
fiche du sort (en-tête + texte)
      │  js/encoder.js     règles génériques, aucune exception par sort
      │  js/versions.js    une version par choix
      │  js/program.js     compilation en blocs emboîtés (portée, condition, moment…)
      ▼
programme du sort  ◄── construit / modifié par l'éditeur de blocs (js/editor.js)
      │                    │
      │ js/layout.js        │ js/describe.js
      ▼                    ▼
  figure SVG            lecture en français
  (js/render.js)        js/match.js → identification
```

| Fichier | Rôle |
|---|---|
| `js/lexicon.js` | le vocabulaire : chaque concept, son nom, son glyphe |
| `js/glyphs.js` | tracé des glyphes, chiffres cisterciens, dés, thèmes |
| `js/model.js` | vocabulaire des champs (listes de valeurs), modèle intermédiaire de l'encodeur |
| `js/program.js` | le programme d'un sort (blocs), compilation, signature, comparaison |
| `js/encoder.js` | texte du sort → arbre (fonctionne aussi pour un sort inventé) |
| `js/versions.js` | une version par choix (options, types au choix, formes, éléments) |
| `js/entities.js` | créatures invoquées : fiche, FP, plan d'origine |
| `data/statblocks.js` | fiches des créatures invoquées (ici celle du sort de test « Call Lantern Wisp ») |
| `data/skins.js` | les formes dessinées de `Skin/type`, vectorisées |
| `js/layout.js` | programme → positions ; blocs dans des disques disjoints, réduction automatique |
| `js/describe.js` | arbre → lecture en français |
| `js/match.js` | ressemblance entre deux figures |
| `js/editor.js`, `js/guide.js`, `js/app.js` | interface |
| `data/spells.js` | sorts du SRD 5.1 + sorts de test, générés par `tools/build_data.py` |

Les sorts perso sont enregistrés dans le navigateur (localStorage). Utilisez « Exporter → Tous mes sorts (JSON) » pour les sauvegarder ou les transférer.

### Données

`data/spells.js` contient les 316 sorts du **SRD 5.1** (texte libre, CC-BY-4.0) et **16 sorts de test originaux** (`../data/test_spells.json`), communs avec Star. Un fichier local `data/spells.full.js` (jamais publié) le remplace s'il est présent.

### Outils (Node.js et Python, facultatifs)

```
python tools/build_data.py         # régénère data/spells.js (SRD + sorts de test) et, avec le CSV, data/spells.full.js
python tools/vectorize_skins.py    # régénère data/skins.js depuis Skin/type/*.png
node tools/test_spells.js [--read] # sorts de test : compris, sans chevauchement, figure unique, fiche trouvée
node tools/audit.js [--verbose]    # chevauchements, figures en double, lisibilité
node tools/peek.js "Fireball"      # affiche l'arbre encodé (toutes les versions)
node tools/sheet.js out.html "Fireball"   # planche
node tools/gallery.js out.html     # planche de tous les glyphes
```

`tools/selftest.html` pilote l'application comme un utilisateur (édition, import d'un sort…) : servir le dossier (`python -m http.server`) et ouvrir `/sceau/tools/selftest.html`.

**État (données publiées)** : 332 sorts, 370 figures, 0 chevauchement (chiffres cisterciens et arabes), 0 figure partagée par deux sorts différents, 16/16 sorts de test, 21/21 tests d'interaction.

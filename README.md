# Spell Signatures

[![Tests](https://github.com/AlexisRodenas/spell-signatures/actions/workflows/tests.yml/badge.svg)](https://github.com/AlexisRodenas/spell-signatures/actions/workflows/tests.yml)

**A generative visual language for tabletop RPG spells · Un langage visuel génératif pour les sorts de JDR**

![Signatures of Fireball, Cure Wounds, Shield and Counterspell](docs/signatures.png)

🇬🇧 [English](#english) · 🇫🇷 [Français](#français)

---

## English

Spell Signatures turns the rules of a spell into a drawn glyph that players can learn to read at the table. Every visual element encodes a game mechanic, so two spells that work alike look alike. It is a personal research project, still in progress, split into three repositories:

| Repository | What it is | Stack |
| --- | --- | --- |
| **Spell Signatures** (this one) | The desktop workshop where the language is designed: renderer, logic graph, phonetic glyphs, audits | Python, Tkinter, Matplotlib |
| [**Sceau**](https://github.com/AlexisRodenas/spell-sceau) · [demo](https://alexisrodenas.github.io/spell-sceau/) | The language rebuilt as a web app: the spell text is compiled into a program of nested blocks, drawn as SVG, then read back and identified | JavaScript, SVG |
| [**Star**](https://github.com/AlexisRodenas/spell-star) · [demo](https://alexisrodenas.github.io/spell-star/) | The Sceau's logic drawn with this workshop's look | JavaScript, SVG |

### How a signature is built

- **Core**: a rosette shows the spell level; casting time and the verbal, somatic and material components sit at fixed "hours" around it.
- **Body**: a larger circle carries the **Eye** (a ring for a ritual, a dot for concentration), with the range just after the Eye and the duration just before.
- **Veins, arteries and nerves**: the effects of the spell (damage, saving throw, conditions, healing, area…) are parsed into a semantic **logic graph**, then drawn as satellites linked to the body. The graph and the renderer are separate modules, so the drawing can change without changing the meaning.
- **Phonetic glyphs**: the spell name can be written in a constructed script built from its French pronunciation, with a decoder that reads it back.
- **Machimi**: an alchemy system that describes materials by power and form, used to design new spells and components.

### The workshop (`spell.py`)

- Browse and search spells, preview their signature and export it as PNG or SVG.
- Create your own spells and watch their signature update as you type.
- Tune line widths, sizes, colours and the glyph model.
- Audit scripts check that every spell can be drawn and that the logic graph covers its text.

### Run it

Python 3.10 or newer.

```bash
pip install pandas matplotlib pillow -r requirements.txt
python spell.py
```

`requirements.txt` holds the French phoneme engines used by the phonetic glyphs; the rest of the workshop only needs pandas, Matplotlib and Pillow.

### Tests

```bash
python tools_test_d20_geometry.py      # icosahedron geometry used by the glyphs
python tools_test_phonetic_glyphs.py   # pronunciation, glyphs and SVG export
python tools_test_machimi_v2.py        # alchemy system
python tools_test_test_spells.py       # every test spell draws a signature
```

They run on GitHub Actions at every push.

### Code layout

| File | Role |
| --- | --- |
| `spell.py` | Tkinter application: spell list, preview, spell creation, settings, export |
| `signatures_wizard_V6.py` | Matplotlib renderer: core, body, eye, veins, arteries, nerves |
| `spell_logic_graph.py` | Spell row → semantic logic graph (no drawing) |
| `spell_symbols.py` | Visual alphabet of the logic graph |
| `phonetic_glyphs.py`, `d20_geometry.py` | French phonemes → composable glyphs drawn on a d20 |
| `machimi_v2.py` | Machimi alchemy system |
| `tools_audit_*.py` | Audits: castability, coverage of the text, language rules, visuals |
| `tools_test_*.py` | Unit tests |
| `data/` | SRD 5.1 spells and test spells |
| `Skin/` | Hand-drawn shapes: damage types, symbols, digits |

### Test spells

`data/test_spells.json` holds **16 original spells, one per mechanic**: a cantrip that scales with level, ranged and melee spell attacks, every saving throw, sphere, cone, line, cube and wall, conditions, ritual, concentration, a reaction with a trigger, a bonus action, teleportation, a summoning with its own stat block, a choice of damage types, a 9th-level spell with a consumed material… The three repositories share them (Star and the Sceau keep a copy):

- here, `tools_test_test_spells.py` checks that each one draws a signature; in the workshop, pick `data/spells_test.csv` as the spell file in the settings to browse them;
- in Star and the Sceau, `node tools/test_spells.js` checks that each one is understood without fallback, has no overlapping glyph and a figure that no other spell shares.

### Versions

`main` holds the current version (V6). Earlier versions are kept as they were in archive branches, so the evolution of the project stays visible:

| Branch | Period | Main scripts | What it brought |
| --- | --- | --- | --- |
| [`archive/2025-03-prototypes`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2025-03-prototypes) | Mar → Sep 2025 | `signatures_wizard.py` to `signatures_wizard3.py` | first circles, binary encoding of the spell attributes, data cleaning scripts |
| [`archive/2025-08-spell_signature`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2025-08-spell_signature) | Apr → Aug 2025 | `signatures_wizard4.py`, `signatures_wizard_V5.py` | first Tkinter application |
| [`archive/2026-02-spell_signature-copy`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2026-02-spell_signature-copy) | Aug 2025 → Feb 2026 | `signatures_wizard_V5.py` | level figures, damage type figures, spell types and tags |
| [`archive/2026-02-spell_signature-V3`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2026-02-spell_signature-V3) | Feb 2026 | `signatures_wizard_base.py` | layer templates and motifs |
| `main` | 2026 | `signatures_wizard_V6.py` | core, body and eye, logic graph, phonetic glyphs, Machimi |

The archives keep the code, the hand-drawn figures and a few sample outputs; their spell tables are reduced to the SRD 5.1 spells.

### Data

The repository ships the 315 spells of the **SRD 5.1** (`data/spells_srd.csv`, `external_data/`) and the 16 test spells. If you own the books, put your own fuller list next to `spell.py` as `spells_with_descriptions.csv` (same columns): it is used automatically and never committed.

This work includes material taken from the System Reference Document 5.1 ("SRD 5.1") by Wizards of the Coast LLC, available at <https://dnd.wizards.com/resources/systems-reference-document>. The SRD 5.1 is licensed under the [Creative Commons Attribution 4.0 International License](https://creativecommons.org/licenses/by/4.0/legalcode). Spell types and tags are my own classification.

---

## Français

Spell Signatures transforme les règles d'un sort en un glyphe dessiné que les joueurs peuvent apprendre à lire à la table. Chaque élément visuel code une mécanique de jeu : deux sorts qui fonctionnent pareil se ressemblent. C'est un projet de recherche personnel, toujours en cours, réparti en trois dépôts :

| Dépôt | Ce que c'est | Technologies |
| --- | --- | --- |
| **Spell Signatures** (celui-ci) | L'atelier de bureau où le langage est conçu : rendu, graphe logique, glyphes phonétiques, audits | Python, Tkinter, Matplotlib |
| [**Sceau**](https://github.com/AlexisRodenas/spell-sceau) · [démo](https://alexisrodenas.github.io/spell-sceau/) | Le langage refait en application web : le texte du sort est compilé en un programme de blocs emboîtés, dessiné en SVG, puis relu et identifié | JavaScript, SVG |
| [**Star**](https://github.com/AlexisRodenas/spell-star) · [démo](https://alexisrodenas.github.io/spell-star/) | La logique du Sceau, dessinée avec le visuel de cet atelier | JavaScript, SVG |

### Comment une signature est construite

- **Cœur** : une rosace indique le niveau du sort ; le temps d'incantation et les composantes verbale, somatique et matérielle occupent des « heures » fixes autour.
- **Corps** : un cercle plus grand porte l'**Œil** (un anneau pour un rituel, un point pour la concentration), avec la portée juste après l'Œil et la durée juste avant.
- **Veines, artères et nerfs** : les effets du sort (dégâts, jet de sauvegarde, états, soins, zone…) sont analysés en un **graphe logique** sémantique, puis dessinés en satellites reliés au corps. Le graphe et le rendu sont des modules séparés : le dessin peut changer sans toucher au sens.
- **Glyphes phonétiques** : le nom du sort peut s'écrire dans une écriture inventée construite à partir de sa prononciation française, avec un décodeur qui la relit.
- **Machimi** : un système d'alchimie qui décrit les matériaux par leur puissance et leur forme, pour concevoir de nouveaux sorts et composantes.

### L'atelier (`spell.py`)

- Parcourir et rechercher les sorts, afficher leur signature et l'exporter en PNG ou SVG.
- Créer ses propres sorts et voir leur signature se mettre à jour pendant la saisie.
- Régler les épaisseurs, les tailles, les couleurs et le modèle de glyphes.
- Des scripts d'audit vérifient que chaque sort peut être dessiné et que le graphe logique couvre son texte.

### Lancer l'atelier

Python 3.10 ou plus récent.

```bash
pip install pandas matplotlib pillow -r requirements.txt
python spell.py
```

`requirements.txt` contient les moteurs de phonèmes français utilisés par les glyphes phonétiques ; le reste de l'atelier n'a besoin que de pandas, Matplotlib et Pillow.

### Tests

```bash
python tools_test_d20_geometry.py      # géométrie de l'icosaèdre utilisée par les glyphes
python tools_test_phonetic_glyphs.py   # prononciation, glyphes et export SVG
python tools_test_machimi_v2.py        # système d'alchimie
python tools_test_test_spells.py       # chaque sort de test dessine une signature
```

Ils tournent sur GitHub Actions à chaque push.

### Organisation du code

| Fichier | Rôle |
| --- | --- |
| `spell.py` | Application Tkinter : liste des sorts, aperçu, création de sorts, réglages, export |
| `signatures_wizard_V6.py` | Rendu Matplotlib : cœur, corps, œil, veines, artères, nerfs |
| `spell_logic_graph.py` | Ligne du sort → graphe logique sémantique (sans dessin) |
| `spell_symbols.py` | Alphabet visuel du graphe logique |
| `phonetic_glyphs.py`, `d20_geometry.py` | Phonèmes français → glyphes composables dessinés sur un d20 |
| `machimi_v2.py` | Système d'alchimie Machimi |
| `tools_audit_*.py` | Audits : lançabilité, couverture du texte, règles du langage, visuels |
| `tools_test_*.py` | Tests unitaires |
| `data/` | Sorts du SRD 5.1 et sorts de test |
| `Skin/` | Formes dessinées à la main : types de dégâts, symboles, chiffres |

### Sorts de test

`data/test_spells.json` contient **16 sorts originaux, un par mécanique** : un tour de magie qui monte avec le niveau, des attaques de sort à distance et au corps à corps, chaque jet de sauvegarde, sphère, cône, ligne, cube et mur, des états, un rituel, la concentration, une réaction avec déclencheur, une action bonus, une téléportation, une invocation avec sa propre fiche, un choix du type de dégâts, un sort de niveau 9 avec composante consommée… Les trois dépôts les partagent (Star et le Sceau en gardent une copie) :

- ici, `tools_test_test_spells.py` vérifie que chacun dessine une signature ; dans l'atelier, choisissez `data/spells_test.csv` comme fichier des sorts dans les paramètres pour les parcourir ;
- dans Star et le Sceau, `node tools/test_spells.js` vérifie que chacun est compris sans repli, sans glyphe qui se chevauche, avec une figure qu'aucun autre sort ne partage.

### Versions

`main` contient la version actuelle (V6). Les versions précédentes sont gardées telles quelles dans des branches d'archive, pour que l'évolution du projet reste visible :

| Branche | Période | Scripts principaux | Ce qu'elle a apporté |
| --- | --- | --- | --- |
| [`archive/2025-03-prototypes`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2025-03-prototypes) | mars → sept. 2025 | `signatures_wizard.py` à `signatures_wizard3.py` | premiers cercles, codage binaire des attributs des sorts, scripts de nettoyage des données |
| [`archive/2025-08-spell_signature`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2025-08-spell_signature) | avr. → août 2025 | `signatures_wizard4.py`, `signatures_wizard_V5.py` | première application Tkinter |
| [`archive/2026-02-spell_signature-copy`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2026-02-spell_signature-copy) | août 2025 → févr. 2026 | `signatures_wizard_V5.py` | figures de niveau, figures des types de dégâts, types et tags des sorts |
| [`archive/2026-02-spell_signature-V3`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2026-02-spell_signature-V3) | févr. 2026 | `signatures_wizard_base.py` | gabarits par calques et motifs |
| `main` | 2026 | `signatures_wizard_V6.py` | cœur, corps et œil, graphe logique, glyphes phonétiques, Machimi |

Les archives gardent le code, les figures dessinées à la main et quelques exemples de rendus ; leurs tables de sorts sont réduites aux sorts du SRD 5.1.

### Données

Le dépôt contient les 315 sorts du **SRD 5.1** (`data/spells_srd.csv`, `external_data/`) et les 16 sorts de test. Si vous possédez les livres, placez votre propre liste plus complète à côté de `spell.py` sous le nom `spells_with_descriptions.csv` (mêmes colonnes) : elle est utilisée automatiquement et n'est jamais publiée.

Ce travail inclut des éléments du System Reference Document 5.1 (« SRD 5.1 ») de Wizards of the Coast LLC, disponible sur <https://dnd.wizards.com/resources/systems-reference-document>, sous licence [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/legalcode). Les types et tags des sorts sont ma propre classification.

---

## License · Licence

Code and drawings: [MIT](LICENSE). SRD 5.1 content: CC-BY-4.0 (see above). · Code et dessins : MIT. Contenu du SRD 5.1 : CC-BY-4.0.

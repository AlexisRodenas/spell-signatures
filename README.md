# Spell Signatures

[![Tests](https://github.com/AlexisRodenas/spell-signatures/actions/workflows/tests.yml/badge.svg)](https://github.com/AlexisRodenas/spell-signatures/actions/workflows/tests.yml)

**A generative visual language for tabletop RPG spells · Un langage visuel génératif pour les sorts de JDR**

**▶ Web apps / Applications web : [Star](https://github.com/AlexisRodenas/spell-star) ([demo](https://alexisrodenas.github.io/spell-star/)) · [Sceau](https://github.com/AlexisRodenas/spell-sceau) ([demo](https://alexisrodenas.github.io/spell-sceau/))**

![Fireball, Cure Wounds, Shield, Counterspell](docs/signatures.png)

🇬🇧 [English](#english) · 🇫🇷 [Français](#français)

---

## English

Spell Signatures turns the rules of a spell into a drawn glyph that players can learn to read at the table. Every visual element encodes a game mechanic, so two spells that work alike look alike. Personal research project, work in progress, in three repositories:

- **Spell Signature V6** (this repository, `spell.py`): the original workshop in Python (Tkinter + Matplotlib); earlier versions are archived in branches (see [Versions](#versions));
- **[Sceau](https://github.com/AlexisRodenas/spell-sceau)**: the language rebuilt from scratch as a web app in vanilla JavaScript: the spell text is compiled into a program of nested blocks, drawn as an SVG figure, and the figure can be read back and identified;
- **[Star](https://github.com/AlexisRodenas/spell-star)**: the Sceau's logic with the V6 look (core, body, eye, veins and arteries).

### How a signature is built

- **Core**: a rosette that shows the spell level; casting time and the verbal / somatic / material components sit at fixed "hours" around it.
- **Body**: a larger circle carrying the **Eye** (a ring for ritual spells, a dot for concentration), with range just after the Eye and duration just before.
- **Veins, arteries and nerves**: the spell's effects (damage, saving throw, conditions, healing, area…) are parsed into a semantic **logic graph** (`spell_logic_graph.py`), then drawn as satellites linked to the body. The graph and the renderer are separate modules, so the drawing style can change without touching the meaning.
- **Phonetic glyphs**: the spell name can be written in a constructed script built from its French pronunciation (`phonetic_glyphs.py`), with a reverse decoder.
- **Machimi**: an alchemy system describing materials by power and form, used to design new spells and components (`machimi_v2.py`).

### Features of the app (`spell.py`)

- Browse and search spells, preview and export their signature as PNG or SVG.
- Create your own spells and see their signature update live.
- Settings for line widths, sizes, colours and glyph models.
- Audit scripts (`tools_audit_*.py`) check that every spell can be drawn and that the logic graph covers its text; unit tests (`tools_test_*.py`) cover the geometry, the glyphs, Machimi and the test spells.

### Versions

`main` holds the current version (V6). Earlier versions are kept as archive branches, as they were, so the evolution of the project stays visible:

| Branch | Period | Main script | What changed |
| --- | --- | --- | --- |
| [`archive/2025-03-prototypes`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2025-03-prototypes) | Mar → Sep 2025 | `signatures_wizard.py` → `signatures_wizard3.py` | first circles, binary attribute encoding, data cleaning scripts |
| [`archive/2025-08-spell_signature`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2025-08-spell_signature) | Apr → Aug 2025 | `signatures_wizard4.py`, `signatures_wizard_V5.py` | first Tkinter app (`spell.py`) |
| [`archive/2026-02-spell_signature-copy`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2026-02-spell_signature-copy) | Aug 2025 → Feb 2026 | `signatures_wizard_V5.py` | level figures, damage types and tags |
| [`archive/2026-02-spell_signature-V3`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2026-02-spell_signature-V3) | Feb 2026 | `signatures_wizard_base.py` | layer templates and motifs |
| `main` | 2026 | `signatures_wizard_V6.py` | core / body / eye, logic graph, phonetic glyphs, Machimi |

The archives only keep the code, the user-made assets and a few sample outputs; their spell data was reduced to the SRD 5.1 spells.

### Test spells

`data/test_spells.json` holds **16 original spells, one per mechanic**: cantrip with level scaling, ranged and melee spell attacks, every save, sphere / cone / line / cube / wall, conditions, ritual, concentration, reaction with a trigger, bonus action, teleportation, summoning with its own stat block, a choice of damage types, a 9th-level spell with a consumed material… They are shared by the three repositories (Star and the Sceau keep a copy) and checked by `tools_test_test_spells.py` here and by `node tools/test_spells.js` in [Star](https://github.com/AlexisRodenas/spell-star) and the [Sceau](https://github.com/AlexisRodenas/spell-sceau) (each must be understood without fallback, have no overlap and a figure that no other spell shares). In V6, load `data/spells_test.csv` from the settings to browse them.

### Run it

```bash
pip install pandas matplotlib pillow
python spell.py
```

Optional extras for the phonetic workshop and SVG skins are listed in `requirements.txt`.

```bash
python tools_test_d20_geometry.py
python tools_test_phonetic_glyphs.py
python tools_test_machimi_v2.py
python tools_test_test_spells.py
```

### Data

The repository ships the 315 spells of the **SRD 5.1** (`data/spells_srd.csv`, `external_data/`) plus the 16 test spells. If you own the books, you can put your own fuller list next to `spell.py` as `spells_with_descriptions.csv` (same columns); it is used automatically and never committed.

This work includes material taken from the System Reference Document 5.1 ("SRD 5.1") by Wizards of the Coast LLC, available at <https://dnd.wizards.com/resources/systems-reference-document>. The SRD 5.1 is licensed under the [Creative Commons Attribution 4.0 International License](https://creativecommons.org/licenses/by/4.0/legalcode). Spell types and tags are my own classification.

---

## Français

Spell Signatures transforme les règles d'un sort en un glyphe dessiné que les joueurs peuvent apprendre à lire à la table. Chaque élément visuel code une mécanique de jeu : deux sorts qui fonctionnent pareil se ressemblent. Projet de recherche personnel, en cours, en trois dépôts :

- **Spell Signature V6** (ce dépôt, `spell.py`) : l'atelier d'origine en Python (Tkinter + Matplotlib) ; les versions précédentes sont archivées dans des branches (voir [Versions](#versions-1)) ;
- **[Sceau](https://github.com/AlexisRodenas/spell-sceau)** : le langage refait de zéro en application web, en JavaScript natif : le texte du sort est compilé en un programme de blocs emboîtés, dessiné en figure SVG, et la figure peut être relue et identifiée ;
- **[Star](https://github.com/AlexisRodenas/spell-star)** : la logique du Sceau avec le visuel du V6 (cœur, corps, œil, veines et artères).

### Comment une signature est construite

- **Cœur** : une rosace qui indique le niveau du sort ; le temps d'incantation et les composantes verbale / somatique / matérielle occupent des « heures » fixes autour.
- **Corps** : un cercle plus grand qui porte l'**Œil** (un anneau pour les rituels, un point pour la concentration), avec la portée juste après l'Œil et la durée juste avant.
- **Veines, artères et nerfs** : les effets du sort (dégâts, jet de sauvegarde, états, soins, zone…) sont analysés en un **graphe logique** (`spell_logic_graph.py`), puis dessinés en satellites reliés au corps. Le graphe et le rendu sont des modules séparés : le style peut changer sans toucher au sens.
- **Glyphes phonétiques** : le nom du sort peut s'écrire dans une écriture inventée construite à partir de sa prononciation française (`phonetic_glyphs.py`), avec un décodeur inverse.
- **Machimi** : un système d'alchimie qui décrit les matériaux par leur puissance et leur forme, pour concevoir de nouveaux sorts et composantes (`machimi_v2.py`).

### Fonctionnalités de l'application (`spell.py`)

- Parcourir et rechercher les sorts, afficher et exporter leur signature en PNG ou SVG.
- Créer ses propres sorts et voir leur signature se mettre à jour en direct.
- Réglages des épaisseurs, tailles, couleurs et modèles de glyphes.
- Des scripts d'audit (`tools_audit_*.py`) vérifient que chaque sort peut être dessiné et que le graphe logique couvre son texte ; des tests unitaires (`tools_test_*.py`) couvrent la géométrie, les glyphes, Machimi et les sorts de test.

### Versions

`main` contient la version actuelle (V6). Les versions précédentes sont gardées telles quelles dans des branches d'archive, pour que l'évolution du projet reste visible :

| Branche | Période | Script principal | Ce qui a changé |
| --- | --- | --- | --- |
| [`archive/2025-03-prototypes`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2025-03-prototypes) | mars → sept. 2025 | `signatures_wizard.py` → `signatures_wizard3.py` | premiers cercles, codage binaire des attributs, scripts de nettoyage des données |
| [`archive/2025-08-spell_signature`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2025-08-spell_signature) | avr. → août 2025 | `signatures_wizard4.py`, `signatures_wizard_V5.py` | première application Tkinter (`spell.py`) |
| [`archive/2026-02-spell_signature-copy`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2026-02-spell_signature-copy) | août 2025 → févr. 2026 | `signatures_wizard_V5.py` | figures de niveau, types de dégâts et tags |
| [`archive/2026-02-spell_signature-V3`](https://github.com/AlexisRodenas/spell-signatures/tree/archive/2026-02-spell_signature-V3) | févr. 2026 | `signatures_wizard_base.py` | gabarits par calques et motifs |
| `main` | 2026 | `signatures_wizard_V6.py` | cœur / corps / œil, graphe logique, glyphes phonétiques, Machimi |

Les archives ne gardent que le code, les éléments dessinés et quelques exemples de rendus ; leurs données de sorts ont été réduites aux sorts du SRD 5.1.

### Sorts de test

`data/test_spells.json` contient **16 sorts originaux, un par mécanique** : tour de magie qui monte avec le niveau, attaques de sort à distance et au corps à corps, chaque sauvegarde, sphère / cône / ligne / cube / mur, états, rituel, concentration, réaction avec déclencheur, action bonus, téléportation, invocation avec sa propre fiche, choix du type de dégâts, sort de niveau 9 avec composante consommée… Ils servent aux trois dépôts (Star et le Sceau en gardent une copie) et sont vérifiés par `tools_test_test_spells.py` ici et par `node tools/test_spells.js` dans [Star](https://github.com/AlexisRodenas/spell-star) et le [Sceau](https://github.com/AlexisRodenas/spell-sceau) (chacun doit être compris sans repli, sans chevauchement, avec une figure qu'aucun autre sort ne partage). Dans le V6, chargez `data/spells_test.csv` depuis les paramètres pour les parcourir.

### Lancer l'application

```bash
pip install pandas matplotlib pillow
python spell.py
```

Les dépendances optionnelles (atelier phonétique, skins SVG) sont listées dans `requirements.txt`.

```bash
python tools_test_d20_geometry.py
python tools_test_phonetic_glyphs.py
python tools_test_machimi_v2.py
python tools_test_test_spells.py
```

### Données

Le dépôt contient les 315 sorts du **SRD 5.1** (`data/spells_srd.csv`, `external_data/`) ainsi que les 16 sorts de test. Si vous possédez les livres, vous pouvez placer votre propre liste plus complète à côté de `spell.py` sous le nom `spells_with_descriptions.csv` (mêmes colonnes) : elle est utilisée automatiquement et n'est jamais publiée.

Ce travail inclut des éléments du System Reference Document 5.1 (« SRD 5.1 ») de Wizards of the Coast LLC, disponible sur <https://dnd.wizards.com/resources/systems-reference-document>, sous licence [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/legalcode). Les types et tags des sorts sont ma propre classification.

## License · Licence

Code and drawings: [MIT](LICENSE). SRD 5.1 content: CC-BY-4.0 (see above).

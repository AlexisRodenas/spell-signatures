# Spell Signatures

**A generative visual language for tabletop RPG spells · Un langage visuel génératif pour les sorts de JDR**

![Fireball, Cure Wounds, Shield, Counterspell](docs/signatures.png)

🇬🇧 [English](#english) · 🇫🇷 [Français](#français)

---

## English

Spell Signatures turns the rules of a spell into a drawn glyph that players can learn to read at the table. Every visual element encodes a game mechanic, so two spells that work alike look alike. Personal research project in Python (Tkinter + Matplotlib), work in progress.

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
- Audit scripts (`tools_audit_*.py`) check that every spell can be drawn and that the logic graph covers its text; unit tests (`tools_test_*.py`) cover the geometry, the glyphs and Machimi.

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
```

### Data

The repository ships the 315 spells of the **SRD 5.1** (`data/spells_srd.csv`, `external_data/`). If you own the books, you can put your own fuller list next to `spell.py` as `spells_with_descriptions.csv` (same columns); it is used automatically and never committed.

This work includes material taken from the System Reference Document 5.1 ("SRD 5.1") by Wizards of the Coast LLC, available at <https://dnd.wizards.com/resources/systems-reference-document>. The SRD 5.1 is licensed under the [Creative Commons Attribution 4.0 International License](https://creativecommons.org/licenses/by/4.0/legalcode). Spell types and tags are my own classification.

---

## Français

Spell Signatures transforme les règles d'un sort en un glyphe dessiné que les joueurs peuvent apprendre à lire à la table. Chaque élément visuel code une mécanique de jeu : deux sorts qui fonctionnent pareil se ressemblent. Projet de recherche personnel en Python (Tkinter + Matplotlib), en cours.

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
- Des scripts d'audit (`tools_audit_*.py`) vérifient que chaque sort peut être dessiné et que le graphe logique couvre son texte ; des tests unitaires (`tools_test_*.py`) couvrent la géométrie, les glyphes et Machimi.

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
```

### Données

Le dépôt contient les 315 sorts du **SRD 5.1** (`data/spells_srd.csv`, `external_data/`). Si vous possédez les livres, vous pouvez placer votre propre liste plus complète à côté de `spell.py` sous le nom `spells_with_descriptions.csv` (mêmes colonnes) : elle est utilisée automatiquement et n'est jamais publiée.

Ce travail inclut des éléments du System Reference Document 5.1 (« SRD 5.1 ») de Wizards of the Coast LLC, disponible sur <https://dnd.wizards.com/resources/systems-reference-document>, sous licence [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/legalcode). Les types et tags des sorts sont ma propre classification.

## License · Licence

Code and drawings: [MIT](LICENSE). SRD 5.1 content: CC-BY-4.0 (see above).

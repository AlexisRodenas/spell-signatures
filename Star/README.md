# Star — the look of Spell Signatures, the logic of the Sceau

**[▶ Open Star in your browser / Ouvrir Star dans le navigateur](https://alexisrodenas.github.io/spell-signatures/Star/)**

![Star](../docs/star.png)

🇬🇧 [English](#english) · 🇫🇷 [Français](#français)

---

## English

Standalone web app: open **`index.html`** in a browser (double-click), nothing to install. `Star/` is independent from `sceau/` (it copies its logic; the Sceau stays untouched, and Star's custom spells are saved separately). The interface is in French.

- **Logic** = the Sceau's: a generic encoder that turns the spell text into a program of nested blocks (range, condition, timing, sequence, effect), one version per choice, stat blocks for summoned creatures, a reading of the figure, identification, and a block editor.
- **Look** = the one of the Python Spell Signature V6 (`signatures_wizard_V6.py`):
  - the **core**: a rosette for the level, with 12 slots like V6: casting bars at 0 · 4 · 8 o'clock and components between them (S at 2, M at 6, V at 10);
  - the **body** with its ghost points and the **eye** at noon (ring = ritual, dot = concentration); **range** right after the eye, **duration** right before;
  - the **constellation**: each block of the program is a **vein** (satellite). First-level blocks sit on the body and sub-blocks hang on **arteries**; the chain **wraps around the body** when it can, otherwise it fans outwards. Data are **organs** (beads on the edge of the veins). After a roll, **success = follow the circle, failure = leave it** (next orbit), and the outcome mark is a **nerve** on the artery. A summoned creature's **stat block** is a flower of satellites (AC, HP, speed, attacks, defences, abilities); a **die roll** has the die in the centre and its outcomes in a fan, each line carrying its values ("1", "2–6");
  - hand-drawn shapes: `Skin/type` (damage types), `Skin/symbol` and the digits of `Skin/Number`, combined the Cistercian way;
  - **few symbols**: 92 base pictograms; names (beings, things, planes, conditions) are **written in Latin** with V6's phonetic glyphs (model 3, "D20 on an edge"); verbs are operators (Ψ add, crossed Ψ remove, = become, · multiply), a bar above means the inverse; area shapes, half damage as a short line ending on **½**, time as an hourglass and its rank.

Buttons at the top: runic digits / 0-9, colour / black and white, light / dark theme, reading guide. Click a vein to enlarge it; the wheel zooms around the cursor.

The full guide is in the app ("Guide & lexique") and in [LANGAGE.md](LANGAGE.md) (French).

### Data

`data/spells.js` holds the 316 spells of the **SRD 5.1** (free text, CC-BY-4.0, see the main [README](../README.md#data)) and **16 original test spells**, one per mechanic (`../data/test_spells.json`). If `data/spells.full.js` exists (your own fuller list, built from `../DnD 5e Spells.csv` and never published), the page loads it instead; `data/statblocks.full.js` works the same way for extra stat blocks.

### Tools (Node.js and Python, optional)

```
python tools/build_data.py         # rebuild data/spells.js (SRD + test spells) and, with the CSV, data/spells.full.js
node tools/test_spells.js [--read] # test spells: understood, no overlap, unique figure, stat block found
node tools/audit.js [--verbose]    # overlaps, duplicate figures, readability
node tools/fidelity.js [--list]    # does the figure say everything the description says?
node tools/custom_test.js [--read] # homebrew spells (tools/custom_spells.js): ideas read, ambiguity, mutations
node tools/mutate.js [--list]      # changing ONE detail of the text must change the figure
node tools/sheet.js out.html "Fireball"   # sheet of figures
```

Set `SCEAU_PUBLIC=1` to run the Node tools on the published data only. `tools/selftest.html` drives the app like a user; serve the folder (`python -m http.server`) and open `/Star/tools/selftest.html`.

**Status (published data)**: 332 spells, 375 figures, **0 overlap**, **0 figure shared** by two different spells, 16/16 test spells, 32/32 interaction tests.

---

## Français

Application autonome : ouvrir **`index.html`** dans un navigateur (double-clic), rien à installer. `Star/` est indépendant de `sceau/` (copie de sa logique, le Sceau reste intact ; les sorts perso de Star sont enregistrés à part).

- **Logique** = celle du Sceau : encodeur générique, programme de blocs récursifs (portée, condition, moment, suite, effet), une version par choix, fiches des créatures invoquées, lecture, identification, éditeur de blocs.
- **Visuel** = celui du spell signature V6 (`signatures_wizard_V6.py`) :
  - le **cœur** (Core) : rosace du niveau ; 12 emplacements comme le V6 : barres d'incantation en 0 · 4 · 8, composantes entre elles (S 2 h, M 6 h, V 10 h) ;
  - le **corps** (Body) avec ses points fantômes et l'**œil** (Eye) à midi : cercle = rituel, point = concentration ; la **portée** juste après l'œil, la **durée** juste avant ;
  - la **constellation** : chaque bloc du programme est une **veine** (satellite) ; les blocs du premier niveau sont posés sur le corps, les sous-blocs s'accrochent par des **artères** — la chaîne **s'enroule autour du corps** quand c'est possible (artères en arcs, second sous-bloc sur l'orbite suivante), sinon en éventail vers l'extérieur ; les données sont des **organes** (perles sur le bord des veines) ; après un jet, **réussi = on continue le cercle, échoué = on s'en va** (orbite suivante), traits toujours pleins, la marque de l'issue est un **nerf** posé sur l'artère ; la **fiche** d'une créature invoquée est entourée de ses satellites en fleur (CA, PV, déplacement, attaques, défenses, capacités) ; un **tirage au dé** a le dé au centre et ses issues en éventail, chaque trait portant ses valeurs (« 1 », « 2–6 ») ;
  - les formes dessinées : `Skin/type` (types de dégâts), `Skin/symbol` (ft, vis, son, point, Ψ = conférer, ranged, x, carré, magie) et les chiffres `Skin/Number` (combinés à la manière cistercienne) ;
  - **peu de symboles** : 92 pictogrammes de base (contre 209) ; les noms (êtres, choses, plans, états) sont **écrits en latin** avec les glyphes phonétiques du V6 (**modèle 3 « D20 sur arête »**), sans cadre (le nom suffit) ; chaque créature = **∀ ens** (∀ « chaque » au centre, son sujet « ens » en perle sur la bordure) ; les verbes sont des opérateurs (Ψ ajouter, Ψ barré retirer, = devenir, · multiplier) ; une barre au-dessus = l'inverse ; zones : point dans un cercle = sphère, point dans un carré = cube, point · trait = ligne ou mur, cône et cylindre en volume (deux symboles ne fusionnent jamais) ; la moitié des dégâts de l'autre issue = un trait court qui finit sur **½** ; le temps = un sablier + son rang (ou des dés + le sablier) ; un seuil de caractéristique s'écrit INT = < 4.

Boutons en haut : chiffres runiques / 0-9, **Couleur / N&B**, thème clair / sombre, guide de lecture. Un clic sur une veine l'agrandit ; la molette zoome autour du curseur ; une figure zoomée se déplace en la glissant. La montée en niveau n'est pas dessinée (un sort lancé plus haut est un autre sort).

Le guide complet est dans l'app (« Guide & lexique ») et dans [LANGAGE.md](LANGAGE.md).

### Données

`data/spells.js` contient les 316 sorts du **SRD 5.1** (texte libre, CC-BY-4.0, voir le [README](../README.md#données) principal) et **16 sorts de test originaux**, un par mécanique (`../data/test_spells.json`). Si `data/spells.full.js` existe (votre liste complète, construite depuis `../DnD 5e Spells.csv` et jamais publiée), la page le charge à la place ; `data/statblocks.full.js` fonctionne de la même façon pour des fiches supplémentaires.

### Fichiers propres à Star

| Fichier | Rôle |
|---|---|
| `js/layout.js` | **la mise en page Star** : cœur (12 emplacements), corps, œil, arbre de satellites (secteurs angulaires, éventail sans croisement), fiches en fleur, perles |
| `js/render.js` | scène → SVG (cadre calculé d'après la figure) |
| `js/glyphs.js` | thèmes (papier blanc, encre noire), chiffres, dés, intervalles « 2–6 » |
| `js/lexicon.js` | lexique réduit : pictogrammes de base, glyphes déduits (`same`, `invOf` = inverse, `combo` = composé), noms écrits (`written`) ; symboles dessinés (`data/symbols.js`) |
| `js/script.js` | l'écriture : portage de `../phonetic_glyphs.py`, modèle 3 « D20 sur arête » (latin → syllabes CV/VC → d20 vu de face), blocs de syllabes |
| `data/symbols.js` | généré par `tools/import_symbols.py` depuis `../Skin/symbol/*.svg` |

Les autres fichiers (`encoder.js`, `program.js`, `versions.js`, `describe.js`, `match.js`, `editor.js`, `app.js`…) viennent du Sceau, avec le vocabulaire adapté (cœur au lieu de couronne, pétales au lieu de dents).

### Outils (Node.js et Python, facultatifs)

```
python tools/import_symbols.py     # régénère data/symbols.js depuis Skin/symbol/*.svg
python tools/vectorize_skins.py    # régénère data/skins.js depuis Skin/type/*.png
python tools/build_data.py         # régénère data/spells.js (SRD + sorts de test) et, avec le CSV, data/spells.full.js
node tools/test_spells.js [--read] # sorts de test : compris, sans chevauchement, figure unique, fiche trouvée
node tools/audit.js [--verbose]    # chevauchements, figures en double, lisibilité
node tools/fidelity.js [--list] [--only=dés,états,pieds,coup,cible,dégâts] [--spell="Flame Arrows"]
                                   # la figure dit-elle tout ce que dit la description ? (ce qui manque)
node tools/custom_test.js [--read] [nom]   # sorts maison (tools/custom_spells.js) : idées lues, ambiguïté, mutations
node tools/mutate.js [--list] [--only=dé,dégâts,jet,distance,état]
                                   # ambiguïté : changer UN détail du texte doit changer la figure
node tools/sheet.js out.html "Fireball" "Summon Beast#2"   # planche (#k = version k)
MONO=1 node tools/sheet.js out.html "Fireball"             # planche en noir et blanc
```

`SCEAU_PUBLIC=1` fait tourner les outils Node uniquement sur les données publiées. `tools/selftest.html` pilote l'application comme un utilisateur : servir le dossier (`python -m http.server`) et ouvrir `/Star/tools/selftest.html`.

**État (données publiées)** : 332 sorts, 375 figures, **0 chevauchement**, **0 figure partagée** par deux sorts différents, 16/16 sorts de test, 32/32 tests d'interaction. Avec la liste complète locale : 503 sorts, 33/33 tests d'interaction.

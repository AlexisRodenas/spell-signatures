# Le langage Sceau

Un **sceau** est une figure circulaire qui décrit un sort par sa seule forme.
Il se lit comme un **petit programme** : autour, la couronne dit comment on
lance le sort ; dedans, des **blocs emboîtés** disent ce qu'il fait. Un cercle
contient tout ce qui dépend de lui, comme une ligne de code indentée sous un
« si » ou un « pour chaque ». Comme n'importe quel bloc peut contenir n'importe
quel bloc, le langage peut décrire des sorts aussi complexes qu'on veut.

Sur les 503 sorts fournis (613 figures avec les versions), **aucune figure
n'est partagée par deux sorts** (vérifié par `tools/audit.js`). L'école de magie
ne fait pas partie du langage.

## 1. La couronne (comment on lance)

| Position | Contenu |
|---|---|
| Pourtour | une dent par niveau (0 dent + cercle pointillé = sort mineur) |
| Midi | incantation : ▶ action, ▶+ action bonus, demi-tour = réaction + glyphe du déclencheur, sablier = minute, cadran = heure ; bougie = rituel ; « ⇡ ✱ » = amélioration particulière à plus haut niveau |
| 3 h | composantes : voix, Ψ geste, bourse = matériel (en pointillés = consommé), pièce + nombre = coût en po |
| 6 h | portée : ⊙ personnelle, ⊙\| contact, → + nombre (pieds), → + nombre + borne (miles), → + œil (vue), → + ∞ |
| 9 h | durée : losange pointé = concentration ; –•– instantanée ; nombre + unité ; ∞ jusqu'à dissipation |

## 2. Les blocs (ce que fait le sort)

| Bloc | Forme | Ce qu'il dit |
|---|---|---|
| **Portée** | cercle simple ; inscription en haut du bord | *pour qui* vaut ce qu'il contient : des cibles (nombre, type, filtres œil / ✓ / entonnoir), les créatures d'une **zone** (origine, »» si elle vous suit, forme, dimensions), vous, ou la créature invoquée ; restrictions : ≤ taille, ♥ ≤ PV, écart entre cibles, **crochets barrés** + êtres non affectés, ⇡ cibles en plus par niveau |
| **Condition** | cercle coupé en deux ; sur le bord [marque] [jet] [marque] | le jet (hexagone = sauvegarde, carré = test, viseur = attaque ; rayon plein = caractéristique ; ⇈/⇊ + êtres avantagés ou désavantagés). **À gauche** : si la cible rate (hexagone plein) ou si l'attaque touche (viseur plein). **À droite** : si elle réussit (hexagone coché) ou si l'attaque rate (viseur barré). Si une seule issue a un effet, le cercle n'est pas coupé et ne porte que la marque de cette issue. |
| **Moment** | double cercle avec une flèche d'entrée | *quand* ce qu'il contient se produit : ●── début de son tour, ──● fin de son tour (suivi de ↻ = à chaque tour), flèche qui entre = entrée dans la zone, viseur plein = prochain coup au but, ▶ ↻ = par une action à chacun de vos tours, ──\| = fin du sort |
| **Suite** | cercle pointillé, blocs reliés par des flèches | dans l'ordre |
| **Effet** | cellule (feuille) | voir § 3 |

Les blocs d'un même niveau sont rangés côte à côte ; le plus riche reçoit le
plus de place. Rien ne se chevauche : chaque bloc est dessiné dans son propre
disque, ses inscriptions restent sur son bord. Dans l'application, **un clic
sur un cercle l'agrandit** (zoom), un nouveau clic remonte d'un niveau.

## 3. L'effet (la feuille)

```
               quantité
  verbe         OBJET        pour qui / plan d'origine
              durée propre
```

- **Verbe** (23) : ⊖ infliger / réduire, ⊕ conférer / augmenter, cadenas =
  imposer un état, ✕ mettre fin, boucliers = résistance / immunité /
  vulnérabilité, ⇈ ⇊ avantage / désavantage, ⊘ empêcher, repousser, attirer,
  téléporter, déplacer, invoquer, bannir, créer, transformer, percevoir,
  communiquer, contrôler, lancer un sort, effet particulier. Sans objet, le
  verbe occupe le centre.
- **Objet** : énergies (les 13 types de dégâts, avec **tes formes de
  `Skin/type`**), états, attributs, êtres, plans, choses et notions, jets.
- **Quantité** : nombre de dés avant la forme du dé (« 8 □ » = 8d6), « 3 × »,
  opérateurs (= devient, ≤ jusqu'à, ½ la moitié de, × fois), « + ⬡• » = votre
  modificateur d'incantation, « + dent » = le niveau du sort, lanterne en
  pointillés = lumière faible ; « ⇡ » = ce qui augmente par niveau
  d'emplacement (trois points sous le chevron = niveaux 5, 11 et 17).
- **Créature appelée** (Conjure) : en haut nombre × épées croisées ≤ FP, au
  centre son type, à droite son plan d'origine.
- **Créature invoquée avec fiche** (Summon) : la cellule devient sa fiche —
  identité (type, taille, plan), CA et PV, déplacements et sens, attaques
  (« ½ dent × » = moitié du niveau du sort), résistances et immunités,
  capacités.

**Plans** : double anneau (= un monde) + marque intérieure — matériel, Féerie,
Gisombre, plans élémentaires (△ feu, ▽ eau, △ barré air, ▽ barré terre),
Supérieurs, Inférieurs, Éthéré, Astral, Royaume lointain, autre plan.
**Tailles** : un carré plein qui grandit dans son cadre.

## 4. Les nombres

Chiffres **cisterciens** : une hampe ; unités en haut à droite, dizaines en haut
à gauche, centaines en bas à droite, milliers en bas à gauche ; une fraction
s'écrit avec deux petits nombres de part et d'autre d'une barre. Dés : d4
triangle, d6 carré, d8 losange, d10 cerf-volant, d12 pentagone, d20 hexagone.

## 5. Règles implicites

- Un nombre égal à 1 n'est pas écrit.
- Un emplacement vide signifie « rien » (pas de restriction, pas d'effet pour
  cette issue…).
- Un sort qui laisse un choix (option, type, forme, élément) a **une figure par
  choix** (boutons « Versions »).

## 6. Exemple : Hold Person

```
Portée : 1 humanoïde que vous voyez (+1 par niveau)
  Condition : sauvegarde de Sagesse
    si la cible échoue :
      Effet : impose paralysé
      Moment : à la fin de chacun de ses tours
        Condition : sauvegarde de Sagesse
          si la cible réussit :
            Effet : met fin à paralysé
```

C'est exactement ce que montre la lecture à droite de l'application, et ce que
l'on construit dans l'éditeur de blocs.

## 7. Étendre le langage

- **Nouveau sort** : « Sort depuis un texte » (même encodeur que pour tous les
  sorts), ou l'éditeur de blocs (ajouter, déplacer, envelopper dans…).
- **Nouvelle créature à fiche** : `data/statblocks.js`, ou coller son bloc de
  statistiques dans le texte du sort.
- **Nouveau concept** : une entrée dans `js/lexicon.js` ; une forme dans
  `Skin/type/<nom>.png` vectorisée par `tools/vectorize_skins.py` remplace le
  glyphe de même nom.
- **Nouvelle tournure de texte** : une règle dans `js/encoder.js` (jamais une
  exception propre à un sort). La structure en blocs est produite par
  `js/program.js` à partir de ce que l'encodeur a compris.

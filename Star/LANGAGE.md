# Le langage Star

Une figure **Star** décrit un sort par sa seule forme. Elle reprend le **visuel
du spell signature** (cœur, corps, œil, veines, artères, organes, nerfs) et la
**logique du Sceau** : le sort est un petit programme de blocs, qui peuvent
s'emboîter à l'infini.

Sur les 503 sorts fournis (613 figures avec les versions), **aucune figure
n'est partagée par deux sorts** et rien ne se chevauche (vérifié par
`tools/audit.js`). L'école de magie ne fait pas partie du langage.

**Peu de symboles.** Star n'a que **92 pictogrammes de base** (dont les 14
formes de types de dégâts et les symboles de l'utilisateur) ; 29 glyphes se
**déduisent d'une règle** (barre d'inverse, rang du sablier, zones composées…)
et 83 noms (êtres, choses, plans, états) sont **écrits** avec les glyphes
phonétiques du spell signature (section 4). Avant : 209 pictogrammes.

## 1. Le cœur (ce qui ne change pas la logique)

Comme dans le spell signature, le bord du cœur a **12 emplacements** (0 = midi,
puis dans le sens horaire, comme une horloge).

| Où | Contenu |
|---|---|
| Dedans | **rosace** : un pétale par niveau (niveau 1 = un ovale ; rosace vide = sort mineur) |
| 0 · 4 · 8 | **barres** d'incantation : réaction = la barre de midi ; action bonus = les barres de 4 h et 8 h ; action = les trois. Sinon, des perles à midi (nombre + sablier de rang : minute, heure…) |
| 2 h | **S** somatique (main) |
| 6 h | **M** matérielle (bourse ; en pointillés = consommée), suivie de son coût (nombre + pièce) |
| 10 h | **V** verbale (son) |
| après midi | le déclencheur d'une réaction |

Une composante absente laisse son emplacement vide (point gris). Si des perles
se touchent, toutes les perles du cœur rapetissent : elles ne se chevauchent
jamais.

## 2. Le corps et l'œil

Le **corps** est l'anneau qui porte la constellation ; ses points gris sont les
emplacements fantômes du spell signature. L'**œil**, à midi sur le corps, porte
un **cercle** si le sort est un rituel et un **point** s'il demande la
concentration. Sur le corps, de part et d'autre de l'œil :

| Où | Contenu |
|---|---|
| juste après l'œil (sens horaire) | **portée** : ⊙ personnelle, contact, ft (ton symbole) + nombre de pieds, + borne (miles), + vis (vue), + ∞ |
| juste avant l'œil | **durée** : 0 + sablier = instantanée ; nombre + sablier de rang ; ∞ jusqu'à dissipation |

Lu dans le sens horaire depuis l'œil : la portée, puis la constellation, puis
la durée.

## 3. La constellation : les veines

Chaque bloc du programme est une **veine** (un satellite). Les blocs du premier
niveau sont **posés sur le corps** ; chaque sous-bloc s'accroche à son parent
par une **artère**.

**La chaîne s'enroule autour du corps** quand c'est possible : chaque veine suit
la précédente sur la même orbite, dans le sens horaire, reliée par une artère en
**arc** (sur le corps, l'artère remplace le trait du corps) ; un second
sous-bloc monte sur l'**orbite suivante**, juste au-dessus de sa veine, et
continue à tourner. Après un jet, **la place dit l'issue** : **réussi = on
continue le cercle**, **échoué = on s'en va** vers l'orbite suivante (voir
« Issues d'une condition »). Les arcs s'allongent pour que la chaîne couvre
environ la moitié du tour. Quand ce n'est pas possible (fiche d'invocation,
bloc à trois sous-blocs ou plus, plusieurs suites d'une réussite, pas la
place, **tirage au dé**), les sous-blocs s'accrochent **en éventail** vers l'extérieur.

Le **centre** d'une veine dit
l'essentiel ; les **organes** (perles sur son bord) donnent le détail, une
donnée par perle, **lues dans le sens horaire en partant du côté du cœur**
(c'est-à-dire de l'artère qui arrive).

| Bloc | Forme | Centre | Perles |
|---|---|---|---|
| **Portée** | cercle plein (bleu) | *pour qui* : cibles (« ens » = une créature, ou son type écrit), vous, la créature invoquée ; chaque créature de la zone = **∀ seul au centre**, son sujet (« ens », « humanus »…) est la **première perle** de la bordure | le sujet du ∀, nombre, zone (origine, flèche si elle vous suit, forme, puis ses dimensions), filtres (vis, ✓, entonnoir), ≤ taille, ♥ ≤ PV, écart, seuil de caractéristique (**INT = < 4** ; la caractéristique barrée = « sauf » celles-là), êtres non affectés **barrés** |
| **Condition** | cercle épais (rouge), sans entaille : l'issue se lit à la place de la veine suivante | le jet : hexagone = sauvegarde, carré = test, viseur = attaque ; le rayon plein = la caractéristique | ⇈ (ou ⇈ barré = désavantage) + ce qui est avantagé |
| **Tirage** | le même cercle rouge ; ses issues partent **en éventail**, chacune sur son trait | le **dé** qu'on lance (losange = d8 ; « 2 » devant = deux dés) | — ; le **nerf** de chaque trait porte les valeurs du dé qui y mènent (« 1 », « 2–6 ») |
| **Moment** | double cercle (vert) | *quand* : ●── début de son tour, ●── barré = fin de son tour (↻ = à chaque tour), entrée dans la zone, coup au but (viseur), « quand une créature la touche » (contre + viseur ; ce qui suit vise l'attaquant), « quand elle subit des dégâts » (éclat + cœur), « par son action, pour se libérer » (▶ seul, puis le test qui libère), « quand elle se déplace » (flèche de déplacement), « quand elle lance un sort » (baguette), ▶ ↻ action à chacun de vos tours, ──\| fin du sort | la précision d'un déplacement : ✓ volontairement, ≥ N pieds (au moins), ↻ N (tous les N pieds parcourus) |
| **Suite** | cercle pointillé | — | ses blocs s'enchaînent dans l'ordre des **flèches** |
| **Effet** | cercle fin | l'**objet** | verbe, quantité, durée propre (nombre + sablier, ou **dés + sablier** : 3 □ ⧗ = 3d6 minutes), pour qui / plan d'origine |
| **Fiche** (créature invoquée) | cercle double (violet) | le type de créature | verbe, taille, plan d'origine ; sa fiche est faite de **satellites** (cercles fins violets) |

**Couleurs** (bouton **N&B** : tout à l'encre). Portée bleu, condition rouge,
moment vert, suite gris, effet orange, fiche violet ; une veine colore ses
perles, les glyphes qui n'ont pas de couleur propre et les artères qui en
partent (le nerf d'une issue a la couleur de sa condition). Dans le cœur :
rosace dorée, incantation brune, composantes sarcelle ; sur le corps : portée
framboise, durée verte.

**Issues d'une condition.** La logique : **réussi = on continue le cercle,
échoué = on s'en va.**
- **réussi** — la cible réussit sa sauvegarde ou son test (hexagone coché),
  l'attaque touche (viseur plein) : la suite **continue le cercle**, sur la
  même orbite, dans le sens horaire, reliée par un arc ;
- **échoué** — la cible rate (hexagone coché **barré** : l'inverse de
  réussir), l'attaque rate (viseur plein barré) : la suite **s'en va** sur
  l'orbite suivante, juste au-dessus du jet ; plusieurs suites d'un échec s'y
  rangent côte à côte, chacune reliée au jet.

Les artères sont toujours **pleines** (pas de pointillés) et chacune porte un
**nerf** (une perle sur l'artère) avec la marque de l'issue. Une issue sans
effet n'a pas d'artère.

**La moitié des dégâts : ½ au bout du trait.** Quand une issue n'est que la
moitié des dégâts de l'autre (« Fireball : la moitié si la cible réussit »), elle
n'a pas de satellite : son trait est **court** et finit sur une perle **½** (à sa
place habituelle : en continuant le cercle pour « réussi »). Règle de lecture :
½ au bout d'un trait = **les dégâts de l'autre issue, divisés par deux, et rien
d'autre** (pas d'état, pas de poussée : Thunderwave). Si l'issue divisée garde
autre chose (« la moitié et elle est quand même repoussée »), elle est dessinée
en entier. En éventail (figure qui ne s'enroule pas), la réussite
vient en premier dans le sens horaire ; la lecture et l'éditeur suivent le même
ordre (réussi, puis échoué).

### L'effet

- **Verbe = opérateur** : **Ψ ajouter** (ton symbole « grant » : soins, bonus,
  un état), **Ψ barré retirer** (dégâts, fin d'un état ou d'un sort), **=
  devenir** (transformer), **· multiplier** (ton symbole « x ») : · ½ =
  résistance, · 0 = immunité ou empêcher, · 2 = vulnérabilité. Les autres :
  ⇈ avantage (barré = désavantage), repousser (barré = attirer), téléporter,
  déplacer, invoquer (barré = bannir), créer, percevoir, communiquer, contrôler,
  lancer un sort, effet particulier. Sans objet, le verbe occupe le centre.
- **Objet** : énergies (les 13 types de dégâts, avec **tes formes de
  `Skin/type`**), attributs, jets, magie et terre (tes symboles), ou un **nom
  écrit** (état, être, chose).
- **Quantité** : nombre de dés puis la forme du dé (« 8 □ » = 8d6), « 3 · »
  (fois), opérateurs (= devient, ≤ jusqu'à, « · ½ » à la fin = la moitié),
  « + ⬡• » = votre modificateur d'incantation, « + niveau » = le niveau du sort,
  obscura (la pénombre) = lumière faible.
- **Créature appelée** (Conjure) : nombre × épées croisées ≤ FP, taille, son
  type au centre, son plan d'origine.
- **Créature invoquée avec fiche** (Summon) : la veine devient une **fiche**
  (cercle double) qui dit qui est la créature (type au centre ; taille, plan en
  perles). Ses **satellites** l'entourent en fleur, du côté opposé au cœur, lus
  dans le sens horaire ; chacun porte au centre le mot-clé de sa ligne et en
  perles le détail : **CA** (cuirasse ; nombre, + niveau), **PV** (cœur ;
  nombre), **déplacement** (» ; vitesse, vol, nage, escalade,
  fouissement, vision dans le noir, télépathie), **une attaque par satellite**
  (corps à corps ou à distance ; « ½ niveau · » = moitié du niveau du sort, dés,
  bonus, type de dégâts), **résistances** (· ½), **immunités** (· 0), **une
  capacité par satellite** (verbe au centre).

**Tailles** : un carré plein qui grandit dans son cadre.
**Pointillés** = affaibli ou temporaire (PV temporaires, composante consommée).

### Les zones

Le point (ton symbole, un petit anneau) marque l'origine ; les nombres suivent
la forme, dans l'ordre de ses dimensions. **Pas de fusion** : deux symboles
d'un même glyphe ne se touchent jamais (le point est dans la forme, ou à côté,
séparé par un vide).

| Zone | Dessin | Nombres |
|---|---|---|
| sphère | point dans un cercle (tous les points à moins de n du centre) | rayon |
| cube | point dans un carré | arête |
| cône | un cône dessiné en volume : la pointe (l'origine) à gauche, l'ouverture (ellipse) à droite | longueur |
| ligne | point · trait couché, séparés (la ligne part du point) | longueur, largeur |
| cylindre | un cylindre dessiné en volume | rayon, hauteur |
| surface | carré seul | côté |
| mur | point · trait debout, séparés (le mur se dresse) | longueur, épaisseur, hauteur |

### L'inverse

Une **barre au-dessus** d'un glyphe (comme Ā en logique) donne son contraire :
échouer = réussir barré, rater = toucher barré, désavantage, retirer, attirer,
bannir, fin du tour. Dans une portée, un être barré = « sauf » cet être.

### Le temps

Un seul **sablier** ; son **rang** (nombre de points à côté) donne l'unité :
round (aucun point), minute (1), heure (2), jour (3), année (4). « 0 sablier » =
instantané ; ∞ = sans limite.

## 4. L'écriture des noms

Les **êtres**, les **choses**, les **plans** et les **états** n'ont pas de
pictogramme : leur nom est **écrit en latin** avec les glyphes phonétiques du
spell signature V6 (`../phonetic_glyphs.py`, **modèle 3 « D20 sur arête »**,
porté dans `js/script.js`).

- Le dessin : un d20 posé sur une arête, vu de face (projection exacte de
  `../d20_geometry.py`) — un hexagone à base plate et ses arêtes intérieures.
- Un glyphe = une **syllabe** : la **voyelle** = des arêtes voisines du contour
  (6 arêtes, tracées d'un seul tenant) ; la **consonne** = des traits
  intérieurs (5 traits : le trait central et quatre chevrons) ; voyelle puis
  consonne (VC) = un **petit cercle au centre** du d20 (il ne prend pas de
  place au-dessus, comme l'ancien chevron : les glyphes sont plus grands). Les
  masques (quels traits pour quel son) sont ceux du V6. Le trait est épais.
- Les syllabes d'un mot forment un **bloc** (comme une syllabe coréenne ou un
  bloc maya), lu de gauche à droite puis de haut en bas.
- La lecture du latin est régulière : qu = kw, ph = f, th = t, ch = c = k,
  v = w, y = i, x = ks ; ae, oe, au, eu, ei, ui sont une seule voyelle.
- **Pas de cadre : le nom suffit.** « ens » = une créature quelconque,
  « orbis » = un autre plan ; **∀** « chaque » se met devant le nom :
  ∀ ens = chaque créature, ∀ humanus = chaque humanoïde (dans une portée, le ∀
  est au centre et son sujet en perle sur la bordure). Deux noms ne s'écrivent jamais
  pareil (fata = fée mais silva = Féerie ; aqua = l'eau mais mare = le plan de
  l'Eau ; lux = lumière mais obscura = lumière faible).
- Dans une perle, un nom écrit a une perle plus grande (×1,5).
- Un nom précis s'écrit de même (homo = humain, elfus = elfe, nanus = nain) ;
  un nom absent du dictionnaire s'écrit tel qu'il se prononce.
- La lecture de l'app rappelle, sous la figure, les noms écrits et leur sens.
- **Au survol**, chaque glyphe de la figure dit son sens exact à cet endroit
  (« rayon : 20 pieds », « « rigidus » = paralysé », « lien : si la cible
  réussit (on continue le cercle) »…) ; sa ligne de lecture se détaille glyphe par glyphe.

Mots choisis (courts, pour rester lisibles) : ens (créature), humanus, bestia, mortuus, daemon,
caeles, fata, elementa, machina, aberratio, draco, gigas, monstrum, limus,
planta, anima, cadaver, duplex, equus, manus ; res (objet), arma, porta,
laqueus, sagitta (munitions), mens, lingua, memoria, vita, fraus, futurum, oculus, lux, obscura, tenebrae,
nubes, aqua, ventus, tela, murus, aspera, imago, sonus, cibus, domus, saeptum,
dirae, morbus, locus ; orbis (autre plan), mundus, silva (Féerie), umbra, ignis, mare, aer, terra,
superi, inferi, aether, astrum, remotum ; caecus, captus, surdus, pavor,
tentus, iners, invisus, rigidus, lapis, venenum, pronus, ligatus, stupor,
sopor, lassus.

Le modèle 3 n'a ni hampe ni rayons : ses 23 consonnes et 22 voyelles sont
toutes distinctes, sans la correction que demandait le modèle 1 (où des rayons
se cachaient derrière la hampe).

## 5. Les nombres

**Tes chiffres** (`Skin/Number`), combinés comme les chiffres cisterciens : une
hampe ; unités en haut à droite, dizaines en haut à gauche (retournées),
centaines en bas à droite, milliers en bas à gauche ; une fraction s'écrit avec
deux petits nombres de part et d'autre d'une barre. Dés : d4 triangle, d6 carré,
d8 losange, d10 cerf-volant, d12 pentagone, d20 hexagone.

### Ajouts du 2026-11-19 (sorts maison et officiels)

- **Un jet par effet** : un effet qui demande une autre sauvegarde que celle du
  sort (« must succeed on a Strength saving throw or become restrained ») a
  son propre cercle de condition ; s'il suit l'échec du premier jet, il se place
  dans sa branche « échoue ».
- **Se libérer** : « can use its action to make a Strength check… » = moment
  ▶ (son action) → test → réussi : fin de l'état.
- **Réussi / raté d'office** : le jet suivi de **∞** (« your spell attacks
  automatically hit », « automatically fails Dexterity saving throws »).
- **Sortir** = entrer barré (l'inverse) : « creatures can't enter or leave it »
  = empêche entrer et sortir.
- **Âge** : « aetas » + années (« age 10 years »).
- **Plusieurs zones** : « jusqu'à 4 × » devant la forme (« at up to four
  different points ») ; **plusieurs créations** : « 2 × » (deux portails).
- **Rebond** : « then leaps to up to three other creatures within 30 feet of the
  first » = jusqu'à 4 cibles, 30 pieds au plus entre elles.
- **Partager les dégâts** : « quand elle subit des dégâts » → résistance pour
  elle, la moitié pour vous.
- **Ce qui vous revient si le sort réussit** (« and you regain hit points equal
  to half… ») se place dans la branche de réussite, dans un cercle « pour vous ».
- **Charger** : « the damage increases by 2d10 » à chaque action = Ψ dégâts 2d10.
- **Déplacer ce que le sort a créé** (sa zone, sa lame, ses lumières) : hors de
  la portée des cibles.
- Fiches d'invocation **écrites en prose** (« AC 15, 40 hit points, a walking
  speed of 20 feet ») : lues comme une fiche.

### Sorts complexes : des conditions comme dans un programme

- **Condition « si … » sur un fait** (pas un jet) : le même cercle de condition
  (rouge), avec au centre le fait testé ; ses issues sont **⊤ vrai** (on
  continue le cercle) et **⊤ barré faux / sinon** (on s'en va) :
  - cœur ≤ N = « si elle a N points de vie ou moins » ;
  - cœur = 0 = « si ses points de vie tombent à 0 » (Disintegrate) ;
  - cœur < PV max = « s'il lui manque des points de vie » (Toll the Dead) ;
  - un nom écrit (mortuus…) = « si c'est un mort-vivant » ;
  - un état (ou plusieurs) = « si elle est déjà charmée (ou effrayée) » ;
  - N × échoue / N × réussit = un **compteur** (« au bout de 3 échecs »).
- **Cascade « si … sinon si … sinon »** : les conditions s'imbriquent dans la
  branche « sinon » de la précédente (Divine Word : ≤ 20 tue, sinon ≤ 30…).
- **« à la place »** : l'effet de base passe dans la branche « sinon ».
- **Compteurs** (Flesh to Stone) : dans le jet répété à chaque tour, « au bout
  de 3 échecs → pétrifié » d'un côté, « au bout de 3 réussites → fin du sort »
  de l'autre.
- **Autour de la cible** : « each creature within 10 feet of the target »,
  « a different creature within 5 feet of it » = une portée centrée sur une
  créature, dans la branche du coup au but (ou à part si « hit or miss » ; avec
  son propre jet si ces créatures font une sauvegarde).
- **Un effet qui dépend d'un état** (« While restrained by this spell, the
  target takes 1d6… ») se range là où cet état est imposé ; « se libérer » et
  le jet répété aussi.
- **Pas de jet au lancement** : quand la première sauvegarde n'a lieu qu'à un
  moment donné (Searing Smite, Power Word Stun), rien n'est mis sous un jet
  initial.
- **Renvois et plafonds** : « la moitié des dégâts infligés » = · ½ éclat ;
  « to a maximum of 12d10 » = ≤ 12d10.

### Ajouts du 2026-11-20

- **Tirage au dé** (« roll a d8 to determine… », un tableau « 1. … », « 2-6 … »,
  ou une liste de mots dans l'ordre) : un cercle rouge dont le centre est **le
  dé qu'on lance** ; ses issues partent **en éventail**, chacune sur son
  propre trait relié à l'effet, et le **nerf** du trait porte les valeurs du
  dé qui y mènent (comme le nerf d'une issue de jet) : « 1 », ou un
  intervalle « 2–6 » (deux nombres reliés par un tiret). Une valeur sans trait
  ne fait rien (Confusion, 9–10 : elle agit normalement).
  - Tiré au lancement, chaque ligne garde le jet du sort (Prismatic Spray :
    chaque rayon a sa sauvegarde de Dextérité) ; tiré plus tard (« at the start
    of each of its turns ») ou après l'issue du jet (« On a failed save, roll a
    d6 », le type de dégâts de Chaos Bolt), le tirage se place dans la branche
    de cette issue.
  - Seuil en ligne : « Roll a d20… On a roll of 11 or higher, … » = une seule
    issue « 11–20 » (Blink, Slow).
  - **Relancer le tirage** : le dé dans une boucle, « 2 × » et les valeurs
    gardées (« Roll twice more, rerolling any 8 » = 2 × 1–7).
- **Seuil de caractéristique** : la caractéristique (la rose et son rayon),
  puis « = », puis « < » (ou « > »), puis le nombre : **INT = < 4** =
  « Intelligence 4 ou moins ». Dans une portée, la caractéristique **barrée** =
  « sauf » ces créatures (Tasha's Hideous Laughter, Psychic Scream) ; non
  barrée = seulement elles (Awaken) ; au centre d'une condition « si … » (Find
  Steed : si INT = < 5 → INT = 6). Une valeur fixée s'écrit de même : « INT
  CHA » au centre, « = » et « 1 » en perles (Feeblemind).
- **Durée en dés** : les dés puis le sablier de rang (« for 3d6 minutes » =
  3 □ ⧗¹ ; Infernal Calling, Wish, « stunned for 1d4 rounds »).
- **Déplacements** :
  - moment « **quand elle se déplace** » (la flèche de déplacement) avec, en
    perles, ✓ = volontairement, ≥ N = d'au moins N pieds, ↻ N = à chaque fois
    qu'elle parcourt N pieds (Booming Blade, Spike Growth) ;
  - moment « **quand elle lance un sort** » (la baguette ; Slow) ;
  - déplacer **au hasard** (« sors », écrit) : Confusion, Infestation ;
  - **fuir** (« must move away from you ») = repousser de toute sa vitesse
    (Fear, Eyebite, Dissonant Whispers) ;
  - **coût du déplacement** (« must spend 4 feet of movement for every 1 foot »)
    = vitesse · ¼ (Plant Growth, Wall of Thorns, Wall of Sand, Transmute Rock) ;
  - « ne provoque pas d'attaque d'opportunité » = · 0 « occasio ».
- **Lisibilité de l'écriture** : le centre d'une veine est rempli dans le
  **rectangle inscrit** qui donne les plus grands glyphes (un nom de deux
  syllabes est 2,2 fois plus large que haut : couché, il gagne près d'un tiers) ;
  plusieurs noms se rangent en **grille** ; une perle qui porte un nom écrit est
  ×1,9 ; une veine dont une syllabe resterait petite **grandit** (au plus ×1,7 ;
  autour du corps, seules les orbites extérieures grandissent, pour garder
  l'enroulement). Syllabe médiane 22,4 → 24,6 ‰ de la figure, 10 % sous
  15,1 ‰ (12,1 avant).

## 6. Règles implicites

- **La montée en niveau n'est pas dessinée** : un sort lancé à plus haut niveau
  est un autre sort, plus puissant (par exemple un dé de plus = un niveau de
  plus ; changer de type de dégâts ne change pas le niveau).
- Un nombre égal à 1 n'est pas écrit.
- Un emplacement vide signifie « rien » (pas de restriction, pas d'effet pour
  cette issue…).
- Un sort qui laisse un choix (option, type, forme, élément) a **une figure par
  choix** (boutons « Versions »).

## 7. Exemple : Hold Person

```
Portée : 1 humanoïde que vous voyez                     ← veine bleue sur le corps, « humanus »
  Condition : sauvegarde de Sagesse                       ← veine rouge sur le corps
    si la cible réussit : rien.                           ← (rien ne continue le cercle)
    si la cible échoue :                                  ← on s'en va : orbite suivante, nerf « ✓ barré »
      Effet : impose paralysé                             ← « rigidus », perle Ψ
      Moment : à la fin de chacun de ses tours           ← à côté, veine verte : ●── barré, ↻
        Condition : sauvegarde de Sagesse                 ← arc sur la même orbite
          si la cible réussit :                           ← on continue le cercle : arc, nerf ✓
            Effet : met fin à paralysé                    ← « rigidus », perle Ψ barré
          si la cible échoue : rien.
```

Dans le cœur : rosace à 2 pétales (niveau 2), 3 barres en 0, 4 et 8 (1 action),
main à 2 h, bourse à 6 h, son à 10 h (S, M, V). Sur le corps : l'œil porte un
point (concentration) ; juste après, ft 60 (portée) ; juste avant, sablier
de rang 1 (1 minute).

## 8. Étendre le langage

- **Nouveau sort** : « Sort depuis un texte » (même encodeur que pour tous les
  sorts), ou l'éditeur de blocs (ajouter, déplacer, envelopper dans…).
- **Nouvelle créature à fiche** : `data/statblocks.js`, ou coller son bloc de
  statistiques dans le texte du sort.
- **Nouveau nom** (être, chose, plan, état) : une ligne
  `written('id', 'being', 'nom français', 'latinus')` dans `js/lexicon.js`.
- **Nouveau concept** : une entrée dans `js/lexicon.js` (de préférence par une
  règle : `same`, `invOf` ou `combo`) ; une forme dans
  `Skin/type/<nom>.png` (vectorisée par `tools/vectorize_skins.py`) ou un symbole
  dans `Skin/symbol/<nom>.svg` (table `MAP` de `tools/import_symbols.py`)
  remplace le glyphe de même sens.
- **Nouvelle tournure de texte** : une règle dans `js/encoder.js` (jamais une
  exception propre à un sort). La structure en blocs est produite par
  `js/program.js` à partir de ce que l'encodeur a compris ; la figure par
  `js/layout.js`.

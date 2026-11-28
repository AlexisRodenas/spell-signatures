/* Star — lexique : chaque concept du langage, son nom français et son glyphe.
 *
 * Ajouter un concept = ajouter une entrée ici (aucun code ailleurs à modifier).
 * Un glyphe est une liste de tracés dans une boîte [-50, 50]² :
 *   S trait · F plein · D pointillés · K évidé (couleur du fond) · W trait fin
 *
 * Star : le moins possible de pictogrammes à apprendre.
 *   - Les NOMS (êtres, choses, plans, états) ne sont pas dessinés : ils sont
 *     ÉCRITS en latin avec les glyphes phonétiques du V6 (js/script.js), dans
 *     un cadre qui dit la catégorie. Cadre vide = n'importe lequel.
 *   - Les verbes sont des OPÉRATEURS : Ψ ajouter, = devenir, · multiplier.
 *   - L'INVERSE d'un glyphe est ce glyphe surmonté d'une barre (Ā) :
 *     retirer = Ψ barré, échec = réussite barrée, désavantage = avantage barré…
 *   - Les zones sont composées de formes simples (point, cercle, carré, segment).
 *   - Le temps : un sablier + son rang (round, minute, heure, jour, année).
 * Un glyphe composé est décrit par `same` (même dessin qu'un autre), `invOf`
 * (inverse d'un autre) ou `combo` (sous-glyphes placés dans la boîte) ; il est
 * résolu à l'affichage, après les symboles de l'utilisateur.
 */
(function (root) {
  'use strict';
  const SC = root.SC;
  const p = SC.P;
  const { S, F, D, K, W } = SC.part;

  const LEX = (SC.lex = { items: {}, order: [], cats: {} });

  LEX.cats = {
    school: { fr: 'Écoles', color: null },
    time: { fr: 'Temps & incantation', color: null },
    comp: { fr: 'Composantes', color: null },
    range: { fr: 'Portée', color: null },
    roll: { fr: 'Jets', color: null },
    verb: { fr: 'Verbes (ce que fait la clause)', color: null },
    energy: { fr: 'Énergies (types de dégâts)', color: null },
    cond: { fr: 'États (écrits)', color: '#7b3fa0' },
    stat: { fr: 'Attributs', color: '#1f6fa8' },
    being: { fr: 'Êtres (écrits)', color: '#8a5a2b' },
    plane: { fr: 'Plans d’existence (écrits)', color: '#5b4a9e' },
    size: { fr: 'Tailles', color: null },
    thing: { fr: 'Choses & notions (écrites)', color: '#177e6e' },
    area: { fr: 'Zones', color: null },
    filter: { fr: 'Filtres de cible', color: null },
    mark: { fr: 'Opérateurs et marques (moment, issue)', color: null },
  };

  function def(id, cat, fr, parts, opt = {}) {
    LEX.items[id] = {
      id,
      cat,
      fr,
      parts: parts || [],
      aspect: opt.aspect || 1,
      color: opt.color || null,
      note: opt.note || '',
      hidden: !!opt.hidden,
      same: opt.same || null, // même dessin qu'un autre glyphe
      invOf: opt.invOf || null, // inverse d'un autre glyphe (barre au-dessus)
      combo: opt.combo || null, // [[source, x, y, échelle], …]
      derived: !!(opt.same || opt.invOf || opt.combo || opt.derived), // se déduit d'une règle
    };
    LEX.order.push(id);
  }
  // un nom écrit (sans cadre : le nom suffit)
  function written(id, cat, fr, latin, opt = {}) {
    const w = SC.script.word(latin, opt.frame || null, opt);
    def(id, cat, fr, w.parts, Object.assign({}, opt, { aspect: w.aspect, note: opt.note || '' }));
    Object.assign(LEX.items[id], { latin: latin || '', unit: w.unit, written: true });
  }
  LEX.latin = (id) => (LEX.items[id] || {}).latin || '';
  // nombres et fractions dessinés en chiffres cisterciens (icônes de l'éditeur)
  const NUM = (n) => () => [{ d: SC.cistercian(n), t: 's' }];
  const FRAC = (a, b) => () => [{ d: SC.cistercian(a), t: 's', tf: { x: 0, y: -27, k: 0.42 } }, S(p.line(-17, 0, 17, 0)), { d: SC.cistercian(b), t: 's', tf: { x: 0, y: 27, k: 0.42 } }];
  const PATH = (...parts) => () => parts;

  // ---------- formes réutilisées ----------
  const EYE = 'M-38 0Q0 -30 38 0Q0 30 -38 0Z';
  const HEART = 'M0 34C-46 6 -28 -38 0 -15C28 -38 46 6 0 34Z';
  const BUST_HEAD = (y = -16, r = 14) => p.circle(0, y, r);
  const BUST_BODY = 'M-32 40Q-32 4 0 4Q32 4 32 40';
  const SHIELD = 'M0 -40L32 -28L28 4Q22 28 0 40Q-22 28 -28 4L-32 -28Z';
  const DROP = 'M0 -40Q28 -6 24 14A24 24 0 0 1 -24 14Q-28 -6 0 -40Z';
  const HEX = p.poly(p.ngon(6, 42, 0));
  const POUCH = 'M-14 -26L14 -26L8 -14Q36 4 27 34L-27 34Q-36 4 -8 -14Z';
  const spiral = (s, n) => {
    let d = 'M0 0';
    for (let i = 1; i <= n; i++) {
      const r = i * s;
      const x = i % 2 ? (i + 1) * s : -i * s;
      d += `A${r} ${r} 0 0 1 ${x} 0`;
    }
    return d;
  };
  const rays = (cx, cy, r1, r2, n, a0 = -90, a1 = 270) => {
    let d = '';
    for (let i = 0; i < n; i++) {
      const a = a0 + ((a1 - a0) * i) / n;
      const u = p.pt(cx, cy, r1, a);
      const v = p.pt(cx, cy, r2, a);
      d += p.line(u[0], u[1], v[0], v[1]);
    }
    return d;
  };
  const portal = (up) => [
    S(p.ellipse(0, up ? 26 : 26, 26, 8)),
    S(up ? p.line(0, 20, 0, -32) : p.line(0, -36, 0, 12)),
    S(up ? p.head(0, -36, -90, 14) : p.head(0, 18, 90, 14)),
  ];
  const cycle = () => [S(p.arcArrow(0, 0, 30, 200, 330)), S(p.arcArrow(0, 0, 30, 20, 150))];

  // ======================= ÉCOLES =======================
  // (la mise en page entoure le glyphe d'école d'un médaillon)
  const SCHOOL_COLORS = {
    abjuration: '#2f6fc4', conjuration: '#c98a00', divination: '#4f97a8', enchantment: '#c2448a',
    evocation: '#cc3b22', illusion: '#7d4fc2', necromancy: '#3f7a35', transmutation: '#a0632a',
  };
  LEX.schoolColors = SCHOOL_COLORS;
  def('abjuration', 'school', 'Abjuration', [S('M0 -34L28 -24L25 4Q20 24 0 34Q-20 24 -25 4L-28 -24Z'), W(p.line(0, -24, 0, 22))], { color: SCHOOL_COLORS.abjuration, note: 'bouclier : protéger' });
  def('conjuration', 'school', 'Invocation', portal(true), { color: SCHOOL_COLORS.conjuration, note: 'portail d’où sort une flèche : faire venir' });
  def('divination', 'school', 'Divination', [S(EYE), F(p.circle(0, 0, 9))], { color: SCHOOL_COLORS.divination, note: 'œil : savoir' });
  def('enchantment', 'school', 'Enchantement', [S(spiral(5, 6))], { color: SCHOOL_COLORS.enchantment, note: 'spirale : envoûter l’esprit' });
  def('evocation', 'school', 'Évocation', [S(p.poly(p.star(8, 38, 15))), F(p.circle(0, 0, 5))], { color: SCHOOL_COLORS.evocation, note: 'éclat : faire jaillir l’énergie' });
  def('illusion', 'school', 'Illusion', [S(p.poly(p.ngon(3, 34, -90))), D(p.poly(p.ngon(3, 34, 90)))], { color: SCHOOL_COLORS.illusion, note: 'triangle et son reflet en pointillés : tromper' });
  def('necromancy', 'school', 'Nécromancie', [S('M-22 8Q-30 -32 0 -34Q30 -32 22 8L15 12L15 28L-15 28L-15 12Z'), F(p.circle(-10, -6, 6.5)), F(p.circle(10, -6, 6.5)), S(p.line(-5, 28, -5, 20) + p.line(5, 28, 5, 20))], { color: SCHOOL_COLORS.necromancy, note: 'crâne : la vie et la mort' });
  def('transmutation', 'school', 'Transmutation', cycle(), { color: SCHOOL_COLORS.transmutation, note: 'cycle : changer la nature' });
  for (const k of Object.keys(SCHOOL_COLORS)) LEX.items[k].hidden = true; // pas d'école dans Star

  // ======================= TEMPS =======================
  def('action', 'time', 'action', [F(p.poly([[-22, -32], [32, 0], [-22, 32]]))], { note: 'triangle plein pointé vers l’avant : agir' });
  def('bonus', 'time', 'action bonus', [F(p.poly([[-30, -24], [14, 4], [-30, 32]])), S(p.line(26, -40, 26, -14) + p.line(13, -27, 39, -27))], { note: 'action + petit « plus »' });
  def('reaction', 'time', 'réaction', [S('M38 -20L-8 -20A20 20 0 0 0 -8 20L22 20'), S(p.head(30, 20, 0, 15))], { note: 'demi-tour : riposte à un déclencheur' });
  // UN sablier pour toutes les durées ; le RANG de l'unité = nombre de points
  // (round 0 · minute 1 · heure 2 · jour 3 · année 4). Instantané = 0 sablier.
  const HOURGLASS = (rank) => {
    const dx = rank ? -11 : 0;
    const out = [S(`M${-20 + dx} -36L${20 + dx} -36L${-20 + dx} 36L${20 + dx} 36Z`), F(p.poly([[-9 + dx, 33], [9 + dx, 33], [dx, 22]]))];
    if (rank) {
      let d = '';
      for (let i = 0; i < rank; i++) d += p.circle(30, (i - (rank - 1) / 2) * 17, 5.5);
      out.push(F(d));
    }
    return out;
  };
  def('round', 'time', 'round', HOURGLASS(0), { note: 'sablier seul : l’unité de temps (un round = 6 secondes)' });
  def('minute', 'time', 'minute', HOURGLASS(1), { note: 'sablier de rang 1', derived: true });
  def('hour', 'time', 'heure', HOURGLASS(2), { note: 'sablier de rang 2', derived: true });
  def('day', 'time', 'jour', HOURGLASS(3), { note: 'sablier de rang 3', derived: true });
  def('year', 'time', 'année', HOURGLASS(4), { note: 'sablier de rang 4', derived: true });
  def('instant', 'time', 'instantané', null, { combo: [[NUM(0), -25, 0, 0.6], ['round', 18, 0, 0.72]], aspect: 1.1, note: '0 + sablier : durée nulle' });
  def('infinite', 'time', 'sans limite', [S('M0 0C-10 -20 -40 -20 -40 0C-40 20 -10 20 0 0C10 -20 40 -20 40 0C40 20 10 20 0 0Z')], { aspect: 1.1, note: '∞ : jusqu’à dissipation / portée illimitée' });
  def('special', 'time', 'spécial', [S(p.line(0, -36, 0, 36) + p.line(-31, -18, 31, 18) + p.line(-31, 18, 31, -18))], { note: 'astérisque : voir le cas particulier' });
  def('concentration', 'time', 'concentration', [S(p.circle(0, 0, 34)), F(p.circle(0, 0, 9))], { note: 'point dans l’œil : le lanceur doit se concentrer' });
  def('ritual', 'time', 'rituel', [S(p.circle(0, 0, 38)), S(p.circle(0, 0, 19))], { note: 'cercle dans l’œil : peut être lancé en rituel' });

  // ======================= COMPOSANTES =======================
  def('V', 'comp', 'verbale', [F(p.circle(-24, 0, 7)), S(p.arc(-24, 0, 20, -50, 50) + p.arc(-24, 0, 36, -44, 44) + p.arc(-24, 0, 52, -38, 38))], { note: 'la voix rayonne' });
  def('S', 'comp', 'somatique', [S('M-26 -30Q-26 6 0 6Q26 6 26 -30'), S(p.line(0, -42, 0, 36) + p.line(-14, 36, 14, 36))], { note: 'Ψ : le geste' });
  def('M', 'comp', 'matérielle', [S(POUCH), S(p.line(-10, -14, 10, -14))], { note: 'bourse à composantes' });
  def('Mc', 'comp', 'matérielle consommée', [D(POUCH), S(p.line(-10, -14, 10, -14))], { note: 'bourse en pointillés : la composante disparaît', derived: true });
  def('gp', 'comp', 'pièces d’or (coût)', [S(p.circle(0, 0, 32)), S(p.circle(0, 0, 19))], { note: 'pièce : valeur de la composante' });

  // ======================= PORTÉE =======================
  def('self', 'range', 'soi (le lanceur)', [S(p.circle(0, 0, 26)), F(p.circle(0, 0, 10))], { note: 'le lanceur, au centre' });
  def('touch', 'range', 'contact', [S(p.circle(-14, 0, 20)), F(p.circle(-14, 0, 7)), S(p.line(12, -32, 12, 32))], { note: 'le lanceur touche une paroi' });
  def('distance', 'range', 'distance (pieds)', [S(p.line(-42, 0, 30, 0)), S(p.head(40, 0, 0, 17))], { note: 'flèche suivie du nombre de pieds' });
  def('eye', 'range', 'vue', [S(EYE), F(p.circle(0, 0, 9))], { note: 'aussi loin que l’on voit · « que vous voyez »' });
  def('mile', 'range', 'mile', [S('M-16 36L-16 -10Q-16 -30 0 -30Q16 -30 16 -10L16 36'), S(p.line(-28, 36, 28, 36) + p.line(-8, 2, 8, 2))], { note: 'borne : l’unité est le mile' });

  // ======================= JETS =======================
  def('save', 'roll', 'jet de sauvegarde', [S(HEX)], { note: 'hexagone (le d20) ; le rayon plein indique la caractéristique' });
  def('check', 'roll', 'test de caractéristique', [S(p.rect(-37, -37, 74, 74))], { note: 'carré ; le rayon plein indique la caractéristique' });
  def('score', 'roll', 'valeur de caractéristique', [W(rays(0, 0, 28, 40, 6, 0, 360)), S(p.circle(0, 0, 12))], { note: 'rose à six branches ; le rayon plein indique la caractéristique' });
  def('attack', 'roll', 'jet d’attaque', [S(p.circle(0, 0, 30)), S(p.line(0, -44, 0, -22) + p.line(0, 22, 0, 44) + p.line(-44, 0, -22, 0) + p.line(22, 0, 44, 0))], { note: 'viseur' });
  def('noroll', 'roll', 'aucun jet', [D(HEX)], { note: 'hexagone en pointillés : l’effet s’applique sans jet' });
  def('mod', 'roll', 'modificateur d’incantation', [S(p.poly(p.ngon(6, 30, 0))), F(p.circle(0, 0, 10))], { aspect: 0.8, note: 'hexagone pointé : votre caractéristique d’incantation' });
  LEX.abilities = {
    str: { fr: 'Force', dir: -60 },
    dex: { fr: 'Dextérité', dir: 0 },
    con: { fr: 'Constitution', dir: 60 },
    int: { fr: 'Intelligence', dir: -120 },
    wis: { fr: 'Sagesse', dir: 180 },
    cha: { fr: 'Charisme', dir: 120 },
  };
  LEX.attackKinds = {
    melee: { fr: 'au corps à corps' },
    ranged: { fr: 'à distance' },
  };

  // ======================= VERBES =======================
  // Les verbes sont des OPÉRATEURS appliqués à la cible :
  //   Ψ ajouter (soins, bonus, un état…) · Ψ barré = retirer (dégâts, fin d'un état ou d'un sort)
  //   = devenir (transformer) · « · » multiplier : · ½ résistance, · 0 immunité ou
  //   « empêcher », · 2 vulnérabilité. Barre au-dessus = l'inverse.
  def('boost', 'verb', 'ajouter (soins, bonus, état)', [S(p.circle(0, 0, 34)), S(p.line(-20, 0, 20, 0) + p.line(0, -20, 0, 20))], { note: 'donne à la cible : des points de vie, un bonus, un état' });
  def('inflict', 'verb', 'retirer (dégâts, fin)', null, { invOf: 'boost', note: 'ajouter barré : retire à la cible des points de vie (dégâts), un état, un sort (y mettre fin)' });
  def('impose', 'verb', 'imposer un état', null, { same: 'boost', hidden: true, note: 'ajouter + un état' });
  def('end', 'verb', 'mettre fin / dissiper', null, { invOf: 'boost', hidden: true, note: 'retirer + ce qui cesse' });
  def('resist', 'verb', 'résistance (· ½)', null, { combo: [['times', -26, 0, 0.5], [FRAC(1, 2), 22, 0, 0.95]], aspect: 1.1, hidden: true, note: 'fois ½ : dégâts réduits de moitié' });
  def('immune', 'verb', 'immunité (· 0)', null, { combo: [['times', -26, 0, 0.5], [NUM(0), 22, 0, 0.8]], aspect: 1.1, hidden: true, note: 'fois 0 : aucun effet' });
  def('vulnerable', 'verb', 'vulnérabilité (· 2)', null, { combo: [['times', -26, 0, 0.5], [NUM(2), 22, 0, 0.8]], aspect: 1.1, hidden: true, note: 'fois 2 : dégâts doublés' });
  def('advantage', 'verb', 'avantage', [S(p.poly([[-28, 4], [0, -24], [28, 4]], false) + p.poly([[-28, 32], [0, 4], [28, 32]], false))], { note: 'double chevron montant' });
  def('disadvantage', 'verb', 'désavantage', null, { invOf: 'advantage', note: 'avantage barré' });
  def('prevent', 'verb', 'empêcher (· 0)', null, { combo: [['times', -26, 0, 0.5], [NUM(0), 22, 0, 0.8]], aspect: 1.1, hidden: true, note: 'fois 0 : rend impossible' });
  def('push', 'verb', 'repousser', [F(p.circle(-32, 0, 8)), S(p.line(-20, 0, 30, 0)), S(p.head(40, 0, 0, 17))], { note: 'part du point et s’en éloigne' });
  def('pull', 'verb', 'attirer', null, { invOf: 'push', note: 'repousser barré' });
  def('teleport', 'verb', 'téléporter', [D(p.arc(0, 18, 34, 195, 340)), S(p.head(...p.pt(0, 18, 34, 345), 75, 15)), F(p.circle(...p.pt(0, 18, 34, 190), 5))], { note: 'saut en pointillés : sans traverser l’espace' });
  def('move', 'verb', 'déplacer', [S(p.line(-24, 0, 32, 0)), S(p.head(42, 0, 0, 17)), W(p.line(-42, -14, -22, -14) + p.line(-42, 14, -22, 14))], { note: 'flèche avec traits de vitesse (aussi : la zone vous suit)' });
  def('summon', 'verb', 'invoquer', portal(true), { note: 'quelque chose sort du portail' });
  def('banish', 'verb', 'bannir', null, { invOf: 'summon', note: 'invoquer barré : renvoyer' });
  def('create', 'verb', 'créer', [S(p.poly([[0, -40], [36, 0], [0, 40], [-36, 0]])), S(p.line(0, -18, 0, 18) + p.line(-18, 0, 18, 0))], { note: 'losange marqué d’un « plus »' });
  def('transform', 'verb', 'transformer', null, { same: 'set', hidden: true, note: '= : la cible devient…' });
  def('perceive', 'verb', 'percevoir / révéler', [S(EYE), F(p.circle(0, 0, 9))], { note: 'œil' });
  def('communicate', 'verb', 'communiquer', [S('M-36 -24Q-36 -32 -28 -32L28 -32Q36 -32 36 -24L36 8Q36 16 28 16L-4 16L-20 34L-18 16L-28 16Q-36 16 -36 8Z'), W(p.line(-22, -16, 22, -16) + p.line(-22, 0, 10, 0))], { note: 'bulle de parole' });
  def('control', 'verb', 'contrôler', [S(p.line(-32, -32, 32, -32) + p.line(0, -42, 0, -22)), W(p.line(-26, -32, -26, 14) + p.line(0, -22, 0, 22) + p.line(26, -32, 26, 14)), F(p.circle(-26, 18, 5) + p.circle(0, 26, 5) + p.circle(26, 18, 5))], { note: 'croix de marionnettiste' });
  // relancer le tirage : le d20 vu de face, entouré de la boucle « se répète »
  def('reroll', 'verb', 'relancer le tirage', [S(p.poly(p.ngon(6, 26, 0)) + p.poly(p.ngon(3, 15, -90, 0, 4))), S(p.arcArrow(0, 0, 40, -50, 230, 13))], { note: 'dé dans une boucle : on relance le dé du tirage' });
  def('cast', 'verb', 'lancer un sort', [S(p.line(-34, 34, 8, -8)), F(p.poly(p.star(5, 17, 7, -90, 20, -20)))], { note: 'baguette étoilée' });
  def('other', 'verb', 'effet particulier', [S(p.line(0, -36, 0, 36) + p.line(-31, -18, 31, 18) + p.line(-31, 18, 31, -18)), S(p.circle(0, 0, 44))], { note: 'astérisque cerclé : effet hors lexique' });

  // ======================= ÉNERGIES =======================
  const EC = {
    acid: '#5a9a1e', bludgeoning: '#6d6259', cold: '#2b8fc4', fire: '#d2481f', force: '#8e4fc0', lightning: '#b98f00',
    necrotic: '#4b5d2a', piercing: '#6d6259', poison: '#2f8f3e', psychic: '#c43c97', radiant: '#c99400', slashing: '#6d6259', thunder: '#2f62b8',
  };
  def('acid', 'energy', 'acide', [S(DROP), S(p.circle(-7, 14, 6) + p.circle(9, 2, 4)), S('M-36 44L-24 36L-14 44L-2 36L10 44L22 36L34 44')], { color: EC.acid, note: 'goutte qui ronge le sol' });
  def('bludgeoning', 'energy', 'contondant', [S(p.rect(-32, -38, 64, 26)), S(p.line(0, -12, 0, 42) + p.line(-7, -12, -7, 42) + p.line(7, -12, 7, 42))], { color: EC.bludgeoning, note: 'marteau' });
  {
    let d = '';
    for (const a of [-90, -30, 30, 90, 150, 210]) {
      const e = p.pt(0, 0, 40, a);
      d += p.line(0, 0, e[0], e[1]);
      const m = p.pt(0, 0, 25, a);
      const b1 = p.pt(m[0], m[1], 13, a + 140);
      const b2 = p.pt(m[0], m[1], 13, a - 140);
      d += `M${b1[0]} ${b1[1]}L${m[0]} ${m[1]}L${b2[0]} ${b2[1]}`;
    }
    def('cold', 'energy', 'froid', [S(d)], { color: EC.cold, note: 'flocon' });
  }
  def('fire', 'energy', 'feu', [S('M0 -42C10 -26 30 -16 28 8C26 30 12 40 0 40C-12 40 -26 30 -28 10C-29 -6 -18 -16 -12 -24C-10 -10 -4 -4 4 -8C10 -18 6 -30 0 -42Z'), F('M0 36C-9 36 -13 27 -9 19C-6 12 -2 9 0 2C6 11 11 18 9 26C8 33 4 36 0 36Z')], { color: EC.fire, note: 'flamme' });
  def('force', 'energy', 'force', [S(p.poly([[0, -42], [34, 0], [0, 42], [-34, 0]])), F(p.poly([[0, -18], [14, 0], [0, 18], [-14, 0]]))], { color: EC.force, note: 'cristal de force pure' });
  def('lightning', 'energy', 'foudre', [F('M10 -44L-20 4L-2 4L-12 44L22 -8L4 -8L16 -44Z')], { color: EC.lightning, note: 'éclair' });
  def('necrotic', 'energy', 'nécrotique', [F(p.circle(0, -10, 22)), S(p.line(-12, 10, -12, 26) + p.line(0, 10, 0, 34) + p.line(12, 10, 12, 22)), F(p.circle(-12, 29, 4) + p.circle(0, 37, 4) + p.circle(12, 25, 4))], { color: EC.necrotic, note: 'astre noir qui suinte' });
  def('piercing', 'energy', 'perforant', [F(p.poly([[0, -44], [14, -14], [-14, -14]])), S(p.line(0, -14, 0, 42))], { color: EC.piercing, note: 'pointe de lance' });
  def('poison', 'energy', 'poison', [S('M-8 -42L8 -42L8 -24Q30 -14 30 8A30 30 0 0 1 -30 8Q-30 -14 -8 -24Z'), S(p.line(-11, -2, 11, 20) + p.line(-11, 20, 11, -2))], { color: EC.poison, note: 'fiole marquée d’une croix' });
  def('psychic', 'energy', 'psychique', [S(p.circle(0, 0, 33)), S('M-23 0L-14 -13L-5 13L5 -13L14 13L23 0')], { color: EC.psychic, note: 'esprit traversé d’une onde' });
  def('radiant', 'energy', 'radiant', [S(p.circle(0, 0, 15)), S(rays(0, 0, 23, 42, 8))], { color: EC.radiant, note: 'soleil' });
  def('slashing', 'energy', 'tranchant', [S(p.line(-36, 16, 16, -36) + p.line(-26, 26, 26, -26) + p.line(-16, 36, 36, -16))], { color: EC.slashing, note: 'trois entailles' });
  def('thunder', 'energy', 'tonnerre', [F(p.circle(0, 0, 7)), S(p.circle(0, 0, 21)), D(p.circle(0, 0, 37))], { color: EC.thunder, note: 'onde de choc' });
  def('damage', 'energy', 'dégâts (type variable)', [S(p.poly(p.star(6, 42, 20)))], { note: 'éclat : type de dégâts imposé par la situation (arme, déclencheur…)' });
  LEX.energyColors = EC;

  // ======================= ÉTATS (écrits) =======================
  written('blinded', 'cond', 'aveuglé', 'caecus');
  written('charmed', 'cond', 'charmé', 'captus');
  written('deafened', 'cond', 'assourdi', 'surdus');
  written('frightened', 'cond', 'effrayé', 'pavor');
  written('grappled', 'cond', 'agrippé', 'tentus');
  written('incapacitated', 'cond', 'neutralisé', 'iners');
  written('invisible', 'cond', 'invisible', 'invisus');
  written('paralyzed', 'cond', 'paralysé', 'rigidus');
  written('petrified', 'cond', 'pétrifié', 'lapis');
  written('poisoned', 'cond', 'empoisonné', 'venenum');
  written('prone', 'cond', 'à terre', 'pronus');
  written('restrained', 'cond', 'entravé', 'ligatus');
  written('stunned', 'cond', 'étourdi', 'stupor');
  written('unconscious', 'cond', 'inconscient', 'sopor');
  written('exhaustion', 'cond', 'épuisement', 'lassus');

  // ======================= ATTRIBUTS =======================
  def('hp', 'stat', 'points de vie', [F(HEART)], { note: 'cœur plein' });
  def('temphp', 'stat', 'points de vie temporaires', [D(HEART)], { note: 'cœur en pointillés (pointillés = temporaire)', derived: true });
  def('hpmax', 'stat', 'points de vie maximum', null, { combo: [['hp', -20, 0, 0.62], ['upto', 28, 0, 0.62]], aspect: 1.2, note: 'cœur + « jusqu’à »' });
  def('ac', 'stat', 'classe d’armure', [S('M-34 -30L-14 -38Q0 -26 14 -38L34 -30L28 4L28 38L-28 38L-28 4Z'), W(p.line(0, -28, 0, 38) + p.line(-28, 4, 28, 4))], { note: 'cuirasse' });
  def('speed', 'stat', 'vitesse', [S(p.poly([[-30, -28], [-4, 0], [-30, 28]], false) + p.poly([[0, -28], [26, 0], [0, 28]], false))], { note: '»' });
  def('fly', 'stat', 'vol', [S('M-38 12Q-22 -36 38 -32Q24 -18 28 -10Q10 -6 16 4Q-4 4 2 14Q-18 12 -38 12Z')], { note: 'aile' });
  def('swim', 'stat', 'nage', [S(p.circle(0, -18, 10)), S('M-40 6Q-30 -4 -20 6Q-10 16 0 6Q10 -4 20 6Q30 16 40 6' + 'M-40 26Q-30 16 -20 26Q-10 36 0 26Q10 16 20 26Q30 36 40 26')], { note: 'tête au-dessus des vagues' });
  def('climb', 'stat', 'escalade', [S(p.line(-16, -42, -16, 42) + p.line(16, -42, 16, 42)), W(p.line(-16, -28, 16, -28) + p.line(-16, -8, 16, -8) + p.line(-16, 12, 16, 12) + p.line(-16, 32, 16, 32))], { note: 'échelle' });
  def('burrow', 'stat', 'creusement', [S(p.line(-42, 2, 42, 2)), W(p.line(-34, 14, -24, 4) + p.line(-14, 14, -4, 4) + p.line(14, 14, 24, 4) + p.line(30, 14, 40, 4)), S(p.line(0, -42, 0, 26)), S(p.head(0, 36, 90, 14))], { note: 'flèche qui s’enfonce' });
  def('jump', 'stat', 'saut', [S(p.arcArrow(0, 24, 34, 182, 345, 14)), S(p.line(-44, 30, 44, 30))], { note: 'trajectoire de saut' });
  def('initiative', 'stat', 'initiative', [S(p.line(-20, -42, -20, 42)), F('M-20 -42L30 -28L-20 -12Z')], { note: 'fanion : agir en premier' });
  def('size', 'stat', 'taille', [S(p.rect(-38, -38, 76, 76)), S(p.rect(-38, 2, 36, 36)), S(p.line(-8, 8, 26, -26)), S(p.head(30, -30, -45, 14))], { note: 'carré qui grandit' });
  def('truesight', 'stat', 'vision véritable', [S('M-38 10Q0 -20 38 10Q0 40 -38 10Z'), F(p.circle(0, 10, 8)), S(rays(0, 10, 28, 42, 3, -135, -45 + 45))], { note: 'œil rayonnant', hidden: true });

  // ======================= ÊTRES (écrits) =======================
  // « ens » = une créature ; ∀ « chaque » se met devant un nom :
  // ∀ ens = chaque créature, ∀ humanus = chaque humanoïde.
  written('creature', 'being', 'créature', 'ens', { note: '« ens » = un être : une créature quelconque' });
  def('crowd', 'being', 'chaque (∀)', [S('M-34 -38L0 40L34 -38' + p.line(-17, 0, 17, 0))], { note: '∀ « chaque », toujours devant un nom : ∀ ens = chaque créature, ∀ humanus = chaque humanoïde' });
  written('humanoid', 'being', 'humanoïde', 'humanus');
  written('human', 'being', 'humain', 'homo', { note: 'un nom précis s’écrit de même' });
  written('elf', 'being', 'elfe', 'elfus');
  written('dwarf', 'being', 'nain', 'nanus');
  written('beast', 'being', 'bête', 'bestia');
  written('undead', 'being', 'mort-vivant', 'mortuus');
  written('fiend', 'being', 'fiélon', 'daemon');
  written('celestial', 'being', 'céleste', 'caeles');
  written('fey', 'being', 'fée', 'fata');
  written('elemental', 'being', 'élémentaire', 'elementa');
  written('construct', 'being', 'artificiel', 'machina');
  written('aberration', 'being', 'aberration', 'aberratio');
  written('dragon', 'being', 'dragon', 'draco');
  written('giant', 'being', 'géant', 'gigas');
  written('monstrosity', 'being', 'monstruosité', 'monstrum');
  written('ooze', 'being', 'vase', 'limus');
  written('plant', 'being', 'plante / végétation', 'planta');
  written('spirit', 'being', 'esprit', 'anima');
  written('corpse', 'being', 'créature morte', 'cadaver');
  written('double', 'being', 'double / copie', 'duplex');
  written('steed', 'being', 'monture', 'equus');
  written('hand', 'being', 'main spectrale', 'manus');

  // ======================= CHOSES & NOTIONS (écrites) =======================
  // Cadre carré. (« magie » et « terre » gardent le symbole de l'utilisateur.)
  def('magic', 'thing', 'magie / sort', [F(p.poly(p.star(4, 42, 12)))], { note: 'symbole de la magie' });
  def('earth', 'thing', 'terre / pierre', [S(p.poly([[-38, 30], [-32, -6], [-12, -30], [14, -26], [34, -6], [40, 30]])), W('M-6 -26L2 -8L-8 6L4 30')], { note: 'rocher' });
  written('curse', 'thing', 'malédiction', 'dirae');
  written('disease', 'thing', 'maladie', 'morbus');
  written('location', 'thing', 'lieu', 'locus');
  written('opportunity', 'thing', 'attaque d’opportunité', 'occasio', { note: '« occasio » = l’occasion : l’attaque d’opportunité' });
  written('random', 'thing', 'au hasard', 'sors', { note: '« sors » = le sort tiré, le hasard : une direction, une créature… tirée au hasard' });
  written('object', 'thing', 'objet', 'res');
  written('weapon', 'thing', 'arme', 'arma');
  written('age', 'thing', 'âge', 'aetas', { note: '« aetas » = l’âge : vieillir, rajeunir (en années)' });
  written('ammo', 'thing', 'munitions (flèches, carreaux…)', 'sagitta', { note: '« sagitta » = la flèche : flèches, carreaux, billes de fronde' });
  written('door', 'thing', 'porte / fermeture', 'porta');
  written('trap', 'thing', 'piège', 'laqueus');
  written('thoughts', 'thing', 'pensées', 'mens');
  written('language', 'thing', 'langage', 'lingua');
  written('memory', 'thing', 'mémoire', 'memoria');
  written('life', 'thing', 'vie', 'vita');
  written('lie', 'thing', 'mensonge', 'fraus');
  written('future', 'thing', 'avenir', 'futurum');
  written('sensor', 'thing', 'capteur magique', 'oculus');
  written('light', 'thing', 'lumière', 'lux');
  written('dim', 'thing', 'lumière faible', 'obscura', { note: 'la pénombre' });
  written('darkness', 'thing', 'ténèbres', 'tenebrae');
  written('cloud', 'thing', 'brume / nuage', 'nubes');
  written('water', 'thing', 'eau', 'aqua');
  written('wind', 'thing', 'vent', 'ventus');
  written('web', 'thing', 'toile', 'tela');
  written('wall', 'thing', 'mur', 'murus');
  written('terrain', 'thing', 'terrain difficile', 'aspera');
  written('illusory', 'thing', 'image illusoire', 'imago');
  written('sound', 'thing', 'son', 'sonus');
  written('food', 'thing', 'nourriture & boisson', 'cibus');
  written('structure', 'thing', 'abri / bâtiment', 'domus');
  written('barrier', 'thing', 'barrière de force', 'saeptum');

  // ======================= ZONES =======================
  // Formes simples ; le point (ton symbole) marque l'origine. Deux symboles d'un
  // même glyphe ne se touchent JAMAIS (pas de fusion) : le point est dans la
  // forme ou à côté, séparé par un vide.
  //   point + cercle = sphère · point + carré = cube · point · trait couché = ligne ·
  //   point · trait debout = mur · carré seul = surface ;
  //   le cône et le cylindre sont dessinés en volume (une seule forme chacun).
  // Les nombres suivent la forme, dans l'ordre de ses dimensions.
  def('point', 'area', 'point de l’espace', [S(p.line(0, -38, 0, 38) + p.line(-38, 0, 38, 0)), S(p.circle(0, 0, 12))], { note: 'un point choisi : l’origine d’une zone' });
  def('sphere', 'area', 'sphère', null, { combo: [[PATH(S(p.circle(0, 0, 40))), 0, 0, 1], ['point', 0, 0, 0.62]], note: 'point + cercle : tous les points à moins de n pieds du centre (n = rayon)' });
  def('cube', 'area', 'cube', null, { combo: [['square', 0, 0, 1.28], ['point', 0, 0, 0.62]], note: 'point + carré (n = arête)' });
  def('cone', 'area', 'cône', [S(p.line(-42, 0, 27, -33) + p.line(-42, 0, 27, 33)), S(p.ellipse(27, 0, 12, 33))], { note: 'cône dessiné en volume : la pointe (l’origine) à gauche, il s’ouvre vers la droite (n = longueur)' });
  def('line', 'area', 'ligne', null, { combo: [[PATH(S(p.line(-10, 0, 46, 0))), 0, 0, 1], ['point', -38, 0, 0.55]], note: 'point · trait couché, séparés : la ligne part du point (nombres = longueur, largeur)' });
  def('cylinder', 'area', 'cylindre', [S(p.ellipse(0, -31, 27, 10)), S(p.line(-27, -31, -27, 31) + p.line(27, -31, 27, 31) + 'M-27 31A27 10 0 0 0 27 31')], { note: 'cylindre dessiné en volume (nombres = rayon, hauteur)' });
  def('square', 'area', 'surface carrée', [S(p.rect(-36, -36, 72, 72))], { note: 'carré seul : une surface (n = côté)' });
  def('wallZone', 'area', 'mur (zone)', null, { combo: [[PATH(S(p.line(0, 8, 0, -46))), 0, 0, 1], ['point', 0, 37, 0.55]], note: 'point · trait debout, séparés : le mur se dresse (la ligne, elle, est couchée) ; nombres = longueur, épaisseur, hauteur' });
  def('follow', 'area', 'la zone vous suit', null, { same: 'move', note: 'déplacer : la zone se déplace avec son centre' });

  // ======================= FILTRES =======================
  def('willing', 'filter', 'consentante', [S(p.poly([[-30, 2], [-8, 26], [32, -26]], false))], { note: '✓' });
  def('chosen', 'filter', 'de votre choix', [S(p.poly([[-38, -32], [38, -32], [8, 6], [8, 36], [-8, 28], [-8, 6]]))], { note: 'entonnoir : vous triez' });
  def('against', 'filter', 'contre la cible', [S(p.circle(10, -14, 11)), S('M-14 40Q-14 10 10 10Q34 10 34 40'), S(p.line(-42, -42, -16, -16)), S(p.head(-12, -12, 45, 14))], { note: 'ceux qui agissent contre la cible' });

  // ======================= OPÉRATEURS ET MARQUES =======================
  {
    const h = p.ngon(6, 40, 0);
    def('success', 'mark', 'si la sauvegarde réussit', [S(p.poly(h)), S(p.poly([[-18, 0], [-5, 14], [20, -14]], false))], { note: 'hexagone coché' });
    def('fail', 'mark', 'si la sauvegarde échoue', null, { invOf: 'success', note: 'réussite barrée' });
  }
  def('hit', 'mark', 'si l’attaque touche', [S(p.circle(0, 0, 30)), S(p.line(0, -44, 0, -22) + p.line(0, 22, 0, 44) + p.line(-44, 0, -22, 0) + p.line(22, 0, 44, 0)), F(p.circle(0, 0, 11))], { note: 'viseur plein' });
  def('miss', 'mark', 'si l’attaque rate', null, { invOf: 'hit', note: 'touché barré' });
  def('fall', 'mark', 'chute', [S(p.line(0, -42, 0, 18)), S(p.head(0, 28, 90, 16)), S(p.line(-30, 40, 30, 40))], { note: 'flèche vers le sol' });
  def('startTurn', 'mark', 'au début de son tour', [S(p.line(-30, 0, 40, 0) + p.line(40, -12, 40, 12)), F(p.circle(-32, 0, 10))], { note: '●── : le point marque le début du tour' });
  def('endTurn', 'mark', 'à la fin de son tour', null, { invOf: 'startTurn', note: 'début du tour barré : la fin' });
  def('each', 'mark', 'à chaque tour', [S(p.arcArrow(0, 0, 30, -60, 235, 14))], { note: 'boucle : se répète' });
  def('enter', 'mark', 'en entrant dans la zone', [S(p.rect(2, -34, 38, 68)), S(p.line(-42, 0, 14, 0)), S(p.head(24, 0, 0, 14))], { note: 'flèche qui entre dans la zone' });
  def('leave', 'mark', 'en sortant de la zone', null, { invOf: 'enter', note: 'entrer barré = sortir' });
  def('endSpell', 'mark', 'quand le sort prend fin', [S(p.line(-40, 0, 24, 0) + p.line(30, -26, 30, 26)), F(p.circle(-40, 0, 6))], { note: 'ligne qui bute sur la fin' });
  def('plus', 'mark', 'plus', [S(p.line(-24, 0, 24, 0) + p.line(0, -24, 0, 24))], { aspect: 0.6 });
  def('minus', 'mark', 'moins', [S(p.line(-24, 0, 24, 0))], { aspect: 0.6 });
  // condition « si … » (pas un jet) : ses issues sont vrai (⊤) et faux (⊤ barré)
  def('yes', 'mark', 'si c’est vrai', [S(p.line(-30, -30, 30, -30) + p.line(0, -30, 0, 36))], { note: '⊤ « vrai » (logique) : la condition est remplie' });
  def('no', 'mark', 'si c’est faux (sinon)', null, { invOf: 'yes', note: 'vrai barré = faux : sinon' });
  def('lt', 'mark', 'moins que (<)', [S(p.poly([[24, -26], [-22, 0], [24, 26]], false))], { aspect: 0.6 });
  def('gt', 'mark', 'plus que (>)', [S(p.poly([[-24, -26], [22, 0], [-24, 26]], false))], { aspect: 0.6 });
  def('atleast', 'mark', 'au moins', [S(p.poly([[-24, -32], [22, -10], [-24, 12]], false) + p.line(-24, 30, 22, 30))], { aspect: 0.6, note: '≥ : « jusqu’à » retourné' });
  def('times', 'mark', 'multiplié par (·)', [S(p.line(-16, -16, 16, 16) + p.line(-16, 16, 16, -16))], { aspect: 0.55, note: 'multiplier : · ½ = la moitié, · 0 = rien, · 2 = le double' });
  def('set', 'mark', 'devient égal à', [S(p.line(-24, -9, 24, -9) + p.line(-24, 9, 24, 9))], { aspect: 0.6, note: '= : aussi « transformer » (la cible devient…)' });
  def('upto', 'mark', 'jusqu’à', [S(p.poly([[24, -32], [-22, -10], [24, 12]], false) + p.line(-22, 30, 24, 30))], { aspect: 0.6 });
  def('inv', 'mark', 'inverse', [S(p.line(-34, -45, 34, -45)), D(p.rect(-26, -26, 52, 60))], { note: 'barre au-dessus d’un glyphe = son inverse (échec, désavantage, retirer, « sauf »…)' });
  def('halfOp', 'mark', 'de moitié', [S(p.circle(0, 0, 28)), F('M0 -28A28 28 0 0 0 0 28Z')], { aspect: 0.7, hidden: true });
  def('or', 'mark', 'ou (au choix)', [S(p.poly([[0, -22], [18, 0], [0, 22], [-18, 0]]))], { aspect: 0.5, hidden: true });
  def('sep', 'mark', 'séparateur', [F(p.circle(0, 0, 9))], { aspect: 0.35, hidden: true });

  // ======================= PLANS D'EXISTENCE (écrits) =======================
  // Double cadre arrondi (« un monde »). Vide = un autre plan.
  written('plane', 'plane', 'autre plan', 'orbis', { note: '« orbis » = un monde : un autre plan' });
  written('anyPlane', 'plane', 'autre plan (au choix)', 'orbis', { hidden: true });
  written('material', 'plane', 'plan matériel', 'mundus');
  written('feywild', 'plane', 'Féerie', 'silva', { note: 'la forêt sauvage des fées' });
  written('shadowfell', 'plane', 'Gisombre', 'umbra');
  written('planeFire', 'plane', 'plan du Feu', 'ignis');
  written('planeWater', 'plane', 'plan de l’Eau', 'mare', { note: 'la mer (« aqua » = l’eau, la chose)' });
  written('planeAir', 'plane', 'plan de l’Air', 'aer');
  written('planeEarth', 'plane', 'plan de la Terre', 'terra');
  written('upper', 'plane', 'plans Supérieurs', 'superi');
  written('lower', 'plane', 'plans Inférieurs', 'inferi');
  written('ethereal', 'plane', 'plan Éthéré', 'aether');
  written('astral', 'plane', 'plan Astral', 'astrum');
  written('farRealm', 'plane', 'Royaume lointain', 'remotum');

  // ======================= TAILLES =======================
  [['T', 'Très petite', 0.22], ['S', 'Petite', 0.36], ['M', 'Moyenne', 0.5], ['L', 'Grande', 0.64], ['H', 'Très grande', 0.8], ['G', 'Gigantesque', 0.96]].forEach(([k, fr, f]) => {
    const s = 80 * f;
    def('size' + k, 'size', fr, [S(p.rect(-40, -40, 80, 80)), F(p.rect(-40, 40 - s, s, s))], { note: 'carré plein : la taille dans son cadre', derived: k !== 'M' });
  });

  // ======================= ENTITÉS & DÉTAILS =======================
  def('cr', 'mark', 'indice de dangerosité (FP)', [S(p.line(-30, 30, 26, -26) + p.line(30, 30, -26, -26)), S(p.line(-34, 18, -18, 34) + p.line(34, 18, 18, 34)), F(p.circle(0, -38, 5))], { note: 'épées croisées' });
  def('lvl', 'mark', 'niveau du sort', [F(p.poly([[-16, 14], [16, 14], [0, -26]])), S(p.arc(0, 60, 48, 230, 310))], { aspect: 0.7, note: 'dent du pourtour : « + niveau » du sort lancé' });
  def('darkvision', 'stat', 'vision dans le noir', [F(p.circle(0, 0, 40)), { d: EYE.replace(/38/g, '28').replace(/30/g, '22'), t: 'k' }], { note: 'œil évidé dans le noir' });
  def('telepathy', 'stat', 'télépathie', [S(p.circle(-18, 0, 12)), S(p.circle(18, 0, 12)), W(p.arc(0, 0, 30, 200, 340) + p.arc(0, 0, 30, 20, 160))], { note: 'deux esprits reliés' });
  def('except', 'filter', 'sauf', [S('M-20 -34L-34 -34L-34 34L-20 34M20 -34L34 -34L34 34L20 34'), S(p.line(-24, 0, 24, 0))], { hidden: true, note: 'remplacé par l’inverse : un être barré = « sauf »' });
  def('spread', 'filter', 'à moins de … les unes des autres', [F(p.circle(-34, 0, 8) + p.circle(34, 0, 8)), S(p.line(-18, 0, 18, 0)), S(p.head(-24, 0, 180, 11) + p.head(24, 0, 0, 11))], { note: 'écart maximal entre les cibles' });
  def('dimW', 'area', 'largeur', [S(p.line(-34, 0, 34, 0))], { hidden: true });
  def('dimH', 'area', 'hauteur', [S(p.line(0, -34, 0, 34))], { hidden: true });
  def('dimT', 'area', 'épaisseur', [S(p.line(-10, -36, -10, 36) + p.line(10, -36, 10, 36))], { hidden: true });

  // ---------- glyphes paramétrés : jet + caractéristique ----------
  // "save:dex" → hexagone + rayon vers la Dextérité, etc.
  function spoke(dir, r = 38) {
    const tip = p.pt(0, 0, r, dir);
    const b1 = p.pt(0, 0, 9, dir + 90);
    const b2 = p.pt(0, 0, 9, dir - 90);
    const back = p.pt(0, 0, 5, dir + 180);
    return F(p.poly([tip, b1, back, b2]));
  }
  const ATTACK_MARK = {
    melee: [S(p.line(-12, 12, 13, -13)), S(p.line(-16, 2, -2, 16))],
    ranged: [S(p.line(-14, 14, 12, -12)), S(p.head(15, -15, -45, 11))],
  };

  // Résout un identifiant (éventuellement paramétré) en entrée de lexique
  // ---------- glyphes composés ----------
  // tf2 : la transformation b appliquée après a
  const tf2 = (a, b) => (a ? { x: b.k * a.x + b.x, y: b.k * a.y + b.y, k: b.k * a.k } : b);
  const place = (parts, x, y, k) => parts.map((q) => Object.assign({}, q, { tf: tf2(q.tf, { x, y, k }) }));
  // l'inverse : le glyphe un peu réduit, surmonté d'une barre
  const INV_K = 0.78;
  function invParts(parts) {
    return place(parts, 0, 9, INV_K).concat([S(p.line(-34, -45, 34, -45))]);
  }
  LEX.invParts = invParts;
  function resolve(it, id) {
    if (it.same) {
      const s = LEX.get(it.same);
      return Object.assign({}, it, { id, parts: s.parts, aspect: s.aspect, unit: s.unit || 0 });
    }
    if (it.invOf) {
      const s = LEX.get(it.invOf);
      return Object.assign({}, it, { id, parts: invParts(s.parts), aspect: s.aspect, unit: (s.unit || 0) * INV_K, color: it.color || s.color });
    }
    if (it.combo) {
      const parts = [].concat(...it.combo.map(([src, x, y, k]) => place(typeof src === 'function' ? src() : LEX.get(src).parts, x, y, k)));
      return Object.assign({}, it, { id, parts });
    }
    return it;
  }

  // Résout un identifiant (éventuellement paramétré) en entrée de lexique.
  // « ~id » = l'inverse de id (par exemple « sauf les morts-vivants »).
  const cache = new Map();
  LEX.get = function get(id) {
    if (!id) return null;
    if (cache.has(id)) return cache.get(id);
    let out = null;
    if (LEX.items[id]) out = resolve(LEX.items[id], id);
    else if (String(id)[0] === '~') {
      const s = LEX.get(String(id).slice(1));
      if (s) out = Object.assign({}, s, { id, parts: invParts(s.parts), fr: 'sauf ' + s.fr, unit: (s.unit || 0) * INV_K, derived: true });
    } else {
      const [base, param] = String(id).split(':');
      const it = LEX.items[base] && resolve(LEX.items[base], base);
      if (it) {
        let parts = it.parts.slice();
        let fr = it.fr;
        if (['save', 'check', 'score'].includes(base) && LEX.abilities[param]) {
          parts = parts.concat([spoke(LEX.abilities[param].dir, base === 'check' ? 34 : 37)]);
          fr = it.fr + (/^[AEIOUÉ]/.test(LEX.abilities[param].fr) ? ' d’' : ' de ') + LEX.abilities[param].fr;
        } else if (base === 'attack' && ATTACK_MARK[param]) {
          parts = parts.concat(ATTACK_MARK[param]);
          fr = it.fr + ' ' + LEX.attackKinds[param].fr;
        }
        out = Object.assign({}, it, { id, parts, fr });
      }
    }
    if (out && LEX.ready) cache.set(id, out);
    return out;
  };

  LEX.objectCats = ['energy', 'cond', 'stat', 'being', 'thing', 'roll', 'time', 'range'];

  // ---------- formes de l'utilisateur (Skin/type, vectorisées) ----------
  // Une forme fournie remplace le glyphe de même nom.
  const skins = root.SCEAU_SKINS || {};
  for (const [id, d] of Object.entries(skins)) {
    const it = LEX.items[id];
    if (!it) continue;
    it.parts = [F(d)];
    it.note = 'forme de l’utilisateur (Skin/type)' + (it.note ? ' — ' + it.note : '');
    it.skin = true;
  }

  // ---------- Star : symboles de l'utilisateur (Skin/symbol, data/symbols.js) ----------
  // Ψ (grant) veut dire « conférer » dans le spell signature : la composante
  // somatique prend donc une main ouverte, pour qu'aucun glyphe n'ait deux sens.
  if (LEX.items.S) {
    LEX.items.S.parts = [
      S(p.line(-18, -24, -18, 8) + p.line(-6, -36, -6, 4) + p.line(6, -36, 6, 4) + p.line(18, -28, 18, 8)),
      S('M-18 8L-18 18Q-16 42 2 42Q22 42 24 18L18 8'),
      S(p.line(-18, 22, -36, 2)),
    ];
    LEX.items.S.note = 'main ouverte : le geste';
  }
  const syms = root.STAR_SYMBOLS || {};
  for (const [id, parts] of Object.entries(syms)) {
    const base = LEX.items[id] || LEX.get(id);
    if (!base) continue;
    const it = Object.assign({}, base, { id, parts: parts.map((q) => ({ d: q.d, t: q.t })), aspect: 1 });
    it.note = 'symbole de l’utilisateur (Skin/symbol)' + (base.note ? ' — ' + base.note : '');
    it.skin = true;
    if (!LEX.items[id]) LEX.order.push(id);
    LEX.items[id] = it;
  }

  LEX.ready = true; // les glyphes composés peuvent maintenant être mis en cache

  if (typeof module !== 'undefined' && module.exports) module.exports = LEX;
})(typeof window !== 'undefined' ? window : globalThis);

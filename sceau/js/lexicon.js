/* Sceau — lexique : chaque concept du langage, son nom français et son glyphe.
 *
 * Ajouter un concept = ajouter une entrée ici (aucun code ailleurs à modifier).
 * Un glyphe est une liste de tracés dans une boîte [-50, 50]² :
 *   S trait · F plein · D pointillés · K évidé (couleur du fond) · W trait fin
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
    cond: { fr: 'États', color: '#7b3fa0' },
    stat: { fr: 'Attributs', color: '#1f6fa8' },
    being: { fr: 'Êtres', color: '#8a5a2b' },
    plane: { fr: 'Plans d’existence (origine)', color: '#5b4a9e' },
    size: { fr: 'Tailles', color: null },
    thing: { fr: 'Choses & notions', color: '#177e6e' },
    area: { fr: 'Zones', color: null },
    filter: { fr: 'Filtres de cible', color: null },
    mark: { fr: 'Marques (moment, issue, opérateurs)', color: null },
  };

  function def(id, cat, fr, parts, opt = {}) {
    LEX.items[id] = {
      id,
      cat,
      fr,
      parts,
      aspect: opt.aspect || 1,
      color: opt.color || null,
      note: opt.note || '',
      hidden: !!opt.hidden,
    };
    LEX.order.push(id);
  }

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

  // ======================= TEMPS =======================
  def('action', 'time', 'action', [F(p.poly([[-22, -32], [32, 0], [-22, 32]]))], { note: 'triangle plein pointé vers l’avant : agir' });
  def('bonus', 'time', 'action bonus', [F(p.poly([[-30, -24], [14, 4], [-30, 32]])), S(p.line(26, -40, 26, -14) + p.line(13, -27, 39, -27))], { note: 'action + petit « plus »' });
  def('reaction', 'time', 'réaction', [S('M38 -20L-8 -20A20 20 0 0 0 -8 20L22 20'), S(p.head(30, 20, 0, 15))], { note: 'demi-tour : riposte à un déclencheur' });
  def('round', 'time', 'round', [S(p.arcArrow(0, 0, 30, -60, 235, 14)), F(p.circle(0, 0, 6))], { note: 'un tour de roue : 6 secondes' });
  def('minute', 'time', 'minute', [S('M-24 -36L24 -36L-24 36L24 36Z'), F(p.poly([[-12, 33], [12, 33], [0, 21]]))], { note: 'sablier' });
  def('hour', 'time', 'heure', [S(p.circle(0, 0, 36)), S(p.line(0, 0, 0, -24) + p.line(0, 0, 17, 10)), F(p.circle(0, 0, 4))], { note: 'cadran' });
  def('day', 'time', 'jour', [S(p.line(-42, 18, 42, 18)), S(p.arc(0, 18, 18, 180, 360)), S(rays(0, 18, 26, 40, 5, 198, 378))], { note: 'soleil levant' });
  def('year', 'time', 'année', [S(p.circle(0, 0, 30)), F(p.circle(0, -30, 7) + p.circle(30, 0, 7) + p.circle(0, 30, 7) + p.circle(-30, 0, 7))], { note: 'cycle des quatre saisons' });
  def('instant', 'time', 'instantané', [S(p.line(-42, 0, -17, 0) + p.line(17, 0, 42, 0)), F(p.circle(0, 0, 11))], { note: 'un point sur la ligne du temps' });
  def('infinite', 'time', 'sans limite', [S('M0 0C-10 -20 -40 -20 -40 0C-40 20 -10 20 0 0C10 -20 40 -20 40 0C40 20 10 20 0 0Z')], { aspect: 1.1, note: 'jusqu’à dissipation / portée illimitée' });
  def('special', 'time', 'spécial', [S(p.line(0, -36, 0, 36) + p.line(-31, -18, 31, 18) + p.line(-31, 18, 31, -18))], { note: 'astérisque : voir le cas particulier' });
  def('concentration', 'time', 'concentration', [S(p.poly([[0, -40], [33, 0], [0, 40], [-33, 0]])), F(p.circle(0, 0, 9))], { note: 'losange pointé : le lanceur doit se concentrer' });
  def('ritual', 'time', 'rituel', [S(p.rect(-11, -2, 22, 36)), F('M0 -40Q13 -22 0 -11Q-13 -22 0 -40Z'), S(p.line(0, -11, 0, -2) + p.line(-22, 36, 22, 36))], { note: 'bougie : peut être lancé en rituel' });

  // ======================= COMPOSANTES =======================
  def('V', 'comp', 'verbale', [F(p.circle(-24, 0, 7)), S(p.arc(-24, 0, 20, -50, 50) + p.arc(-24, 0, 36, -44, 44) + p.arc(-24, 0, 52, -38, 38))], { note: 'la voix rayonne' });
  def('S', 'comp', 'somatique', [S('M-26 -30Q-26 6 0 6Q26 6 26 -30'), S(p.line(0, -42, 0, 36) + p.line(-14, 36, 14, 36))], { note: 'Ψ : le geste' });
  def('M', 'comp', 'matérielle', [S(POUCH), S(p.line(-10, -14, 10, -14))], { note: 'bourse à composantes' });
  def('Mc', 'comp', 'matérielle consommée', [D(POUCH), S(p.line(-10, -14, 10, -14))], { note: 'bourse en pointillés : la composante disparaît' });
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
  def('inflict', 'verb', 'infliger / réduire', [S(p.circle(0, 0, 34)), S(p.line(-20, 0, 20, 0))], { note: '⊖ : retire à la cible (dégâts, malus)' });
  def('boost', 'verb', 'conférer / augmenter', [S(p.circle(0, 0, 34)), S(p.line(-20, 0, 20, 0) + p.line(0, -20, 0, 20))], { note: '⊕ : donne à la cible (soins, bonus)' });
  def('impose', 'verb', 'imposer un état', [S('M-16 -2L-16 -18A16 16 0 0 1 16 -18L16 -2'), S(p.rect(-26, -2, 52, 38)), F(p.circle(0, 16, 5))], { note: 'cadenas : la cible subit un état' });
  def('end', 'verb', 'mettre fin / dissiper', [S(p.line(-28, -28, 28, 28) + p.line(-28, 28, 28, -28))], { note: '✕ : fait cesser' });
  def('resist', 'verb', 'résistance', [S(SHIELD)], { note: 'bouclier : dégâts réduits de moitié' });
  def('immune', 'verb', 'immunité', [F(SHIELD)], { note: 'bouclier plein : aucun effet' });
  def('vulnerable', 'verb', 'vulnérabilité', [S(SHIELD), S('M-2 -38L8 -14L-6 4L6 38')], { note: 'bouclier fêlé : dégâts doublés' });
  def('advantage', 'verb', 'avantage', [S(p.poly([[-28, 4], [0, -24], [28, 4]], false) + p.poly([[-28, 32], [0, 4], [28, 32]], false))], { note: 'double chevron montant' });
  def('disadvantage', 'verb', 'désavantage', [S(p.poly([[-28, -4], [0, 24], [28, -4]], false) + p.poly([[-28, -32], [0, -4], [28, -32]], false))], { note: 'double chevron descendant' });
  def('prevent', 'verb', 'empêcher', [S(p.circle(0, 0, 32)), S(p.line(-22, 22, 22, -22))], { note: '⊘ : rend impossible' });
  def('push', 'verb', 'repousser', [F(p.circle(-32, 0, 8)), S(p.line(-20, 0, 30, 0)), S(p.head(40, 0, 0, 17))], { note: 'part du point et s’en éloigne' });
  def('pull', 'verb', 'attirer', [S(p.line(-40, 0, 10, 0)), S(p.head(20, 0, 0, 17)), F(p.circle(33, 0, 8))], { note: 'arrive sur le point' });
  def('teleport', 'verb', 'téléporter', [D(p.arc(0, 18, 34, 195, 340)), S(p.head(...p.pt(0, 18, 34, 345), 75, 15)), F(p.circle(...p.pt(0, 18, 34, 190), 5))], { note: 'saut en pointillés : sans traverser l’espace' });
  def('move', 'verb', 'déplacer', [S(p.line(-24, 0, 32, 0)), S(p.head(42, 0, 0, 17)), W(p.line(-42, -14, -22, -14) + p.line(-42, 14, -22, 14))], { note: 'flèche avec traits de vitesse' });
  def('summon', 'verb', 'invoquer', portal(true), { note: 'quelque chose sort du portail' });
  def('banish', 'verb', 'bannir', portal(false), { note: 'quelque chose entre dans le portail' });
  def('create', 'verb', 'créer', [S(p.poly([[0, -40], [36, 0], [0, 40], [-36, 0]])), S(p.line(0, -18, 0, 18) + p.line(-18, 0, 18, 0))], { note: 'losange marqué d’un « plus »' });
  def('transform', 'verb', 'transformer', cycle(), { note: 'cycle' });
  def('perceive', 'verb', 'percevoir / révéler', [S(EYE), F(p.circle(0, 0, 9))], { note: 'œil' });
  def('communicate', 'verb', 'communiquer', [S('M-36 -24Q-36 -32 -28 -32L28 -32Q36 -32 36 -24L36 8Q36 16 28 16L-4 16L-20 34L-18 16L-28 16Q-36 16 -36 8Z'), W(p.line(-22, -16, 22, -16) + p.line(-22, 0, 10, 0))], { note: 'bulle de parole' });
  def('control', 'verb', 'contrôler', [S(p.line(-32, -32, 32, -32) + p.line(0, -42, 0, -22)), W(p.line(-26, -32, -26, 14) + p.line(0, -22, 0, 22) + p.line(26, -32, 26, 14)), F(p.circle(-26, 18, 5) + p.circle(0, 26, 5) + p.circle(26, 18, 5))], { note: 'croix de marionnettiste' });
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

  // ======================= ÉTATS =======================
  const BUST = [S(BUST_HEAD()), S(BUST_BODY)];
  def('blinded', 'cond', 'aveuglé', [S(EYE), S(p.line(-34, 28, 34, -28))]);
  def('charmed', 'cond', 'charmé', [S(HEART), S(p.line(-40, 26, 30, -18)), S(p.head(38, -23, -32, 13))], { note: 'cœur percé' });
  def('deafened', 'cond', 'assourdi', [S('M-14 32C-2 36 6 28 6 18C6 8 24 2 24 -14C24 -30 10 -40 -4 -40C-18 -40 -28 -28 -28 -14'), S('M-14 -14C-14 -24 4 -26 6 -14C6 -6 -6 -4 -6 6'), S(p.line(-34, 32, 34, -32))], { note: 'oreille barrée' });
  def('frightened', 'cond', 'effrayé', [S(p.line(0, -36, 0, 10)), F(p.circle(0, 27, 6)), W(p.arc(0, -2, 26, 140, 220) + p.arc(0, -2, 26, -40, 40) + p.arc(0, -2, 38, 150, 210) + p.arc(0, -2, 38, -30, 30))], { note: '« ! » qui tremble' });
  def('grappled', 'cond', 'agrippé', [S(p.ellipse(-13, 0, 22, 13)), S(p.ellipse(13, 0, 22, 13))], { note: 'maillons entrelacés' });
  def('incapacitated', 'cond', 'neutralisé', [S(p.circle(0, 0, 34)), F(p.poly([[-12, -16], [16, 0], [-12, 16]])), S(p.line(-24, 24, 24, -24))], { note: 'action barrée' });
  def('invisible', 'cond', 'invisible', [D(BUST_HEAD()), D(BUST_BODY)], { note: 'silhouette en pointillés' });
  def('paralyzed', 'cond', 'paralysé', [S(p.rect(-38, -40, 76, 80)), S(p.circle(0, -14, 11)), S('M-24 34Q-24 4 0 4Q24 4 24 34')], { note: 'silhouette figée dans un cadre' });
  def('petrified', 'cond', 'pétrifié', [F(BUST_HEAD()), F(BUST_BODY + 'Z'), K('M-6 -28L4 -14L-4 0L8 14L0 30')], { note: 'silhouette de pierre fêlée' });
  def('poisoned', 'cond', 'empoisonné', [S(DROP), S(p.line(-10, 2, 10, 22) + p.line(-10, 22, 10, 2))], { note: 'goutte marquée d’une croix' });
  def('prone', 'cond', 'à terre', [S(p.circle(-28, 4, 9)), S(p.line(-16, 6, 36, 6)), S(p.line(-42, 22, 42, 22))], { note: 'allongé au sol' });
  def('restrained', 'cond', 'entravé', [...BUST, S(p.line(-34, -2, 34, 34) + p.line(-34, 34, 34, -2))], { note: 'silhouette ligotée' });
  def('stunned', 'cond', 'étourdi', [S(p.circle(0, 10, 17)), S('M-34 22Q-34 -10 0 -10Q34 -10 34 22'), F(p.poly(p.star(4, 9, 3, -90, -26, -30)) + p.poly(p.star(4, 9, 3, -90, 0, -38)) + p.poly(p.star(4, 9, 3, -90, 26, -30)))], { note: 'étoiles autour de la tête' });
  def('unconscious', 'cond', 'inconscient', [S('M-28 -30L4 -30L-28 2L4 2'), S('M10 8L30 8L10 28L30 28')], { note: 'Zz' });
  def('exhaustion', 'cond', 'épuisement', [S(p.rect(-36, -18, 64, 36)), S(p.rect(28, -8, 9, 16)), F(p.rect(-30, -12, 12, 24))], { note: 'réserve presque vide' });

  // ======================= ATTRIBUTS =======================
  def('hp', 'stat', 'points de vie', [F(HEART)], { note: 'cœur plein' });
  def('temphp', 'stat', 'points de vie temporaires', [D(HEART)], { note: 'cœur en pointillés' });
  def('hpmax', 'stat', 'points de vie maximum', [S(HEART), S(p.line(-26, -42, 26, -42))], { note: 'cœur plafonné' });
  def('ac', 'stat', 'classe d’armure', [S('M-34 -30L-14 -38Q0 -26 14 -38L34 -30L28 4L28 38L-28 38L-28 4Z'), W(p.line(0, -28, 0, 38) + p.line(-28, 4, 28, 4))], { note: 'cuirasse' });
  def('speed', 'stat', 'vitesse', [S(p.poly([[-30, -28], [-4, 0], [-30, 28]], false) + p.poly([[0, -28], [26, 0], [0, 28]], false))], { note: '»' });
  def('fly', 'stat', 'vol', [S('M-38 12Q-22 -36 38 -32Q24 -18 28 -10Q10 -6 16 4Q-4 4 2 14Q-18 12 -38 12Z')], { note: 'aile' });
  def('swim', 'stat', 'nage', [S(p.circle(0, -18, 10)), S('M-40 6Q-30 -4 -20 6Q-10 16 0 6Q10 -4 20 6Q30 16 40 6' + 'M-40 26Q-30 16 -20 26Q-10 36 0 26Q10 16 20 26Q30 36 40 26')], { note: 'tête au-dessus des vagues' });
  def('climb', 'stat', 'escalade', [S(p.line(-16, -42, -16, 42) + p.line(16, -42, 16, 42)), W(p.line(-16, -28, 16, -28) + p.line(-16, -8, 16, -8) + p.line(-16, 12, 16, 12) + p.line(-16, 32, 16, 32))], { note: 'échelle' });
  def('burrow', 'stat', 'creusement', [S(p.line(-42, 2, 42, 2)), W(p.line(-34, 14, -24, 4) + p.line(-14, 14, -4, 4) + p.line(14, 14, 24, 4) + p.line(30, 14, 40, 4)), S(p.line(0, -42, 0, 26)), S(p.head(0, 36, 90, 14))], { note: 'flèche qui s’enfonce' });
  def('jump', 'stat', 'saut', [S(p.arcArrow(0, 24, 34, 182, 345, 14)), S(p.line(-44, 30, 44, 30))], { note: 'trajectoire de saut' });
  def('initiative', 'stat', 'initiative', [S(p.line(-20, -42, -20, 42)), F('M-20 -42L30 -28L-20 -12Z')], { note: 'fanion : agir en premier' });
  def('size', 'stat', 'taille', [S(p.rect(-38, -38, 76, 76)), S(p.rect(-38, 2, 36, 36)), S(p.line(-8, 8, 26, -26)), S(p.head(30, -30, -45, 14))], { note: 'carré qui grandit' });
  def('truesight', 'stat', 'vision véritable', [S('M-38 10Q0 -20 38 10Q0 40 -38 10Z'), F(p.circle(0, 10, 8)), S(rays(0, 10, 28, 42, 3, -135, -45 + 45))], { note: 'œil rayonnant' });

  // ======================= ÊTRES =======================
  def('creature', 'being', 'créature', BUST, { note: 'buste' });
  def('humanoid', 'being', 'humanoïde', [S(p.circle(0, -30, 10)), S(p.line(0, -20, 0, 12) + p.line(-24, -6, 24, -6) + p.line(0, 12, -17, 40) + p.line(0, 12, 17, 40))], { note: 'personnage' });
  def('beast', 'being', 'bête', [F(p.ellipse(0, 16, 17, 14)), F(p.circle(-24, -6, 8) + p.circle(-9, -22, 8) + p.circle(9, -22, 8) + p.circle(24, -6, 8))], { note: 'patte' });
  def('undead', 'being', 'mort-vivant', [S(BUST_BODY), S(p.circle(0, -16, 17)), F(p.circle(-7, -18, 5) + p.circle(7, -18, 5)), S(p.line(-6, -4, 6, -4))], { note: 'buste à tête de mort' });
  def('fiend', 'being', 'fiélon', [S(p.circle(0, -4, 15)), S('M-10 -16Q-26 -24 -24 -44Q-16 -28 -2 -20' + 'M10 -16Q26 -24 24 -44Q16 -28 2 -20'), S('M-30 42Q-30 16 0 14Q30 16 30 42')], { note: 'cornes' });
  def('celestial', 'being', 'céleste', [S(p.ellipse(0, -38, 17, 5)), S(p.circle(0, -14, 13)), S('M-32 40Q-32 6 0 6Q32 6 32 40')], { note: 'auréole' });
  def('fey', 'being', 'fée', [S('M0 -2C-14 -38 -44 -32 -38 -8C-34 6 -12 6 0 -2Z' + 'M0 -2C14 -38 44 -32 38 -8C34 6 12 6 0 -2Z' + 'M0 2C-10 14 -32 34 -18 38C-6 40 -2 22 0 2Z' + 'M0 2C10 14 32 34 18 38C6 40 2 22 0 2Z')], { note: 'papillon' });
  def('elemental', 'being', 'élémentaire', [S(p.poly(p.ngon(3, 40, -90))), S(p.circle(0, 6, 12))], { note: 'triangle des éléments' });
  def('construct', 'being', 'artificiel', [S(p.poly(p.star(8, 40, 29, -90))), S(p.circle(0, 0, 11))], { note: 'engrenage' });
  def('aberration', 'being', 'aberration', [S(p.circle(0, -16, 22)), F(p.circle(0, -16, 8)), S('M-14 4Q-24 22 -10 40M0 6Q8 24 -2 42M14 4Q26 20 14 38')], { note: 'œil à tentacules' });
  def('dragon', 'being', 'dragon', [S('M-40 20L0 -36L40 20Q28 8 18 20Q8 8 0 20Q-8 8 -18 20Q-28 8 -40 20Z')], { note: 'aile membraneuse' });
  def('giant', 'being', 'géant', [S(p.circle(0, -34, 8)), S('M-28 42L-28 -10Q-28 -24 0 -24Q28 -24 28 -10L28 42')], { note: 'carrure immense' });
  def('monstrosity', 'being', 'monstruosité', [S('M-38 -14Q0 -46 38 -14' + 'M-38 14Q0 46 38 14'), S('M-30 -22L-22 -4L-12 -28L-2 -6L8 -30L18 -6L28 -22' + 'M-30 22L-22 4L-12 28L-2 6L8 30L18 6L28 22')], { note: 'mâchoires' });
  def('ooze', 'being', 'vase', [S('M-38 32Q-42 4 -20 0Q-18 -26 2 -24Q24 -28 24 -4Q42 0 40 32Z'), S(p.circle(-6, 14, 5) + p.circle(12, -6, 4))], { note: 'flaque' });
  def('plant', 'being', 'plante / végétation', [S(p.line(0, 42, 0, -8)), S('M0 0Q-30 -2 -32 -30Q-6 -30 0 0Z' + 'M0 14Q26 12 30 -14Q6 -16 0 14Z')], { note: 'pousse' });
  def('spirit', 'being', 'esprit', [S('M-24 40L-24 -10Q-24 -38 0 -38Q24 -38 24 -10L24 40L12 30L0 40L-12 30Z'), F(p.circle(-9, -12, 5) + p.circle(9, -12, 5))], { note: 'fantôme' });
  def('corpse', 'being', 'créature morte', [S('M-24 40L-24 -14Q-24 -38 0 -38Q24 -38 24 -14L24 40'), S(p.line(0, -26, 0, 12) + p.line(-12, -14, 12, -14) + p.line(-38, 40, 38, 40))], { note: 'stèle' });
  def('crowd', 'being', 'chaque créature', [S(p.circle(-22, -4, 8) + p.circle(22, -4, 8) + p.circle(0, -20, 9)), S('M-40 30Q-40 8 -22 8Q-4 8 -4 30' + 'M4 30Q4 8 22 8Q40 8 40 30' + 'M-16 12Q-16 -8 0 -8Q16 -8 16 12')], { note: 'foule : toutes les créatures concernées' });
  def('double', 'being', 'double / copie', [S(p.circle(-10, -16, 12)), S('M-38 40Q-38 6 -10 6Q18 6 18 40'), D(p.circle(14, -20, 12)), D('M-2 2Q2 -2 14 -2Q42 -2 42 36')], { note: 'silhouette et son double' });
  def('steed', 'being', 'monture', [S('M-20 36L-26 0Q-28 -34 0 -34Q28 -34 26 0L20 36'), F(p.circle(-21, 8, 4) + p.circle(21, 8, 4) + p.circle(-14, -22, 4) + p.circle(14, -22, 4))], { note: 'fer à cheval' });
  def('hand', 'being', 'main spectrale', [S('M-18 -4L-18 26Q-18 40 0 40Q18 40 18 26L18 -4Z'), S(p.line(-13, -4, -13, -32) + p.line(-3, -4, -3, -40) + p.line(7, -4, 7, -38) + p.line(16, -4, 16, -28) + p.line(-18, 12, -34, -4))], { note: 'main' });
  def('point', 'being', 'point de l’espace', [S(p.line(0, -38, 0, 38) + p.line(-38, 0, 38, 0)), S(p.circle(0, 0, 12))], { note: 'croix de visée : un point choisi' });

  // ======================= CHOSES & NOTIONS =======================
  def('magic', 'thing', 'magie / sort', [F(p.poly(p.star(4, 42, 12)))], { note: 'étoile à quatre branches' });
  def('curse', 'thing', 'malédiction', [S(p.poly(p.star(5, 40, 16, 90)))], { note: 'étoile renversée' });
  {
    let d = '';
    let dots = '';
    for (let i = 0; i < 8; i++) {
      const a = i * 45;
      const u = p.pt(0, 0, 20, a);
      const v = p.pt(0, 0, 31, a);
      d += p.line(u[0], u[1], v[0], v[1]);
      const c = p.pt(0, 0, 35, a);
      dots += p.circle(c[0], c[1], 5);
    }
    def('disease', 'thing', 'maladie', [S(p.circle(0, 0, 20)), S(d), F(dots)], { note: 'germe' });
  }
  def('plane', 'thing', 'autre plan', [S(p.circle(-13, 0, 25)), S(p.circle(13, 0, 25))], { note: 'deux mondes qui se touchent' });
  def('location', 'thing', 'lieu', [S('M0 42C-10 26 -28 8 -28 -12A28 28 0 0 1 28 -12C28 8 10 26 0 42Z'), S(p.circle(0, -12, 10))], { note: 'repère' });
  def('object', 'thing', 'objet', [S(p.poly([[0, -40], [35, -20], [35, 20], [0, 40], [-35, 20], [-35, -20]])), F(p.poly([[0, -40], [35, -20], [0, 0], [-35, -20]])), S(p.line(0, 0, 0, 40))], { note: 'boîte au couvercle plein' });
  def('weapon', 'thing', 'arme', [S(p.line(0, -44, 0, 22) + p.line(-17, 22, 17, 22) + p.line(0, 22, 0, 38)), F(p.circle(0, 41, 5))], { note: 'épée' });
  def('door', 'thing', 'porte / fermeture', [S('M-24 42L-24 -20Q-24 -42 0 -42Q24 -42 24 -20L24 42'), F(p.circle(13, 8, 5))], { note: 'porte' });
  def('trap', 'thing', 'piège', [S('M-40 -2L-28 -24L-16 -2L-4 -24L8 -2L20 -24L32 -2' + 'M-40 6L-28 28L-16 6L-4 28L8 6L20 28L32 6'), S(p.line(-44, 2, 40, 2))], { note: 'mâchoires de piège' });
  def('thoughts', 'thing', 'pensées', [S('M-24 10Q-40 10 -38 -6Q-38 -20 -24 -20Q-22 -38 -2 -36Q14 -44 24 -28Q40 -28 40 -12Q42 4 26 8Q16 18 0 12Q-12 18 -24 10Z'), S(p.circle(-26, 26, 6) + p.circle(-36, 39, 4))], { note: 'bulle de pensée' });
  def('language', 'thing', 'langage', [S(p.rect(-28, -34, 56, 68)), W(p.line(-18, -18, 18, -18) + p.line(-18, -4, 18, -4) + p.line(-18, 10, 10, 10) + p.line(-18, 24, 14, 24))], { note: 'page écrite' });
  def('memory', 'thing', 'mémoire', [S(p.circle(0, 0, 38)), S(p.arcArrow(0, 0, 22, 60, -230, 12)), F(p.circle(0, 0, 4))], { note: 'retour en arrière' });
  def('life', 'thing', 'vie', [S(p.ellipse(0, -24, 12, 16)), S(p.line(0, -8, 0, 42) + p.line(-24, 4, 24, 4))], { note: 'ânkh' });
  def('lie', 'thing', 'mensonge', [S(p.line(0, -42, 0, 4) + p.line(0, 4, -18, 40) + p.line(0, 4, 18, 40))], { note: 'langue fourchue' });
  def('future', 'thing', 'avenir', [S('M-36 12Q0 -14 36 12Q0 38 -36 12Z'), F(p.circle(0, 12, 7)), S(p.line(-24, -28, 24, -28)), S(p.head(34, -28, 0, 13))], { note: 'œil tourné vers l’avant' });
  def('sensor', 'thing', 'capteur magique', [S(p.circle(0, 0, 40)), S('M-26 0Q0 -20 26 0Q0 20 -26 0Z'), F(p.circle(0, 0, 6))], { note: 'œil flottant' });
  def('light', 'thing', 'lumière', [S(p.poly([[-16, -28], [16, -28], [22, 22], [-22, 22]])), S(p.arc(0, -28, 9, 180, 360) + p.line(-28, 30, 28, 30)), F('M0 -16Q10 -2 0 12Q-10 -2 0 -16Z')], { note: 'lanterne' });
  def('darkness', 'thing', 'ténèbres', [F(p.circle(0, 0, 32)), W(p.circle(0, 0, 41))], { note: 'orbe noir' });
  def('cloud', 'thing', 'brume / nuage', [S('M-30 14Q-42 14 -42 2Q-42 -12 -28 -12Q-26 -30 -8 -30Q6 -40 18 -26Q36 -28 38 -10Q46 0 38 12Q34 16 26 14Z'), W(p.line(-34, 26, 22, 26) + p.line(-22, 36, 34, 36))], { note: 'nuage' });
  def('water', 'thing', 'eau', [S('M-40 -18Q-30 -28 -20 -18Q-10 -8 0 -18Q10 -28 20 -18Q30 -8 40 -18' + 'M-40 2Q-30 -8 -20 2Q-10 12 0 2Q10 -8 20 2Q30 12 40 2' + 'M-40 22Q-30 12 -20 22Q-10 32 0 22Q10 12 20 22Q30 32 40 22')], { note: 'vagues' });
  def('earth', 'thing', 'terre / pierre', [S(p.poly([[-38, 30], [-32, -6], [-12, -30], [14, -26], [34, -6], [40, 30]])), W('M-6 -26L2 -8L-8 6L4 30')], { note: 'rocher' });
  def('wind', 'thing', 'vent', [S('M-40 -14L14 -14Q28 -14 28 -26Q28 -36 18 -36' + 'M-40 4L26 4Q38 4 38 16Q38 28 26 28' + 'M-40 22L0 22')], { note: 'souffle' });
  {
    let d = rays(0, 0, 0, 42, 6, -90, 270);
    d += p.poly(p.ngon(6, 16, -90)) + p.poly(p.ngon(6, 31, -90));
    def('web', 'thing', 'toile', [W(d)], { note: 'toile d’araignée' });
  }
  def('wall', 'thing', 'mur', [S(p.rect(-40, -24, 80, 48)), W(p.line(-40, 0, 40, 0) + p.line(-12, -24, -12, 0) + p.line(16, -24, 16, 0) + p.line(2, 0, 2, 24) + p.line(-26, 0, -26, 24) + p.line(28, 0, 28, 24))], { note: 'briques' });
  def('terrain', 'thing', 'terrain difficile', [S(p.line(-42, 30, 42, 30)), S(p.poly([[-34, 30], [-24, 8], [-14, 30]], false) + p.poly([[-8, 30], [4, 0], [16, 30]], false) + p.poly([[20, 30], [29, 14], [38, 30]], false))], { note: 'éboulis' });
  def('illusory', 'thing', 'image illusoire', [D(p.rect(-38, -38, 76, 76)), S(p.poly(p.ngon(3, 22, -90, 0, 4)))], { note: 'cadre en pointillés' });
  def('sound', 'thing', 'son', [S(p.line(12, -38, 12, 22)), F(p.ellipse(0, 24, 13, 9)), S('M12 -38Q32 -32 28 -12')], { note: 'note de musique' });
  def('food', 'thing', 'nourriture & boisson', [S('M-24 -36L24 -36Q24 0 0 6Q-24 0 -24 -36Z'), S(p.line(0, 6, 0, 32) + p.line(-16, 34, 16, 34))], { note: 'coupe' });
  def('structure', 'thing', 'abri / bâtiment', [S(p.poly([[-34, 38], [-34, -2], [0, -34], [34, -2], [34, 38]])), S(p.rect(-8, 14, 16, 24))], { note: 'maison' });
  def('barrier', 'thing', 'barrière de force', [S(p.arc(0, 24, 38, 180, 360) + p.line(-46, 24, 46, 24)), D(p.arc(0, 24, 24, 180, 360))], { note: 'dôme' });

  // ======================= ZONES =======================
  def('sphere', 'area', 'sphère (rayon)', [S(p.circle(0, 0, 38)), D(p.ellipse(0, 0, 38, 12))], { note: 'globe ; nombre = rayon' });
  def('cube', 'area', 'cube (arête)', [S(p.rect(-36, -18, 52, 52)), S(p.poly([[-36, -18], [-20, -34], [32, -34], [32, 18], [16, 34]], false) + p.line(16, -18, 32, -34))], { note: 'cube en fil de fer ; nombre = arête' });
  def('cone', 'area', 'cône (longueur)', [S('M-38 0L30 -30A42 42 0 0 1 30 30Z'), F(p.circle(-38, 0, 6))], { note: 'part du point de départ ; nombre = longueur' });
  def('line', 'area', 'ligne (longueur)', [S(p.rect(-38, -9, 80, 18)), F(p.circle(-38, 0, 6))], { note: 'nombre = longueur' });
  def('cylinder', 'area', 'cylindre (rayon)', [S(p.ellipse(0, -26, 30, 10)), S(p.line(-30, -26, -30, 26) + p.line(30, -26, 30, 26) + 'M-30 26A30 10 0 0 0 30 26')], { note: 'nombre = rayon ; ↕ = hauteur' });
  def('square', 'area', 'surface carrée (côté)', [S(p.rect(-36, -36, 72, 72)), W(p.line(-36, 12, 12, -36) + p.line(-36, 36, 36, -36) + p.line(-12, 36, 36, -12))], { note: 'sol hachuré ; nombre = côté' });
  def('dimW', 'area', 'largeur', [S(p.line(-34, 0, 34, 0)), S(p.head(-42, 0, 180, 14) + p.head(42, 0, 0, 14)), W(p.line(-44, -16, -44, 16) + p.line(44, -16, 44, 16))], { note: '↔' });
  def('dimH', 'area', 'hauteur', [S(p.line(0, -34, 0, 34)), S(p.head(0, -42, -90, 14) + p.head(0, 42, 90, 14)), W(p.line(-16, -44, 16, -44) + p.line(-16, 44, 16, 44))], { note: '↕' });
  def('dimT', 'area', 'épaisseur', [S(p.line(-10, -36, -10, 36) + p.line(10, -36, 10, 36)), S(p.head(-10, 0, 0, 12) + p.head(10, 0, 180, 12)), W(p.line(-42, 0, -14, 0) + p.line(14, 0, 42, 0))], { note: '→|←' });

  // ======================= FILTRES =======================
  def('willing', 'filter', 'consentante', [S(p.poly([[-30, 2], [-8, 26], [32, -26]], false))], { note: '✓' });
  def('chosen', 'filter', 'de votre choix', [S(p.poly([[-38, -32], [38, -32], [8, 6], [8, 36], [-8, 28], [-8, 6]]))], { note: 'entonnoir : vous triez' });
  def('against', 'filter', 'contre la cible', [S(p.circle(10, -14, 11)), S('M-14 40Q-14 10 10 10Q34 10 34 40'), S(p.line(-42, -42, -16, -16)), S(p.head(-12, -12, 45, 14))], { note: 'ceux qui agissent contre la cible' });

  // ======================= MARQUES =======================
  {
    const h = p.ngon(6, 40, 0);
    const left = [[0, -34.64], h[4], h[3], h[2], [0, 34.64]];
    def('half', 'mark', 'moitié si sauvegarde réussie', [S(p.poly(h)), F(p.poly(left))], { note: 'hexagone à moitié plein' });
    def('success', 'mark', 'seulement si sauvegarde réussie', [S(p.poly(h)), S(p.poly([[-18, 0], [-5, 14], [20, -14]], false))], { note: 'hexagone coché' });
    def('fail', 'mark', 'si sauvegarde ratée', [F(p.poly(h))], { note: 'hexagone plein' });
    def('always', 'mark', 'sans jet (s’applique toujours)', [D(p.poly(h))], { note: 'hexagone en pointillés' });
  }
  def('miss', 'mark', 'si l’attaque rate', [S(p.circle(0, 0, 30)), S(p.line(0, -44, 0, -22) + p.line(0, 22, 0, 44) + p.line(-44, 0, -22, 0) + p.line(22, 0, 44, 0)), S(p.line(-13, -13, 13, 13) + p.line(-13, 13, 13, -13))], { note: 'viseur barré' });
  def('halfMiss', 'mark', 'moitié si l’attaque rate', [S(p.circle(0, 0, 30)), S(p.line(0, -44, 0, -22) + p.line(0, 22, 0, 44) + p.line(-44, 0, -22, 0) + p.line(22, 0, 44, 0)), F('M0 -30A30 30 0 0 0 0 30Z')], { note: 'viseur à moitié plein' });
  def('fall', 'mark', 'chute', [S(p.line(0, -42, 0, 18)), S(p.head(0, 28, 90, 16)), S(p.line(-30, 40, 30, 40))], { note: 'flèche vers le sol' });
  def('hit', 'mark', 'à votre prochain coup au but', [S(p.circle(0, 0, 30)), S(p.line(0, -44, 0, -22) + p.line(0, 22, 0, 44) + p.line(-44, 0, -22, 0) + p.line(22, 0, 44, 0)), F(p.circle(0, 0, 11))], { note: 'viseur plein' });
  def('startTurn', 'mark', 'au début de son tour', [S(p.line(-30, 0, 40, 0) + p.line(40, -12, 40, 12)), F(p.circle(-32, 0, 10))], { note: '●── : le point marque le début du tour' });
  def('endTurn', 'mark', 'à la fin de son tour', [S(p.line(-40, 0, 30, 0) + p.line(-40, -12, -40, 12)), F(p.circle(32, 0, 10))], { note: '──● : le point marque la fin du tour' });
  def('each', 'mark', 'à chaque tour', [S(p.arcArrow(0, 0, 30, -60, 235, 14))], { note: 'boucle : se répète' });
  def('enter', 'mark', 'en entrant dans la zone', [S(p.rect(2, -34, 38, 68)), S(p.line(-42, 0, 14, 0)), S(p.head(24, 0, 0, 14))], { note: 'flèche qui entre dans la zone' });
  def('endSpell', 'mark', 'quand le sort prend fin', [S(p.line(-40, 0, 24, 0) + p.line(30, -26, 30, 26)), F(p.circle(-40, 0, 6))], { note: 'ligne qui bute sur la fin' });
  def('repeatSave', 'mark', 'nouveau jet à chaque tour pour y mettre fin', [S(p.poly(p.ngon(6, 18, 0))), S(p.arcArrow(0, 0, 36, -60, 235, 13))], { note: 'hexagone dans une boucle' });
  def('plus', 'mark', 'plus', [S(p.line(-24, 0, 24, 0) + p.line(0, -24, 0, 24))], { aspect: 0.6 });
  def('minus', 'mark', 'moins', [S(p.line(-24, 0, 24, 0))], { aspect: 0.6 });
  def('times', 'mark', 'fois', [S(p.line(-16, -16, 16, 16) + p.line(-16, 16, 16, -16))], { aspect: 0.55 });
  def('set', 'mark', 'devient égal à', [S(p.line(-24, -9, 24, -9) + p.line(-24, 9, 24, 9))], { aspect: 0.6 });
  def('upto', 'mark', 'jusqu’à', [S(p.poly([[24, -32], [-22, -10], [24, 12]], false) + p.line(-22, 30, 24, 30))], { aspect: 0.6 });
  def('halfOp', 'mark', 'de moitié', [S(p.circle(0, 0, 28)), F('M0 -28A28 28 0 0 0 0 28Z')], { aspect: 0.7, note: 'disque à moitié plein' });
  def('or', 'mark', 'ou (au choix)', [S(p.poly([[0, -22], [18, 0], [0, 22], [-18, 0]]))], { aspect: 0.5, note: 'losange vide entre les options' });
  def('upSlot', 'mark', 'par niveau d’emplacement supérieur', [S(p.poly([[-26, 6], [0, -20], [26, 6]], false)), S(p.line(-26, 24, 26, 24))], { aspect: 0.7, note: 'chevron sur une marche' });
  def('upChar', 'mark', 'aux niveaux 5, 11 et 17 du personnage', [S(p.poly([[-26, 6], [0, -20], [26, 6]], false)), F(p.circle(-18, 24, 5) + p.circle(0, 24, 5) + p.circle(18, 24, 5))], { aspect: 0.7, note: 'chevron sur trois points' });
  def('sep', 'mark', 'séparateur', [F(p.circle(0, 0, 9))], { aspect: 0.35, hidden: true });

  // ======================= PLANS D'EXISTENCE =======================
  // Tous partagent le même cadre (double anneau = « un monde ») ; la marque
  // intérieure dit lequel. Éléments : signes alchimiques (△ feu, ▽ eau,
  // △ barré air, ▽ barré terre).
  const WORLD = [S(p.circle(0, 0, 42)), W(p.circle(0, 0, 34))];
  const planeDef = (id, fr, inner, note) => def(id, 'plane', fr, WORLD.concat(inner), { note });
  planeDef('material', 'plan matériel', [S(p.line(-26, 8, 26, 8)), S(p.poly([[-14, 8], [0, -14], [14, 8]], false))], 'horizon et montagne : notre monde');
  planeDef('feywild', 'Féerie', [S(p.circle(0, -11, 8) + p.circle(11, 0, 8) + p.circle(0, 11, 8) + p.circle(-11, 0, 8)), F(p.circle(0, 0, 4))], 'fleur');
  planeDef('shadowfell', 'Gisombre', [F('M8 -24A24 24 0 1 0 8 24A17 17 0 1 1 8 -24Z')], 'croissant noir');
  planeDef('planeFire', 'plan du Feu', [S(p.poly(p.ngon(3, 22, -90, 0, 4)))], '△ alchimique');
  planeDef('planeWater', 'plan de l’Eau', [S(p.poly(p.ngon(3, 22, 90, 0, -4)))], '▽ alchimique');
  planeDef('planeAir', 'plan de l’Air', [S(p.poly(p.ngon(3, 22, -90, 0, 4))), S(p.line(-20, 2, 20, 2))], '△ barré');
  planeDef('planeEarth', 'plan de la Terre', [S(p.poly(p.ngon(3, 22, 90, 0, -4))), S(p.line(-20, -2, 20, -2))], '▽ barré');
  planeDef('upper', 'plans Supérieurs', [S(p.line(0, 22, 0, -16)), S(p.head(0, -22, -90, 12)), W(p.arc(0, -4, 22, 200, 340))], 'flèche montante sous une voûte');
  planeDef('lower', 'plans Inférieurs', [S(p.line(0, -22, 0, 16)), S(p.head(0, 22, 90, 12)), W(p.arc(0, 4, 22, 20, 160))], 'flèche descendante dans un creux');
  planeDef('ethereal', 'plan Éthéré', [D(p.circle(0, 0, 20))], 'cercle en pointillés : le monde voilé');
  planeDef('astral', 'plan Astral', [F(p.poly(p.star(4, 22, 7)))], 'étoile');
  planeDef('farRealm', 'Royaume lointain', [S(p.circle(0, -6, 11)), F(p.circle(0, -6, 4)), W('M-10 4Q-16 14 -8 24M0 6Q4 16 -2 26M10 4Q16 14 8 24')], 'œil à tentacules');
  planeDef('anyPlane', 'autre plan (au choix)', [S(p.circle(-9, 0, 15)), S(p.circle(9, 0, 15))], 'deux mondes qui se touchent');

  // ======================= TAILLES =======================
  [['T', 'Très petite', 0.22], ['S', 'Petite', 0.36], ['M', 'Moyenne', 0.5], ['L', 'Grande', 0.64], ['H', 'Très grande', 0.8], ['G', 'Gigantesque', 0.96]].forEach(([k, fr, f]) => {
    const s = 80 * f;
    def('size' + k, 'size', fr, [S(p.rect(-40, -40, 80, 80)), F(p.rect(-40, 40 - s, s, s))], { note: 'carré plein : la taille dans son cadre' });
  });

  // ======================= ENTITÉS & DÉTAILS =======================
  def('cr', 'mark', 'indice de dangerosité (FP)', [S(p.line(-30, 30, 26, -26) + p.line(30, 30, -26, -26)), S(p.line(-34, 18, -18, 34) + p.line(34, 18, 18, 34)), F(p.circle(0, -38, 5))], { note: 'épées croisées' });
  def('lvl', 'mark', 'niveau du sort', [F(p.poly([[-16, 14], [16, 14], [0, -26]])), S(p.arc(0, 60, 48, 230, 310))], { aspect: 0.7, note: 'dent du pourtour : « + niveau » du sort lancé' });
  def('darkvision', 'stat', 'vision dans le noir', [F(p.circle(0, 0, 40)), { d: EYE.replace(/38/g, '28').replace(/30/g, '22'), t: 'k' }], { note: 'œil évidé dans le noir' });
  def('telepathy', 'stat', 'télépathie', [S(p.circle(-18, 0, 12)), S(p.circle(18, 0, 12)), W(p.arc(0, 0, 30, 200, 340) + p.arc(0, 0, 30, 20, 160))], { note: 'deux esprits reliés' });
  def('except', 'filter', 'sauf', [S('M-20 -34L-34 -34L-34 34L-20 34M20 -34L34 -34L34 34L20 34'), S(p.line(-24, 0, 24, 0))], { note: 'crochets barrés : les êtres qui suivent ne sont pas affectés' });
  def('spread', 'filter', 'à moins de … les unes des autres', [F(p.circle(-34, 0, 8) + p.circle(34, 0, 8)), S(p.line(-18, 0, 18, 0)), S(p.head(-24, 0, 180, 11) + p.head(24, 0, 0, 11))], { note: 'écart maximal entre les cibles' });
  def('follow', 'area', 'la zone vous suit', [F(p.circle(22, 0, 10)), S(p.poly([[-6, -16], [6, 0], [-6, 16]], false) + p.poly([[-24, -16], [-12, 0], [-24, 16]], false) + p.poly([[-42, -16], [-30, 0], [-42, 16]], false))], { note: 'la zone se déplace avec son centre' });
  def('dim', 'thing', 'lumière faible', [D(p.poly([[-16, -28], [16, -28], [22, 22], [-22, 22]])), S(p.line(-28, 30, 28, 30)), D(p.arc(0, -28, 9, 180, 360))], { note: 'lanterne en pointillés' });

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
  LEX.get = function get(id) {
    if (!id) return null;
    if (LEX.items[id]) return LEX.items[id];
    const [base, param] = String(id).split(':');
    const it = LEX.items[base];
    if (!it) return null;
    let parts = it.parts.slice();
    let fr = it.fr;
    if (['save', 'check', 'score'].includes(base) && LEX.abilities[param]) {
      parts = parts.concat([spoke(LEX.abilities[param].dir, base === 'check' ? 34 : 37)]);
      fr = it.fr + (/^[AEIOUÉ]/.test(LEX.abilities[param].fr) ? ' d’' : ' de ') + LEX.abilities[param].fr;
    } else if (base === 'attack' && ATTACK_MARK[param]) {
      parts = parts.concat(ATTACK_MARK[param]);
      fr = it.fr + ' ' + LEX.attackKinds[param].fr;
    }
    return Object.assign({}, it, { id, parts, fr });
  };

  // Liste des objets possibles d'une clause (pour l'éditeur)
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

  if (typeof module !== 'undefined' && module.exports) module.exports = LEX;
})(typeof window !== 'undefined' ? window : globalThis);

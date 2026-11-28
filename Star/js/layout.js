/* Star — mise en page : sort (en-tête + programme) → scène (jetons + tracés).
 *
 * Le visuel est celui du spell signature (V6) ; la logique est celle du Sceau.
 *
 *   CŒUR (core)   les données fixes, qui n'agissent pas sur la logique du sort ;
 *                  12 emplacements (0 = midi), comme le spell signature
 *     rosace       niveau : un pétale par niveau (1 = ovale ; vide = sort mineur)
 *     barres       incantation, en 0 · 4 · 8 : réaction = 0 ; action bonus = 4 et 8 ;
 *                  action = 0, 4 et 8 ; sinon des perles à midi (nombre + unité)
 *     perles       composantes entre les barres : S à 2 h, M à 6 h (puis le coût),
 *                  V à 10 h ; déclencheur après midi
 *   CORPS (body)  l'anneau qui porte la constellation ; l'ŒIL à midi :
 *                  cercle intérieur = rituel, point = concentration ; la PORTÉE
 *                  juste après l'œil (sens horaire), la DURÉE juste avant
 *   VEINES        chaque bloc du programme est un satellite. Les blocs du premier
 *                  niveau sont posés sur le corps ; un sous-bloc s'accroche à son
 *                  parent par une ARTÈRE. Si possible la chaîne s'ENROULE autour
 *                  du corps (artères en arcs, seconde issue sur l'orbite
 *                  suivante) ; sinon elle part en éventail vers l'extérieur.
 *     portée       cercle plein ; au centre : pour qui (∀ seul : son sujet est
 *                  la première perle de la bordure)
 *     condition    cercle épais ; au centre : le jet. L'issue se lit à sa place :
 *                  RÉUSSI (la cible réussit, l'attaque touche) = on continue le
 *                  cercle (même orbite, sens horaire) ; ÉCHOUÉ = on s'en va
 *                  (orbite suivante, vers l'extérieur). La marque de l'issue
 *                  est un nerf posé sur l'artère (traits toujours pleins).
 *                  Une issue qui n'est que la moitié des dégâts de l'autre :
 *                  trait court, sans nerf, qui finit sur une perle « ½ »
 *     moment       double cercle ; au centre : quand
 *     suite        cercle pointillé ; ses blocs sont reliés par des flèches
 *     effet        cercle fin ; au centre : l'objet
 *   ORGANES       les perles posées sur le bord d'une veine, une donnée par
 *                  perle, lues dans le sens horaire en partant du côté du cœur.
 *
 * Aucun chevauchement : chaque sous-arbre occupe son propre secteur angulaire
 * (un disque est toujours contenu dans le cône issu du centre qui l'entoure),
 * et un enfant est toujours plus loin du centre que son parent.
 */
(function (root) {
  'use strict';
  const SC = root.SC;
  const LEX = SC.lex;
  const p = SC.P;

  const G = (SC.geom = {
    RC: 150, // rayon du cœur
    RB: 255, // rayon du corps (1,7 × le cœur, comme le spell signature)
    BC: 22, // rayon des perles du cœur
    EYE: 27, // rayon de l'œil
    VEIN: 58, // rayon de base d'une veine
    BEAD: 0.3, // rayon d'une perle / rayon de sa veine
    BEAD_MIN: 15, // perle la plus petite admise avant d'agrandir la veine
    LINK: 46, // longueur de base d'une artère
    HALF: 18, // rayon de la perle « ½ » au bout d'un trait d'issue (dégâts divisés par deux)
  });
  G.ROSE = G.RC - G.BC - 10; // pointe des pétales
  // une veine posée sur le corps (et ses perles) ne doit pas toucher les perles du cœur
  G.ON_BODY_MAX = (G.RB - (G.RC + G.BC) - 6) / (1 + G.BEAD);
  // couleurs : une par sorte de veine et par donnée du cœur (bouton N&B = tout à l'encre)
  const PALETTE = {
    scope: '#2f6fc4', test: '#c0392b', pick: '#c0392b', half: '#c0392b', when: '#2e8b57', seq: '#7f8c8d', all: '#7f8c8d', card: '#8e44ad', stat: '#8e44ad', effect: '#d35400',
    level: '#b7950b', casting: '#795548', components: '#16a085', range: '#c2185b', duration: '#689f38',
  };

  const deg = (r) => (r * 180) / Math.PI;
  const asinD = (x) => deg(Math.asin(Math.max(-1, Math.min(1, x))));
  const norm = (a) => ((a % 360) + 360) % 360;

  // ---------- jetons ----------
  const tg = (id, extra) => Object.assign({ kind: 'g', id }, extra || {});
  const tn = (n, extra) => Object.assign({ kind: 'num', n }, extra || {});
  const td = (d, extra) => Object.assign({ kind: 'die', d }, extra || {});
  const tf = (a, b, extra) => Object.assign({ kind: 'frac', a, b }, extra || {});
  // une issue de tirage : une valeur (« 1 ») ou un intervalle (« 2–6 »)
  const tr = (a, b, extra) => (a === b ? tn(a, extra) : Object.assign({ kind: 'range', a, b }, extra || {}));
  const W1 = (t) => Object.assign(t, { word: true });
  // le sens exact d'un jeton, montré au survol (nombres surtout : « rayon : 20 pieds »)
  const Sy = (R, say) => Object.assign({}, R, { say });
  const UNITW = { round: ['round', 'rounds'], minute: ['minute', 'minutes'], hour: ['heure', 'heures'], day: ['jour', 'jours'], year: ['an', 'ans'], action: ['action', 'actions'], bonus: ['action bonus', 'actions bonus'], reaction: ['réaction', 'réactions'] };
  const unitW = (u, n) => (UNITW[u] ? UNITW[u][n > 1 ? 1 : 0] : u);

  function aspectOf(t, mode) {
    if (t.kind === 'num') return SC.numAspect(t.n, mode);
    if (t.kind === 'frac') return mode === 'arabic' ? 0.32 * Math.max(String(t.a).length, String(t.b).length) + 0.2 : 0.5;
    if (t.kind === 'die') return SC.dieAspect(t.d);
    if (t.kind === 'range') return SC.rangeAspect(t.a, t.b, mode);
    const it = LEX.get(t.id);
    return it ? it.aspect : 1;
  }
  function colorOf(id, theme) {
    const it = LEX.get(id);
    if (!it) return null;
    const c = it.color || (LEX.cats[it.cat] || {}).color;
    return c ? SC.tone(c, theme) : null;
  }
  const crTokens = (cr, R) => (cr ? [tg('cr', R), tg('upto', R), cr.b ? tf(cr.a, cr.b, Sy(R, `FP ${cr.a}/${cr.b}`)) : tn(cr.n, Sy(R, `FP ${cr.n}`))] : []);
  // verbes : la plupart sont un glyphe ; ceux qui MULTIPLIENT s'écrivent « · n »
  // (résistance · ½, immunité et « empêcher » · 0, vulnérabilité · 2)
  const MUL = { resist: [1, 2], immune: 0, prevent: 0, vulnerable: 2 };
  const MUL_SAY = { resist: '½ : résistance (divisé par deux)', immune: '0 : immunité (réduit à rien)', prevent: '0 : empêché (réduit à rien)', vulnerable: '2 : vulnérabilité (doublé)' };
  function verbTok(verb, R) {
    if (!(verb in MUL)) return [tg(verb, R)];
    const m = MUL[verb];
    return [tg('times', R), Array.isArray(m) ? tf(m[0], m[1], Sy(R, MUL_SAY[verb])) : tn(m, Sy(R, MUL_SAY[verb]))];
  }
  SC.verbTok = verbTok;
  // durée : nombre + sablier de rang ; instantané = 0 sablier
  function durTok(n, unit, R, dice) {
    if (unit === 'instant') return [tn(0, Sy(R, '0 : durée nulle (instantané)')), tg('round', R)];
    // une durée tirée aux dés : les dés, puis le sablier (« 3 □ ⧗ » = 3d6 minutes)
    if (dice) return [tn(dice.n, Sy(R, `${dice.n} dé${dice.n > 1 ? 's' : ''} de durée`)), td(dice.d, Sy(R, `durée : ${dice.n}d${dice.d} ${unitW(unit, 2)}`)), tg(unit, R)];
    return n !== 1 ? [tn(n, Sy(R, `${n} ${unitW(unit, n)}`)), tg(unit, R)] : [tg(unit, R)];
  }

  // groupes de perles : un jeton marqué « word » commence un nouveau groupe
  function groupsOf(items) {
    const out = [];
    for (const t of items) {
      if (!out.length || t.word || t.brk) out.push([]);
      out[out.length - 1].push(Object.assign({}, t, { word: false, brk: false }));
    }
    return out;
  }

  // ---------- flux horizontal dans un rectangle (centre des veines, fiches) ----------
  function rectFlow(items, rect, scene, mode, opt = {}) {
    if (!items.length) return;
    const { lines, h, lineGap, lineW, gapK } = flowLines(items, rect, mode, opt);
    const totalH = lines.length * h + (lines.length - 1) * lineGap;
    let y = rect.y + (rect.h - totalH) / 2 + h / 2;
    for (const ln of lines) {
      const Wd = lineW(ln, h);
      let x = rect.x + (rect.w - Wd) / 2;
      ln.forEach((t, i) => {
        if (i) x += t.word ? h * 0.42 : h * gapK;
        const w = h * aspectOf(t, mode);
        scene.tokens.push(Object.assign({}, t, { x: x + w / 2, y, h, w }));
        x += w;
      });
      y += h + lineGap;
    }
  }
  // l'agencement en lignes (et la hauteur des jetons) d'un flux dans un rectangle
  function flowLines(items, rect, mode, opt = {}) {
    const gapK = opt.gap || 0.16;
    const lineGap = rect.h * 0.08;
    const lineW = (line, h) => line.reduce((s, t, i) => s + h * aspectOf(t, mode) + (i ? (t.word ? h * 0.42 : h * gapK) : 0), 0);
    const fit = (lines) => {
      let h = (rect.h - (lines.length - 1) * lineGap) / lines.length;
      for (const ln of lines) h = Math.min(h, rect.w / lineW(ln, 1));
      return Math.min(h, opt.hMax || Infinity);
    };
    let lines = [items];
    let h = fit(lines);
    if (h < rect.h * 0.62 && items.length > 2) {
      let best = null;
      for (let k = 1; k < items.length; k++) {
        if (!opt.anyBreak && !items[k].brk && !items[k].word) continue;
        const cand = [items.slice(0, k), items.slice(k)];
        const hh = fit(cand);
        if (!best || hh > best.h) best = { lines: cand, h: hh };
      }
      if (best && best.h > h * 1.15) { lines = best.lines; h = best.h; }
      // plusieurs noms (Aura of Purity : sept états) : une grille de 3 lignes ou plus, si elle les agrandit
      if (opt.anyBreak && items.length > 4) {
        for (let n = 3; n <= Math.ceil(Math.sqrt(items.length * 1.6)); n++) {
          // découpe équilibrée en n lignes (largeur cumulée)
          const ws = items.map((t, i) => aspectOf(t, mode) + (i ? gapK : 0));
          const tot = ws.reduce((s, x) => s + x, 0);
          const cand = [];
          let cur = [];
          let acc = 0;
          items.forEach((t, i) => {
            if (cur.length && acc + ws[i] / 2 > (tot * (cand.length + 1)) / n && cand.length < n - 1) { cand.push(cur); cur = []; }
            cur.push(t);
            acc += ws[i];
          });
          cand.push(cur);
          const hh = fit(cand);
          if (hh > h * 1.08) { lines = cand; h = hh; }
        }
      }
    }
    return { lines, h, lineGap, lineW, gapK };
  }
  // Lisibilité de l'écriture : la plus petite syllabe d'un centre de veine de rayon r
  // (même calcul que drawVein). Un nom écrit est fin : sous S_MIN, la veine grandit.
  const S_MIN = 16;
  const GROW_MAX = 1.7;
  function centerItems(v) {
    return (v.center || []).map((t, i) => Object.assign({}, t, i ? { brk: true } : {}));
  }
  // Le centre d'une veine : le rectangle inscrit dans le disque libre (rayon F) qui donne
  // les plus grands jetons. Un nom écrit est plus large que haut (2 syllabes ≈ 2,2 : 1) :
  // un rectangle couché lui donne près d'un tiers de hauteur en plus que le carré inscrit.
  const CENTER_ASPECTS = [0.62, 0.8, 1, 1.25, 1.6, 2, 2.5, 3.1];
  const CENTER_OPT = { gap: 0.14, anyBreak: true };
  function bestCenterRect(items, cx, cy, F, mode) {
    let best = null;
    for (const a of CENTER_ASPECTS) {
      const hh = (2 * F) / Math.sqrt(1 + a * a);
      const rect = { x: cx - (a * hh) / 2, y: cy - hh / 2, w: a * hh, h: hh };
      const { h } = flowLines(items, rect, mode, CENTER_OPT);
      if (!best || h > best.h * 1.001) best = { rect, h };
    }
    return best;
  }
  const centerFree = (v, r, b) => r - b - Math.max(3, r * 0.06) - (v.kind === 'card' ? Math.max(5, r * 0.1) : 0);
  function centerSyllable(v, r, b, mode) {
    const items = centerItems(v);
    const units = items.map((t) => (t.kind === 'g' ? (LEX.get(t.id) || {}).unit || 0 : 0));
    if (!units.some(Boolean)) return Infinity;
    const { h } = bestCenterRect(items, 0, 0, centerFree(v, r, b), mode);
    return h * Math.min(...units.filter(Boolean));
  }

  // ---------- quantités (comme le Sceau) ----------
  function qtyItems(q, ref) {
    if (!q) return [];
    const out = [];
    const R = { ref };
    if (q.times > 1) out.push(tn(q.times, Sy(R, `${q.times} fois`)), tg('times', R));
    if (q.op === 'set') out.push(tg('set', R));
    if (q.op === 'minus') out.push(tg('minus', R));
    if (q.op === 'times') out.push(tg('times', R));
    if (q.op === 'upto') out.push(tg('upto', R));
    if (q.op === 'all') out.push(tg('infinite', R));
    if (q.dice) out.push(tn(q.dice.n, Sy(R, `${q.dice.n} dé${q.dice.n > 1 ? 's' : ''}`)), td(q.dice.d, R));
    // un second dé : « 2d8 + 1d6 »
    if (q.plus) out.push(tg('plus', R), tn(q.plus.n, Sy(R, `+ ${q.plus.n} dé${q.plus.n > 1 ? 's' : ''}`)), td(q.plus.d, R));
    if (q.n != null && q.op !== 'all' && !(q.op === 'half' && !q.dice && q.n == null)) {
      if (q.dice) out.push(tg('plus', R));
      out.push(tn(q.n, Sy(R, q.dice ? `+ ${q.n} (valeur fixe)` : `${q.n}${q.unit && UNITW[q.unit] ? ' ' + unitW(q.unit, q.n) : ''}`)));
    }
    if (q.bonus) out.push(tg('plus', R), tn(q.bonus, Sy(R, `+ ${q.bonus} (valeur fixe)`)));
    if (q.mod) { if (out.length) out.push(tg('plus', R)); out.push(tg('mod', R)); }
    if (q.lvl) out.push(tg('plus', R), tg('lvl', R));
    if (q.n2) out.push(W1(tg('dim', R)), tn(q.n2, Sy(R, `${q.n2} pieds de lumière faible en plus`)));
    if (q.unit && LEX.items[q.unit]) out.push(tg(q.unit, R));
    if (q.op === 'half') out.push(tg('times', R), tf(1, 2, Sy(R, '½ : la moitié'))); // la moitié = · ½
    // une fraction : « 4 pieds de déplacement par pied » = · ¼
    if (q.frac) out.push(tg('times', R), tf(q.frac[0], q.frac[1], Sy(R, `${q.frac[0]}/${q.frac[1]} : multiplié par ${q.frac[0]}/${q.frac[1]}`)));
    // les valeurs gardées d'un tirage relancé (« rerolling any 8 » = 1–7)
    if (q.range) out.push(W1(tr(q.range[0], q.range[1], Sy(R, `on garde les valeurs ${q.range[0]} à ${q.range[1]} (on relance les autres)`))));
    // un renvoi : « la moitié DES DÉGÂTS infligés » (· ½ éclat)
    if (q.of === 'damage') out.push(tg('damage', Sy(R, 'des dégâts infligés par le sort')));
    // un plafond : « ≤ 12d10 »
    if (q.max) {
      out.push(tg('upto', Sy(R, 'au plus')));
      if (q.max.dice) out.push(tn(q.max.dice.n, Sy(R, `au plus ${q.max.dice.n} dés`)), td(q.max.dice.d, R));
      else if (q.max.n != null) out.push(tn(q.max.n, Sy(R, `au plus ${q.max.n}`)));
    }
    // la montée en niveau (q.scale) n'est pas dessinée : un sort lancé plus haut
    // est un autre sort, plus puissant
    return out;
  }
  SC.qtyItems = qtyItems;

  // ---------- portée : { centre = pour qui, perles = le reste } ----------
  function scopeParts(b, ref, theme) {
    const R = { ref };
    if (b.kind === 'self') return { center: [tg('self', R)], rest: [] };
    if (b.kind === 'summoned') return { center: [tg('summon', R)], rest: [] };
    const rest = [];
    if (b.area) {
      const a = b.area;
      const RA = { ref: ref + '.area' };
      const ORIG = { self: 'origine de la zone : vous (centrée sur vous ou partant de vous)', creature: 'origine de la zone : une créature', point: 'origine de la zone : un point que vous choisissez' };
      const og = a.origin === 'self' ? 'self' : a.origin === 'creature' ? 'creature' : 'point';
      rest.push(tg(og, Sy(RA, ORIG[og])));
      if (a.mobile) rest.push(tg('follow', Sy(RA, 'la zone vous suit (elle se déplace avec vous)')));
      // la forme, puis ses dimensions dans l'ordre (rayon/longueur, largeur, hauteur)
      const D1 = { sphere: 'rayon', cylinder: 'rayon', cube: 'arête', square: 'côté', cone: 'longueur', line: 'longueur', wall: 'longueur' }[a.shape] || 'taille';
      // plusieurs zones : « jusqu’à 4 × » devant la forme
      if (a.count > 1) { if (a.upTo) rest.push(tg('upto', RA)); rest.push(tn(a.count, Sy(RA, `${a.upTo ? 'jusqu’à ' : ''}${a.count} zones`)), tg('times', RA)); }
      rest.push(W1(tg(a.shape === 'wall' ? 'wallZone' : a.shape, RA)), tn(a.size, Sy(RA, `${D1} : ${a.size} pieds`)));
      if (a.size2) rest.push(tn(a.size2, Sy(RA, `${a.shape === 'wall' ? 'épaisseur' : 'largeur'} : ${a.size2} pieds`)));
      if (a.size3) rest.push(tn(a.size3, Sy(RA, `hauteur : ${a.size3} pieds`)));
    }
    // ∀ « chaque » + le nom : ∀ ens = chaque créature, ∀ humanus = chaque humanoïde.
    // Le ∀ est seul au centre ; son sujet (le nom) est la première perle de la bordure.
    const whoTok = tg(b.who || 'creature', Object.assign({ color: colorOf(b.who || 'creature', theme) }, R));
    const center = b.all ? [tg('crowd', Sy(R, 'chaque … (∀ au centre ; son sujet est la première perle de la bordure)'))] : [whoTok];
    if (b.all) rest.unshift(Object.assign(whoTok, { word: true, say: `sujet du ∀ : chaque ${((LEX.get(b.who || 'creature') || {}).fr || 'créature')}` }));
    if (!b.all && (b.count > 1 || b.upTo)) {
      const head = [];
      if (b.upTo) head.push(tg('upto', R));
      head.push(tn(b.count, Sy(R, `${b.upTo ? 'jusqu’à ' : ''}${b.count} cible${b.count > 1 ? 's' : ''}`)));
      head[0].word = true;
      rest.push(...head);
    }
    let first = true;
    const FSAY = { eye: 'filtre : que vous voyez', willing: 'filtre : consentante', chosen: 'filtre : de votre choix' };
    for (const f of b.filters || []) { rest.push(tg(f, Object.assign({ word: first, say: FSAY[f] }, R))); first = false; }
    if (b.maxSize) rest.push(W1(tg('upto', { ref: ref + '.size' })), tg('size' + b.maxSize, { ref: ref + '.size' }));
    if (b.maxHp) rest.push(W1(tg('hp', { ref: ref + '.hp', color: colorOf('hp', theme) })), tg('upto', { ref: ref + '.hp' }), tn(b.maxHp, { ref: ref + '.hp', say: `${b.maxHp} points de vie au plus` }));
    if (b.spread) rest.push(W1(tg('spread', { ref: ref + '.spread' })), tn(b.spread, { ref: ref + '.spread', say: `${b.spread} pieds au plus entre les cibles` }));
    // seuil de caractéristique : INT = < 4 (barré devant = « sauf » celles-là)
    if (b.abil) rest.push(...abilTokens(b.abil, { ref: ref + '.abil' }, true));
    // « sauf X » = X barré (l'inverse)
    (b.except || []).forEach((k, i) => rest.push(tg('~' + k, { ref: ref + '.except', color: colorOf(k, theme), word: i === 0 })));
    return { center, rest };
  }

  const TIMING_GLYPHS = {
    startTurn: ['startTurn'], endTurn: ['endTurn'], startEach: ['startTurn', 'each'], endEach: ['endTurn', 'each'],
    enter: ['enter'], moves: ['move'], casts: ['cast'], trigger: ['reaction'], action: ['action', 'each'], bonus: ['bonus', 'each'], hit: ['hit'], hitBy: ['against', 'hit'], damaged: ['damage', 'hp'], escape: ['action'], endSpell: ['endSpell'],
  };
  SC.timingGlyphs = TIMING_GLYPHS;
  const rollId = (r) => (r.kind === 'if' ? 'yes' : r.kind === 'save' ? 'save' + (r.ability ? ':' + r.ability : '') : r.kind === 'check' ? 'check' + (r.ability ? ':' + r.ability : '') : r.kind === 'attack' ? 'attack' + (r.attack ? ':' + r.attack : '') : 'noroll');
  SC.rollId = rollId;
  // un seuil de caractéristique : la caractéristique, « = », « < » (ou « > »), le nombre
  // (« Intelligence 4 ou moins » = INT = < 4) ; dans une portée, la caractéristique barrée = « sauf »
  function abilTokens(a, R, word) {
    const ab = (LEX.abilities[a.ab] || {}).fr || a.ab;
    const t0 = tg((a.neg ? '~' : '') + 'score:' + a.ab, Sy(R, a.neg ? `sauf les créatures qui ont ${SC.abilText ? SC.abilText(a) : ab}` : `caractéristique : ${ab}`));
    if (word) t0.word = true;
    return [t0, tg('set', R), tg(a.op === 'ge' ? 'gt' : 'lt', Sy(R, a.op === 'ge' ? 'ou plus (= >)' : 'ou moins (= <)')), tn(a.n, Sy(R, `${ab} ${a.n} ou ${a.op === 'ge' ? 'plus' : 'moins'}`))];
  }
  // une condition « si … » sur un fait : ses glyphes au centre du cercle de condition
  //   hp ≤ N : cœur ≤ N · hp = 0 : cœur = 0 · PV manquants : cœur < PV max
  //   type : le nom écrit (mortuus…) · état : le nom de l'état · compteur : N × l'issue du jet
  function predTokens(pr, R, theme) {
    const Sy2 = (s) => Object.assign({}, R, { say: s });
    if (pr.kind === 'hp' && pr.op === 'zero') return [tg('hp', Sy2('si ses points de vie tombent à 0')), tg('set', R), tn(0, Sy2('0'))];
    if (pr.kind === 'hp' && pr.op === 'missing') return [tg('hp', Sy2('s’il lui manque des points de vie')), tg('lt', R), tg('hpmax', R)];
    if (pr.kind === 'hp') return [tg('hp', Object.assign({ color: colorOf('hp', theme) }, R)), tg('upto', R), tn(pr.n, Sy2(`${pr.n} points de vie ou moins`))];
    if (pr.kind === 'is') return [tg(pr.who, Object.assign({ color: colorOf(pr.who, theme) }, Sy2('si c’est : ' + ((LEX.get(pr.who) || {}).fr || pr.who))))];
    if (pr.kind === 'has') return (pr.any || [pr.cond]).map((k) => tg(k, Object.assign({ color: colorOf(k, theme) }, Sy2('si elle est déjà : ' + ((LEX.get(k) || {}).fr || k)))));
    if (pr.kind === 'times') return [tn(pr.n, Sy2(`au bout de ${pr.n} fois`)), tg('times', R), tg(pr.of === 'success' ? 'success' : 'fail', R)];
    if (pr.kind === 'abil') return abilTokens(pr, R, false);
    return [tg('yes', R)];
  }
  SC.predTokens = predTokens;
  const branchGlyph = (r, win) => (r.kind === 'if' ? (win ? 'yes' : 'no') : r.kind === 'attack' ? (win ? 'hit' : 'miss') : win ? 'fail' : 'success');
  SC.branchGlyph = branchGlyph;
  // Ordre des issues d'un jet : RÉUSSI d'abord (on continue le cercle), ÉCHOUÉ
  // ensuite (on s'en va). « win » = le sort l'emporte : pour une attaque c'est
  // la réussite du jet (elle touche), pour une sauvegarde ou un test c'est
  // l'échec de la cible. Renvoie [clé, préfixe de ref, win, réussi].
  const branchOrder = (r) => {
    const W = ['win', '.w', true];
    const Lo = ['lose', '.l', false];
    return (r && (r.kind === 'attack' || r.kind === 'if') ? [W, Lo] : [Lo, W]).map((b, i) => b.concat([i === 0]));
  };
  SC.branchOrder = branchOrder;

  // ---------- perles (organes) ----------
  // Un jeton dans une perle : sa taille est réglée pour tenir dans le cercle.
  function beadToken(t, x, y, b, mode) {
    const a = aspectOf(t, mode);
    const h = Math.min(1.3 * b, (1.62 * b) / Math.max(0.01, a));
    return Object.assign({}, t, { x, y, h, w: h * a });
  }
  // pas angulaire (degrés) entre deux perles qui se touchent sur un cercle de rayon R
  const beadStep = (b, R) => 2 * asinD((b * 1.03) / R);
  const GAP_K = 0.5; // écart entre deux groupes, en fraction d'un pas
  // une perle qui porte un nom ÉCRIT est plus grande (l'écriture est fine) : ×1,9
  const BIG = 1.9;
  const fac = (t) => (t.kind === 'g' && (LEX.get(t.id) || {}).unit ? BIG : 1);
  function chainSpan(groups, b, R) {
    const items = [].concat(...groups);
    if (!items.length) return 0;
    return items.reduce((s, t) => s + beadStep(b * fac(t), R), 0) + (groups.length - 1) * beadStep(b, R) * GAP_K;
  }
  // positions (en degrés, à partir de 0) des centres des perles d'une chaîne
  function chainOffsets(groups, b, R) {
    const st = beadStep(b, R);
    const out = [];
    let a = 0;
    groups.forEach((g, gi) => {
      if (gi) a += st * GAP_K;
      for (const t of g) { const s1 = beadStep(b * fac(t), R); out.push(a + s1 / 2); a += s1; }
    });
    return out;
  }
  function pushBead(t, x, y, b, layer, theme, mode, scene, owner, color) {
    layer.push({ type: 'circle', cx: x, cy: y, r: b, fill: theme.paper, stroke: color || theme.ink, width: Math.max(1, Math.min(1.8, b / 11)), ref: t.ref, tok: scene.tokens.length });
    scene.tokens.push(beadToken(color && !t.color ? Object.assign({}, t, { color }) : t, x, y, b, mode));
    scene.disks.push({ x, y, r: b, kind: 'bead', ref: t.ref, owner: owner || null });
  }
  // chaîne qui fait le tour d'une veine en évitant les points d'attache
  function chainAround(groups, v, layer, theme, mode, scene) {
    if (!groups.length) return;
    const items = [].concat(...groups);
    const firstOf = new Set();
    let k = 0;
    groups.forEach((g) => { firstOf.add(k); k += g.length; });
    const fs = items.map(fac);
    let b = v.b;
    for (let iter = 0; iter < 40; iter++) {
      const st = beadStep(b, v.r);
      const halves = fs.map((f) => beadStep(b * f, v.r) / 2);
      const blocked = v.blocked.map(([c, w]) => [norm(c - v.start), w]);
      const free = (a, h) => blocked.every(([c, w]) => { const d = Math.abs(((a - c + 540) % 360) - 180); return d >= w + h; });
      const pos = [];
      // veine du corps : chaîne centrée face au cœur ; sinon elle part de l'artère
      let a = v.centerChain ? 360 - chainSpan(groups, b, v.r) / 2 : 0;
      let ok = true;
      for (let i = 0; i < items.length; i++) {
        if (i && firstOf.has(i)) a += st * GAP_K;
        const h = halves[i];
        let c = a + h;
        let guard = 0;
        while (!free(c, h) && guard++ < 720) c += 0.5;
        pos.push(c);
        a = c + h;
      }
      const n = pos.length;
      const used = n ? pos[n - 1] + halves[n - 1] - (pos[0] - halves[0]) : 0;
      if (used > 359 || (n > 1 && pos[n - 1] + halves[n - 1] > pos[0] - halves[0] + 360)) ok = false;
      if (ok) {
        items.forEach((t, i) => {
          const q = p.pt(v.x, v.y, v.r, v.start + pos[i]);
          pushBead(t, q[0], q[1], b * fs[i], layer, theme, mode, scene, v.ref, v.col);
        });
        return;
      }
      b *= 0.92;
    }
  }

  // ---------- rosace (niveau) ----------
  function rosette(n, R) {
    if (n <= 0) return '';
    const r2 = SC.r2;
    if (n === 1) {
      const c = R * 0.14;
      const k = R * 0.26;
      return `M0 ${r2(-R)}C${r2(c)} ${r2(-k)} ${r2(c)} ${r2(k)} 0 ${r2(R)}C${r2(-c)} ${r2(k)} ${r2(-c)} ${r2(-k)} 0 ${r2(-R)}Z`;
    }
    let d = '';
    const spread = 31.5; // ouverture d'un pétale (0,55 rad)
    for (let i = 0; i < n; i++) {
      const th = -90 + (360 * i) / n;
      const tip = p.pt(0, 0, R, th);
      const c1 = p.pt(0, 0, R * 0.28, th + spread);
      const c2 = p.pt(0, 0, R * 0.28, th - spread);
      d += `M0 0Q${c1[0]} ${c1[1]} ${tip[0]} ${tip[1]}Q${c2[0]} ${c2[1]} 0 0`;
    }
    return d;
  }
  SC.rosette = rosette;

  function ghostRing(layer, R, n, theme, a0 = -90) {
    for (let i = 0; i < n; i++) {
      const q = p.pt(0, 0, R, a0 + (360 * i) / n);
      layer.push({ type: 'circle', cx: q[0], cy: q[1], r: 3.2, fill: theme.faint, stroke: 'none', width: 0 });
    }
  }

  // ============================================================ CŒUR
  // 12 emplacements, comme le spell signature (0 = midi, sens horaire).
  const SLOT = (k) => -90 + 30 * k;
  // barres d'incantation sur 0 · 4 · 8 ; les composantes entre elles
  const BAR_SLOTS = { reaction: [0], bonus: [4, 8], action: [0, 4, 8] };
  const COMP_SLOTS = { V: 10, S: 2, M: 6 };
  const angDist = (a, b) => Math.abs(((a - b + 540) % 360) - 180);

  function layoutCore(sp, scene, L, theme, mode, pal) {
    const ink = theme.ink;
    L.core.push({ type: 'circle', cx: 0, cy: 0, r: G.RC, fill: theme.paper, stroke: ink, width: 2.4, ref: 'crown.level', say: 'le cœur : le niveau du sort (les pétales de la rosace)' });
    ghostRing(L.core, G.RC, 12, theme);
    if (sp.level > 0) L.core.push({ type: 'path', d: rosette(sp.level, G.ROSE), stroke: pal('level'), width: 2.1, ref: 'crown.level', say: `rosace : niveau ${sp.level} (${sp.level === 1 ? 'un ovale' : sp.level + ' pétales'})` });

    // incantation : barres (réaction, action bonus, action), sinon perles à midi
    const cs = sp.casting;
    const bars = cs.n === 1 ? BAR_SLOTS[cs.unit] || [] : [];
    for (const k of bars) {
      const u = p.pt(0, 0, G.RC - G.RC * 0.15, SLOT(k));
      const w = p.pt(0, 0, G.RC + G.RC * 0.15, SLOT(k));
      L.bones.push({ type: 'path', d: p.line(u[0], u[1], w[0], w[1]), stroke: pal('casting'), width: 5, ref: 'crown.casting', say: { reaction: 'barre d’incantation : 1 réaction (une barre, à midi)', bonus: 'barre d’incantation : 1 action bonus (deux barres, 4 h et 8 h)', action: 'barre d’incantation : 1 action (trois barres, midi, 4 h et 8 h)' }[cs.unit] });
    }
    const RCs = { ref: 'crown.casting' };
    const RC = { ref: 'crown.components' };
    const cast = bars.length ? null : [cs.unit === 'special' ? [tg('special', RCs)] : cs.n !== 1 ? [tn(cs.n, Sy(RCs, `${cs.n} ${unitW(cs.unit, cs.n)}`)), tg(cs.unit, RCs)] : [tg(cs.unit, RCs)]];
    const trig = cs.unit === 'reaction' && cs.trigger && SC.model.TRIGGERS[cs.trigger] ? [[tg(SC.model.TRIGGERS[cs.trigger], RCs)]] : null;
    const cp = sp.components;
    const comps = [];
    if (cp.v) comps.push({ t: tg('V', RC), k: COMP_SLOTS.V });
    if (cp.s) comps.push({ t: tg('S', RC), k: COMP_SLOTS.S });
    if (cp.m) comps.push({ t: tg(cp.consumed ? 'Mc' : 'M', RC), k: COMP_SLOTS.M });
    const cost = cp.m && cp.cost ? [[tn(cp.cost, Sy(RC, `${cp.cost} po : valeur du composant`)), tg('gp', RC)]] : null;

    // perles : composantes à leur place ; le temps chiffré centré à midi ; le
    // déclencheur juste après midi ; le coût juste après M.
    // Si quelque chose se touche, toutes les perles du cœur rapetissent.
    const flat = (gs) => [].concat(...gs);
    let beads = [];
    let b = G.BC;
    for (let iter = 0; iter < 30; iter++, b *= 0.95) {
      const st = beadStep(b, G.RC);
      const gap = st * GAP_K;
      const clear = asinD((b + 8) / G.RC); // centre de perle ↔ barre
      beads = [];
      const chain = (gs, a0, c) => { const o = chainOffsets(gs, b, G.RC); flat(gs).forEach((t, i) => beads.push({ t, a: a0 + o[i], c })); };
      for (const c of comps) beads.push({ t: c.t, a: SLOT(c.k), c: 'components' });
      const castSpan = cast ? chainSpan(cast, b, G.RC) : 0;
      if (cast) chain(cast, -90 - castSpan / 2, 'casting');
      if (trig) chain(trig, -90 + (bars.includes(0) ? clear - st / 2 : castSpan / 2 + gap), 'casting');
      if (cost) chain(cost, SLOT(COMP_SLOTS.M) + st / 2 + gap, 'components');
      let ok = true;
      for (let i = 0; i < beads.length && ok; i++) {
        for (const k of bars) if (angDist(beads[i].a, SLOT(k)) < clear - 0.01) ok = false;
        for (let j = i + 1; j < beads.length && ok; j++) if (angDist(beads[i].a, beads[j].a) < st - 0.01) ok = false;
      }
      if (ok) break;
    }
    for (const q of beads) {
      const pt = p.pt(0, 0, G.RC, q.a);
      pushBead(q.t, pt[0], pt[1], b, L.beads, theme, mode, scene, 'core', pal(q.c));
    }
  }

  // ============================================================ CORPS
  // L'anneau du corps porte l'œil (midi), la PORTÉE juste après l'œil (sens
  // horaire) et la DURÉE juste avant. Renvoie la place prise de chaque côté.
  function layoutBody(sp, scene, L, theme, mode, pal) {
    const ink = theme.ink;
    L.body.push({ type: 'circle', cx: 0, cy: 0, r: G.RB, stroke: ink, width: 2.2 });
    ghostRing(L.body, G.RB, 24, theme);
    const ey = -G.RB;
    L.veins.push({ type: 'circle', cx: 0, cy: ey, r: G.EYE, fill: theme.paper, stroke: ink, width: 2, ref: 'crown.eye', say: 'l’œil : un cercle dedans = rituel, un point = concentration' });
    scene.disks.push({ x: 0, y: ey, r: G.EYE, kind: 'vein', ref: 'crown.eye' });
    if (sp.casting.ritual) L.veins.push({ type: 'circle', cx: 0, cy: ey, r: G.EYE * 0.5, stroke: ink, width: 1.8, ref: 'crown.ritual', say: 'cercle dans l’œil : peut être lancé en rituel' });
    if (sp.duration.concentration) L.veins.push({ type: 'circle', cx: 0, cy: ey, r: G.EYE * 0.22, fill: ink, stroke: ink, width: 1, ref: 'crown.duration.conc', say: 'point dans l’œil : concentration' });

    const R = { ref: 'crown.range' };
    const rg = sp.range;
    let rgItems;
    if (rg.kind === 'self') rgItems = [tg('self', R)];
    else if (rg.kind === 'touch') rgItems = [tg('touch', R)];
    else if (rg.kind === 'ft') rgItems = [tg('distance', R), tn(rg.n, Sy(R, `${rg.n} pieds`))];
    else if (rg.kind === 'mile') rgItems = [tg('distance', R), tn(rg.n, Sy(R, `${rg.n} mile${rg.n > 1 ? 's' : ''}`)), tg('mile', R)];
    else if (rg.kind === 'sight') rgItems = [tg('distance', R), tg('eye', R)];
    else if (rg.kind === 'unlimited') rgItems = [tg('distance', R), tg('infinite', R)];
    else rgItems = [tg('special', R)];
    // la concentration est dans l'œil
    const RD = { ref: 'crown.duration' };
    const du = sp.duration;
    let duItems;
    if (du.kind === 'instant') duItems = durTok(0, 'instant', RD);
    else if (du.kind === 'dispelled') duItems = [tg('infinite', RD)];
    else if (du.kind === 'dispelled_trigger') duItems = [tg('infinite', RD), tg('reaction', RD)];
    else if (du.kind === 'special') duItems = [tg('special', RD)];
    else duItems = durTok(du.n, du.kind, RD);

    const b = G.BC;
    const eye = asinD((G.EYE + 5) / G.RB);
    const sR = chainSpan([rgItems], b, G.RB);
    const sD = chainSpan([duItems], b, G.RB);
    const put = (items, a0, c) => chainOffsets([items], b, G.RB).forEach((o, i) => {
      const q = p.pt(0, 0, G.RB, a0 + o);
      pushBead(items[i], q[0], q[1], b, L.beads, theme, mode, scene, 'body', pal(c));
    });
    put(rgItems, -90 + eye, 'range');
    put(duItems, -90 - eye - sD, 'duration');
    return { cw: eye + sR, ccw: eye + sD };
  }

  // ============================================================ PROGRAMME
  // « La moitié des dégâts » : une issue qui n'est QUE la moitié des dégâts de
  // l'autre (mêmes effets de dégâts, dans le même ordre, avec · ½, et rien
  // d'autre) n'a pas de satellite : son trait est court et finit sur une perle
  // « ½ ». Règle de lecture : ½ au bout d'un trait = les dégâts de l'autre issue,
  // divisés par deux, et rien d'autre (pas d'état, pas de poussée…).
  // Renvoie la clé de l'issue divisée ('win' ou 'lose'), sinon null.
  const canon = (x) => (Array.isArray(x) ? '[' + x.map(canon).join(',') + ']' : x && typeof x === 'object' ? '{' + Object.keys(x).filter((k) => x[k] !== undefined).sort().map((k) => k + ':' + canon(x[k])).join(',') + '}' : JSON.stringify(x));
  const isDamage = (e) => e && e.t === 'effect' && e.verb === 'inflict' && e.qty && (e.qty.dice || e.qty.n != null) && !e.qty.op;
  function halfBranch(n) {
    for (const [full, half] of [['win', 'lose'], ['lose', 'win']]) {
      const A = n[full] || [];
      const B = n[half] || [];
      if (!B.length || !B.every((e) => e.t === 'effect' && e.qty && e.qty.op === 'half')) continue;
      const D = A.filter(isDamage);
      const plain = (e) => canon(Object.assign({}, e, { qty: Object.assign({}, e.qty, { op: undefined }) }));
      if (D.length === B.length && B.every((e, i) => plain(e) === canon(D[i]))) return half;
    }
    return null;
  }
  SC.halfBranch = halfBranch;
  function buildTree(n, ref) {
    const v = { n, ref, kids: [] };
    if (n.t === 'test') {
      const hb = halfBranch(n);
      // réussi d'abord (il continue le cercle), échoué ensuite (il s'en va)
      for (const [key, pre, , ok] of branchOrder(n.roll)) {
        // l'issue « moitié des dégâts » : un court trait qui finit sur la perle ½
        if (key === hb) { v.kids.push({ v: { n: { t: 'half' }, ref: ref + pre + '0', kids: [], kind: 'half', outRef: ref + (key === 'win' ? '.win' : '.lose') }, edge: key, ok }); continue; }
        (n[key] || []).forEach((c, i) => v.kids.push({ v: buildTree(c, ref + pre + i), edge: key, ok }));
      }
    } else if (n.t === 'pick') {
      // tirage : chaque issue part du dé sur son propre trait (le cas n'a pas de cercle :
      // ses valeurs sont le nerf du trait) ; une issue sans effet n'a pas de trait
      (n.children || []).forEach((cs, ci) => (cs.children || []).forEach((c, j) => {
        const k = { v: buildTree(c, ref + '.' + ci + '.' + j), edge: 'case', range: [cs.lo, cs.hi], cref: ref + '.' + ci };
        k.v.caseIn = k;
        v.kids.push(k);
      }));
    } else if (n.t !== 'effect') {
      (n.children || []).forEach((c, i) => v.kids.push({ v: buildTree(c, ref + '.' + i), edge: n.t === 'seq' && i ? 'seq' : 'plain' }));
    }
    return v;
  }

  // contenu d'une veine : jetons du centre et groupes de perles
  function prepare(v, theme, parent) {
    const n = v.n;
    if (n.t === 'stat') return; // satellite de fiche : déjà prêt
    if (n.t === 'half') {
      // la perle ½ : les dégâts de l'autre issue, divisés par deux
      const roll = (parent && parent.n.roll) || {};
      const win = v.outRef.endsWith('.win');
      const who = roll.kind === 'attack' ? (win ? 'si l’attaque touche' : 'si l’attaque rate') : roll.kind === 'if' ? (win ? 'si c’est vrai' : 'sinon') : win ? 'si la cible échoue' : 'si la cible réussit';
      v.kind = 'half';
      v.center = [tf(1, 2, { ref: v.outRef, say: `${who} : la moitié des dégâts de l’autre issue (et rien d’autre)` })];
      v.groups = [];
      return;
    }
    const R = (s) => ({ ref: v.ref + s });
    v.kind = n.t;
    v.center = [];
    v.groups = [];
    if (n.t === 'effect') {
      // créature à fiche : la veine dit qui elle est ; chaque ligne de sa fiche
      // (CA, PV, déplacement, attaques, défenses, capacités) est un satellite
      if (n.entity && SC.entities.hasStats(n.entity)) { v.kind = 'card'; v.sats = statSats(n.entity, v.ref, theme); }
      {
        const objs = n.objects || [];
        if (objs.length) {
          objs.forEach((o, oi) => {
            if (oi && n.op === 'or') v.center.push(tg('or', R('.obj')));
            v.center.push(tg(o, Object.assign(R('.obj'), { color: colorOf(o, theme) })));
          });
          v.groups.push(verbTok(n.verb, R('.verb')));
        } else v.center.push(...verbTok(n.verb, R('.verb')));
        if (n.entity) {
          const e = n.entity;
          const RE = R('.entity');
          const head = [];
          if (e.count && e.count > 1) head.push(tn(e.count, Sy(RE, `${e.count} créatures`)), tg('times', RE));
          head.push(...crTokens(e.cr, RE));
          if (head.length) v.groups.push(head);
          if (e.size) v.groups.push([tg('size' + e.size, RE)]);
        }
        v.groups.push(...groupsOf(qtyItems(n.qty, v.ref + '.qty')));
        if (n.dur) v.groups.push(durTok(n.dur.n, n.dur.unit, R('.dur'), n.dur.dice));
        const rcp = { self: ['self'], against: ['against'], crowd: ['crowd', 'creature'] }[n.recipient];
        if (rcp) v.groups.push(rcp.map((id) => tg(id, R('.recipient'))));
        else if (n.entity && n.entity.plane) v.groups.push([tg(n.entity.plane, Object.assign(R('.plane'), { color: colorOf(n.entity.plane, theme) }))]);
      }
    } else if (n.t === 'scope') {
      const s = scopeParts(n.bind, v.ref + '.bind', theme);
      v.center = s.center;
      v.groups = groupsOf(s.rest);
    } else if (n.t === 'test') {
      const roll = n.roll || {};
      v.center = roll.kind === 'if' ? predTokens(roll.pred || {}, R('.roll'), theme) : [tg(rollId(roll), R('.roll'))];
      for (const [list, verb] of [[roll.adv, 'advantage'], [roll.dis, 'disadvantage']]) {
        if (!list || !list.length) continue;
        v.groups.push([tg(verb, R('.roll'))].concat(list.map((k) => tg(k, Object.assign(R('.roll'), { color: colorOf(k, theme) })))));
      }
    } else if (n.t === 'pick') {
      // le dé qu'on lance : « 2 ⬡ » = 2d20 (un seul dé : le nombre n'est pas écrit)
      const d = n.die || { n: 1, d: 6 };
      const RD = Sy(R('.die'), `tirage : on lance ${d.n > 1 ? d.n + ' dés' : 'un dé'} à ${d.d} faces (${d.n}d${d.d}) ; chaque trait porte les valeurs qui y mènent`);
      v.center = (d.n > 1 ? [tn(d.n, RD)] : []).concat([td(d.d, RD)]);
    } else if (n.t === 'when') {
      v.center = (TIMING_GLYPHS[n.on] || ['special']).map((id) => tg(id, R('.on')));
      // la précision du moment, en perles : ✓ volontairement · ≥ N pieds · ↻ N = tous les N pieds
      const a = n.arg || {};
      const RA = R('.arg');
      if (a.willing) v.groups.push([tg('willing', Sy(RA, 'volontairement (de son plein gré)'))]);
      if (a.n) v.groups.push([tg('atleast', RA), tn(a.n, Sy(RA, `d’au moins ${a.n} pieds`))]);
      if (a.per) v.groups.push([tg('each', Sy(RA, 'à chaque fois qu’elle parcourt…')), tn(a.per, Sy(RA, `${a.per} pieds parcourus`))]);
    }
    v.kids.forEach((k) => prepare(k.v, theme, v));
  }

  // les satellites d'une fiche : au centre le mot-clé de la ligne, en perles le détail
  function statSats(e, ref, theme) {
    const out = [];
    const col = (id) => ({ color: colorOf(id, theme) });
    const add = (sub, center, groups) => {
      groups = groups.filter((g) => g.length);
      out.push({ n: { t: 'stat' }, ref: ref + sub, kids: [], kind: 'stat', center, groups });
    };
    if (e.ac) {
      const R1 = { ref: ref + '.ent.ac' };
      add('.ent.ac', [tg('ac', Object.assign({}, R1, col('ac')))], [[tn(e.ac.n, Sy(R1, `CA ${e.ac.n}`))].concat(e.ac.lvl ? [tg('plus', R1), tg('lvl', R1)] : [])]);
    }
    if (e.hp) {
      const R2 = { ref: ref + '.ent.hp' };
      add('.ent.hp', [tg('hp', Object.assign({}, R2, col('hp')))], [[tn(e.hp.n, Sy(R2, `${e.hp.n} points de vie`))]]);
    }
    const RS = { ref: ref + '.ent.speed' };
    const mv = [];
    const SP = { walk: 'speed', fly: 'fly', swim: 'swim', climb: 'climb', burrow: 'burrow' };
    const SPW = { walk: 'marche', fly: 'vol', swim: 'nage', climb: 'escalade', burrow: 'creusement', darkvision: 'vision dans le noir', telepathy: 'télépathie' };
    for (const k of Object.keys(SP)) if (e.speed && e.speed[k]) mv.push(k === 'walk' ? [tn(e.speed[k], Sy(RS, `${e.speed[k]} pieds (marche)`))] : [tg(SP[k], Object.assign({}, RS, col(SP[k]))), tn(e.speed[k], Sy(RS, `${e.speed[k]} pieds (${SPW[k]})`))]);
    for (const k of ['darkvision', 'telepathy']) if (e.senses && e.senses[k]) mv.push([tg(k, Object.assign({}, RS, col(k))), tn(e.senses[k], Sy(RS, `${e.senses[k]} pieds (${SPW[k]})`))]);
    if (mv.length) add('.ent.speed', [tg('speed', RS)], mv);
    (e.attacks || []).forEach((a, k) => {
      const RA = { ref: ref + '.ent.attack.' + k };
      const gs = [];
      if (e.multi === 'half') gs.push([tf(1, 2, Sy(RA, '½ : la moitié (du niveau du sort)')), tg('lvl', RA), tg('times', RA)]);
      else if (e.multi > 1) gs.push([tn(e.multi, Sy(RA, `${e.multi} attaques`)), tg('times', RA)]);
      if (a.range && a.range > 5) gs.push([tg('distance', RA), tn(a.range, Sy(RA, `portée de l’attaque : ${a.range} pieds`))]);
      const dmg = [];
      if (a.dice) dmg.push(tn(a.dice.n, Sy(RA, `${a.dice.n} dé${a.dice.n > 1 ? 's' : ''}`)), td(a.dice.d, RA));
      if (a.bonus) dmg.push(tg('plus', RA), tn(a.bonus, Sy(RA, `+ ${a.bonus} (valeur fixe)`)));
      if (a.lvl) dmg.push(tg('plus', RA), tg('lvl', RA));
      dmg.push(tg(a.type, Object.assign({}, RA, col(a.type))));
      gs.push(dmg);
      if (a.plus && a.plus.dice) gs.push([tg('plus', RA), tn(a.plus.dice.n, Sy(RA, `${a.plus.dice.n} dé${a.plus.dice.n > 1 ? 's' : ''}`)), td(a.plus.dice.d, RA), tg(a.plus.type, Object.assign({}, RA, col(a.plus.type)))]);
      add('.ent.attack.' + k, [tg('attack:' + a.kind, RA)], gs);
    });
    if (e.resist && e.resist.length) {
      const RR = { ref: ref + '.ent.resist' };
      add('.ent.resist', verbTok('resist', RR), [e.resist.map((x) => tg(x, Object.assign({}, RR, col(x))))]);
    }
    const imm = (e.immune || []).concat(e.condImmune || []);
    if (imm.length) {
      const RI = { ref: ref + '.ent.immune' };
      add('.ent.immune', verbTok('immune', RI), [imm.map((x) => tg(x, Object.assign({}, RI, col(x))))]);
    }
    (e.traits || []).forEach((t, k) => {
      const RT = { ref: ref + '.ent.traits.' + k };
      const objs = (t.objects || []).map((o) => tg(o, Object.assign({}, RT, col(o))));
      add('.ent.traits.' + k, verbTok(t.verb, RT), [objs].concat(groupsOf(qtyItems(t.qty, RT.ref))));
    });
    return out;
  }

  // taille d'une veine selon ce qu'elle porte
  function size(v, scale) {
    v.kids.forEach((k) => size(k.v, scale));
    (v.sats || []).forEach((q) => size(q, scale));
    if ((v.kind === 'seq' || v.kind === 'all') && !v.center.length) { v.r = 20 * scale; v.b = 0; return; }
    if (v.kind === 'half') { v.r = G.HALF * scale; v.b = 0; return; }
    const base = v.kind === 'stat' ? G.VEIN * 0.8 : G.VEIN;
    const items = [].concat(...v.groups);
    const n = items.reduce((s, t) => s + fac(t), 0);
    // un centre qui porte des noms écrits trop petits fait grandir sa veine (au plus ×1,7)
    const grow = (r, b) => {
      // (enroulée autour du corps : seules les veines des orbites extérieures grandissent, voir SC.layout)
      if (GROW === 'none' || (GROW === 'outer' && !(v.orbit > 0))) return 1;
      const s0 = centerSyllable(v, r, b, LMODE);
      return s0 < S_MIN ? Math.min(GROW_MAX, S_MIN / s0) : 1;
    };
    if (!n) { v.r = base * 0.82 * grow(base * 0.82, 0) * scale; v.b = 0; return; }
    const outs = v.kids.filter((k) => k.edge !== 'seq').length;
    const avail = Math.max(120, 360 - 64 - 30 * outs);
    const slots = n + GAP_K * (v.groups.length - 1);
    let ratio = G.BEAD;
    while (slots * beadStep(ratio, 1) > avail && ratio > 0.1) ratio *= 0.96;
    const r1 = Math.max(base, G.BEAD_MIN / ratio);
    v.r = r1 * grow(r1, r1 * ratio * Math.max(...items.map(fac))) * scale;
    v.b = v.r * ratio;
    v.bmax = v.b * Math.max(...items.map(fac)); // la plus grosse perle (nom écrit)
  }

  // Fiche d'une créature : ses satellites l'entourent en fleur, du côté opposé
  // au cœur (lus dans le sens horaire). Calcule leur distance D et leurs angles
  // (par rapport au rayon qui passe par la fiche) ; renvoie la demi-ouverture
  // du cône, vu du centre, qui contient la fiche et sa fleur.
  function flowerShape(v) {
    const sats = v.sats;
    const e = sats.map((q) => q.r + (q.bmax || q.b || 0) + 5);
    const emax = Math.max(...e);
    let D = v.r + (v.bmax || v.b || 0) + 16 + emax;
    let d = [];
    let sum = 0;
    for (let it = 0; it < 500; it++, D += 3) {
      d = [];
      sum = 0;
      for (let i = 1; i < sats.length; i++) { const x = 2 * asinD((e[i - 1] + e[i]) / 2 / D); d.push(x); sum += x; }
      // ouverture permise : 105° de part et d'autre ; posée sur le corps, la fleur ne doit pas le toucher
      let psi = 105;
      if (v.isRoot) {
        const c = ((G.RB + 8 + emax) ** 2 - v.Rc * v.Rc - D * D) / (2 * v.Rc * D);
        psi = Math.min(psi, c <= -1 ? 180 : c >= 1 ? 0 : deg(Math.acos(c)));
        // l'artère part du bord de la fiche hors du corps
        const c2 = ((G.RB + 3) ** 2 - v.Rc * v.Rc - v.r * v.r) / (2 * v.Rc * v.r);
        psi = Math.min(psi, c2 <= -1 ? 180 : c2 >= 1 ? 0 : deg(Math.acos(c2)));
      }
      if (sum / 2 <= psi) break;
    }
    const phi = [-sum / 2];
    for (let i = 1; i < sats.length; i++) phi.push(phi[i - 1] + d[i - 1]);
    v.flower = { D, phi };
    let half = 0;
    sats.forEach((q, i) => {
      const x = v.Rc + D * Math.cos(SC.rad(phi[i]));
      const y = D * Math.sin(SC.rad(phi[i]));
      const dist = Math.hypot(x, y);
      half = Math.max(half, Math.abs(deg(Math.atan2(y, x))) + asinD((e[i] + 6) / dist));
    });
    return half;
  }

  // une artère de condition porte un nerf (la marque de l'issue) : elle est plus longue
  const NERVED = ['win', 'lose', 'case'];
  // (le trait court vers la perle ½ n'a pas de nerf : la perle est au bout)
  const linkK = (edge, v) => (v.kind === 'half' ? 0.7 : NERVED.includes(edge) ? 1.5 : 1);
  const linkLen = (k, s) => G.LINK * s * linkK(k.edge, k.v);
  function radii(v, Rc, s) {
    v.Rc = Rc;
    for (const k of v.kids) radii(k.v, Rc + v.r + linkLen(k, s) + k.v.r, s);
  }
  function widths(v) {
    // la veine et ses perles (qui dépassent de son bord) tiennent dans leur cône
    v.own = 2 * asinD((v.r + Math.max(14, (v.bmax || v.b || 0) + 6)) / v.Rc);
    if (v.sats && v.sats.length) v.own = Math.max(v.own, 2 * flowerShape(v));
    let sum = 0;
    for (const k of v.kids) sum += widths(k.v);
    v.sumKids = sum;
    v.W = Math.max(v.own, sum);
    return v.W;
  }
  // Angles. Un sous-arbre reçoit un secteur « alloc » (au moins sa largeur W) ;
  // ses enfants s'écartent en éventail dans ce secteur (fraction f de la place
  // libre), sans que l'artère penche de plus de ~50° par rapport au rayon.
  function angles(v, th, alloc, f) {
    v.th = th;
    v.x = v.Rc * Math.cos(SC.rad(th));
    v.y = v.Rc * Math.sin(SC.rad(th));
    if (v.flower) {
      v.sats.forEach((q, i) => {
        const a = th + v.flower.phi[i];
        q.x = v.x + v.flower.D * Math.cos(SC.rad(a));
        q.y = v.y + v.flower.D * Math.sin(SC.rad(a));
        q.th = deg(Math.atan2(q.y, q.x));
      });
    }
    if (!v.kids.length) return;
    const sum = v.sumKids;
    const Rk = v.kids.reduce((s, k) => s + k.v.Rc, 0) / v.kids.length;
    const cap = 2 * asinD((1.15 * (Rk - v.Rc)) / Rk);
    const usable = Math.max(sum, Math.min(sum + f * Math.max(0, alloc - sum), cap, alloc));
    const extra = usable - sum;
    let a = th - usable / 2;
    for (const k of v.kids) {
      const ak = k.v.W + (extra * k.v.W) / sum;
      angles(k.v, a + ak / 2, Math.max(ak, k.v.W), f);
      a += ak;
    }
  }
  // distance d'un point à un segment
  function segDist(x1, y1, x2, y2, px, py) {
    const dx = x2 - x1;
    const dy = y2 - y1;
    const L2 = dx * dx + dy * dy || 1;
    const t = Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / L2));
    return Math.hypot(x1 + t * dx - px, y1 + t * dy - py);
  }
  // une artère ne doit traverser ni une autre veine, ni le corps
  function collides(roots) {
    const all = [];
    const links = [];
    const walk = (v) => {
      all.push(v);
      for (const q of v.sats || []) { all.push(q); links.push([v, q, true]); }
      v.kids.forEach((k, i) => {
        const a = k.edge === 'seq' ? v.kids[i - 1].v : v;
        links.push([a, k.v]);
        walk(k.v);
      });
    };
    roots.forEach((k) => walk(k.v));
    for (const [a, b, sat] of links) {
      const d = Math.hypot(b.x - a.x, b.y - a.y) || 1;
      const ux = (b.x - a.x) / d;
      const uy = (b.y - a.y) / d;
      const x1 = a.x + ux * a.r;
      const y1 = a.y + uy * a.r;
      const x2 = b.x - ux * b.r;
      const y2 = b.y - uy * b.r;
      if (!sat && segDist(x1, y1, x2, y2, 0, 0) < G.RB + 4) return true;
      for (const v of all) {
        if (v === a || v === b) continue;
        if (segDist(x1, y1, x2, y2, v.x, v.y) < v.r + (v.bmax || v.b || 0) + 5) return true;
      }
    }
    return false;
  }
  const angleTo = (a, b) => deg(Math.atan2(b.y - a.y, b.x - a.x));
  // deux veines de la même orbite (chaîne enroulée) sont reliées par un arc
  const onArc = (a, b) => a.orbit != null && a.orbit === b.orbit;
  // angle, vu du centre de la figure, entre le centre d'une veine d'orbite et le point où l'arc la quitte
  const arcOff = (v) => 2 * asinD(v.r / (2 * v.Rc));
  // direction (vue du centre de v) du point où part le lien vers o
  function attachDir(v, o) {
    if (!onArc(v, o)) return angleTo(v, o);
    return o.th > v.th ? v.th + 90 + arcOff(v) / 2 : v.th - 90 - arcOff(v) / 2;
  }

  // points d'attache (artères, flèches, corps) qui interdisent une perle
  function attachments(v, parent, isRoot) {
    v.blocked = [];
    // de part et d'autre d'une attache : la place d'un nerf (perle sur l'artère)
    const hw = () => asinD(Math.min(1, 15 / v.r)) + 3;
    if (parent && v.edge !== 'seq') v.blocked.push([attachDir(v, parent), hw()]);
    for (const k of v.kids) if (k.edge !== 'seq') v.blocked.push([attachDir(v, k.v), hw()]);
    for (const q of v.sats || []) v.blocked.push([angleTo(v, q), hw()]);
    if (v.prev) v.blocked.push([attachDir(v, v.prev), hw()]);
    if (v.next) v.blocked.push([attachDir(v, v.next), hw()]);
    // veine posée sur le corps : on ne pose pas de perle sur la ligne du corps
    if (isRoot || v.orbit === 0) {
      const d = Math.hypot(v.x, v.y);
      const xx = (d * d + v.r * v.r - G.RB * G.RB) / (2 * d);
      if (Math.abs(xx) < v.r) {
        const yy = Math.sqrt(v.r * v.r - xx * xx);
        const inward = deg(Math.atan2(-v.y, -v.x));
        const off = deg(Math.atan2(yy, xx));
        v.blocked.push([inward + off, 3], [inward - off, 3]);
      }
    }
    // lecture : dans le sens horaire, en partant du côté du cœur
    v.start = parent ? (v.edge === 'seq' && v.prev ? attachDir(v, v.prev) : attachDir(v, parent)) : deg(Math.atan2(-v.y, -v.x));
    v.centerChain = !parent;
    v.kids.forEach((k, i) => {
      k.v.edge = k.edge;
      k.v.prev = k.edge === 'seq' ? v.kids[i - 1].v : null;
      k.v.next = v.kids[i + 1] && v.kids[i + 1].edge === 'seq' ? v.kids[i + 1].v : null;
    });
    v.kids.forEach((k) => attachments(k.v, v, false));
    (v.sats || []).forEach((q) => { q.edge = 'plain'; q.prev = null; q.next = null; attachments(q, v, false); });
  }

  const CELL_SAY = {
    scope: 'cercle de portée : à qui (ou à quoi) le sort s’applique, et où',
    test: 'cercle de condition : un jet ; réussi = on continue le cercle, échoué = on s’en va vers l’extérieur',
    pick: 'cercle de tirage : on lance le dé du centre ; chaque trait part vers ce qui arrive et porte les valeurs du dé qui y mènent',
    when: 'cercle double : le moment où ce qui est dedans se produit',
    effect: 'cercle d’effet : ce que fait le sort',
    card: 'cercle doublé : la fiche de la créature invoquée',
    stat: 'satellite : une ligne de la fiche',
    seq: 'cercle pointillé : des étapes, dans l’ordre des flèches',
    all: 'cercle pointillé : plusieurs effets en même temps',
  };
  function drawVein(v, scene, L, theme, mode, pal) {
    const col = pal(v.kind);
    v.col = col;
    if (v.kind === 'half') return pushBead(v.center[0], v.x, v.y, v.r, L.nerves, theme, mode, scene, null, col);
    const say = CELL_SAY[v.kind] || CELL_SAY.effect;
    const { x, y, r } = v;
    scene.disks.push({ x, y, r, kind: 'vein', ref: v.ref });
    if (v.kind === 'card') {
      // fiche : cercle épais doublé à l'intérieur ; ses satellites sont des cercles fins
      L.veins.push({ type: 'circle', cx: x, cy: y, r, fill: theme.paper, stroke: col, width: 2.8, ref: v.ref, cell: true, say });
      L.veins.push({ type: 'circle', cx: x, cy: y, r: r - Math.max(5, r * 0.1), stroke: col, width: 1, ref: v.ref });
    } else if (v.kind === 'stat') {
      L.veins.push({ type: 'circle', cx: x, cy: y, r, fill: theme.paper, stroke: col, width: 1.4, ref: v.ref, cell: true, say });
    } else if (v.kind === 'when') {
      L.veins.push({ type: 'circle', cx: x, cy: y, r, fill: theme.paper, stroke: col, width: 2, ref: v.ref, cell: true, say });
      L.veins.push({ type: 'circle', cx: x, cy: y, r: r - Math.max(4, r * 0.08), stroke: col, width: 1.2, ref: v.ref });
    } else if (v.kind === 'seq' || v.kind === 'all') {
      L.veins.push({ type: 'circle', cx: x, cy: y, r, fill: theme.paper, stroke: col, width: 1.8, dash: '3 5', ref: v.ref, cell: true, say });
    } else if (v.kind === 'test' || v.kind === 'pick') {
      // pas d'entaille : l'issue se lit à la place de la veine suivante (au tirage : à son nerf)
      L.veins.push({ type: 'circle', cx: x, cy: y, r, fill: theme.paper, stroke: col, width: 2.2, ref: v.ref, cell: true, say });
    } else if (v.kind === 'scope') {
      L.veins.push({ type: 'circle', cx: x, cy: y, r, fill: theme.paper, stroke: col, width: 2.4, ref: v.ref, cell: true, say });
    } else {
      L.veins.push({ type: 'circle', cx: x, cy: y, r, fill: theme.paper, stroke: col, width: 1.6, ref: v.ref, cell: true, say });
    }
    // centre : dans le disque laissé libre par les perles (et le double trait d'une fiche)
    if (v.center.length) {
      const free = centerFree(v, r, v.bmax || v.b || 0);
      const items = v.center.map((t, i) => Object.assign({}, t, i ? { brk: true } : {}, t.color ? {} : { color: col }));
      rectFlow(items, bestCenterRect(items, x, y, free, mode).rect, scene, mode, CENTER_OPT);
    }
    chainAround(v.groups, v, L.beads, theme, mode, scene);
    // artères
    v.kids.forEach((k) => {
      const c = k.v;
      if (k.edge === 'seq') return drawArrow(c.prev, c, L, col, theme);
      drawArtery(v, c, k.edge, L, scene, theme, mode, col);
    });
    v.kids.forEach((k) => drawVein(k.v, scene, L, theme, mode, pal));
    (v.sats || []).forEach((q) => { drawArtery(v, q, 'plain', L, scene, theme, mode, col); drawVein(q, scene, L, theme, mode, pal); });
  }

  // arc d'orbite entre deux veines d'une chaîne enroulée (a avant b, sens horaire)
  function arcBetween(a, b) {
    const t0 = a.th + arcOff(a);
    const t1 = b.th - arcOff(b);
    return { R: a.Rc, t0, t1, len: SC.rad(t1 - t0) * a.Rc };
  }
  function arterySay(a, b, edge) {
    if (b.kind === 'half') return 'lien : ' + b.center[0].say.replace(' : ', ' → ');
    if (edge === 'case' && b.caseIn) {
      const [lo, hi] = b.caseIn.range;
      return `lien : si le dé donne ${lo === hi ? lo : lo + ' à ' + hi}`;
    }
    const atk = a.n && a.n.roll && a.n.roll.kind === 'attack';
    if (a.n && a.n.roll && a.n.roll.kind === 'if') {
      const where = (ok) => (onArc(a, b) ? (ok ? ' (on continue le cercle)' : '') : ok ? '' : ' (on s’en va)');
      if (edge === 'win') return 'lien : si c’est vrai' + where(true);
      if (edge === 'lose') return 'lien : sinon' + where(false);
    }
    const where = (ok) => (onArc(a, b) ? (ok ? ' (on continue le cercle)' : '') : ok ? '' : ' (on s’en va)');
    if (edge === 'win') return atk ? 'lien : si l’attaque touche' + where(true) : 'lien : si la cible échoue' + where(false);
    if (edge === 'lose') return atk ? 'lien : si l’attaque rate' + where(false) : 'lien : si la cible réussit' + where(true);
    return a.kind === 'card' ? 'lien : une ligne de la fiche' : 'lien : ce cercle s’applique dans le précédent';
  }
  function drawArtery(a, b, edge, L, scene, theme, mode, col) {
    const ink = col || theme.ink;
    const dash = null; // traits toujours pleins : l'issue se lit à sa place et à son nerf
    const say = arterySay(a, b, edge);
    let mx;
    let my;
    let len;
    if (onArc(a, b)) {
      const c = arcBetween(a, b);
      const d = p.arc(0, 0, c.R, c.t0, c.t1);
      // sur le corps, l'artère remplace le trait du corps
      if (a.orbit === 0) L.arteries.push({ type: 'path', d, stroke: theme.paper, width: 5.5 });
      L.arteries.push({ type: 'path', d, stroke: ink, width: a.orbit === 0 ? 2.8 : 2, dash, ref: b.ref, say });
      [mx, my] = p.pt(0, 0, c.R, (c.t0 + c.t1) / 2);
      len = c.len;
    } else {
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const d = Math.hypot(dx, dy);
      const ux = dx / d;
      const uy = dy / d;
      const x1 = a.x + ux * a.r;
      const y1 = a.y + uy * a.r;
      const x2 = b.x - ux * b.r;
      const y2 = b.y - uy * b.r;
      L.arteries.push({ type: 'path', d: p.line(x1, y1, x2, y2), stroke: ink, width: 2, dash, ref: b.ref, say });
      mx = (x1 + x2) / 2;
      my = (y1 + y2) / 2;
      len = Math.hypot(x2 - x1, y2 - y1);
    }
    if (b.kind === 'half') return; // la perle ½ est au bout du trait : pas de nerf
    if (edge === 'win' || edge === 'lose') {
      const bn = Math.max(6, Math.min(14, len / 2 - 3));
      const roll = a.n.roll || {};
      const t = tg(branchGlyph(roll, edge === 'win'), { ref: a.ref + (edge === 'win' ? '.win' : '.lose') });
      pushBead(t, mx, my, bn, L.nerves, theme, mode, scene, null, col);
    } else if (edge === 'case' && b.caseIn) {
      // issue d'un tirage : le nerf porte les valeurs du dé (« 1 », « 2–6 ») ; un intervalle a une perle un peu plus grande
      const [lo, hi] = b.caseIn.range;
      const bn = Math.max(6, Math.min(lo === hi ? 14 : 17, len / 2 - 3));
      const t = tr(lo, hi, Sy({ ref: b.caseIn.cref }, `issue du tirage : si le dé donne ${lo === hi ? lo : lo + ' à ' + hi}`));
      pushBead(t, mx, my, bn, L.nerves, theme, mode, scene, null, col);
    }
  }
  function drawArrow(a, b, L, col, theme) {
    if (!a) return;
    const ink = col || theme.ink;
    if (onArc(a, b)) {
      const c = arcBetween(a, b);
      const pad = asinD(4 / c.R);
      if (a.orbit === 0) L.arteries.push({ type: 'path', d: p.arc(0, 0, c.R, c.t0, c.t1), stroke: theme.paper, width: 5.5 });
      L.arteries.push({ type: 'path', d: p.arcArrow(0, 0, c.R, c.t0 + pad, c.t1 - pad, 10), stroke: ink, width: 2, ref: b.ref, say: 'flèche : l’étape suivante' });
      return;
    }
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const d = Math.hypot(dx, dy);
    if (d - a.r - b.r < 10) return;
    const ux = dx / d;
    const uy = dy / d;
    const x1 = a.x + ux * (a.r + 3);
    const y1 = a.y + uy * (a.r + 3);
    const x2 = b.x - ux * (b.r + 3);
    const y2 = b.y - uy * (b.r + 3);
    L.arteries.push({ type: 'path', d: p.line(x1, y1, x2, y2) + p.head(x2, y2, deg(Math.atan2(uy, ux)), 10), stroke: ink, width: 2, ref: b.ref, say: 'flèche : l’étape suivante' });
  }

  // ============================================================ ENROULEMENT
  // Quand c'est possible, la chaîne fait le tour du corps (figure plus ronde) :
  // chaque veine suit la précédente sur la même orbite, dans le sens horaire,
  // reliée par un arc ; une seconde issue part vers l'orbite suivante, juste
  // au-dessus de sa veine, et continue à tourner. L'orbite 0 est le corps.
  // Sinon (fiche, trois issues, pas la place, croisement) : l'éventail ci-dessus.
  const ROW_GAP = 34;
  const ext = (v) => v.r + Math.max(14, (v.bmax || v.b || 0) + 6);
  function wrapLayout(roots, held, avail) {
    const all = [];
    let ok = true;
    // enfants « de mise en page » : la suite d'une séquence continue la chaîne
    const lay = (v) => {
      all.push(v);
      // une fiche (fleur) ou un tirage (éventail d'issues) ne s'enroulent pas
      if ((v.sats && v.sats.length) || v.n.t === 'pick') ok = false;
      v.kids.forEach((k, i) => { if (k.edge === 'seq') v.kids[i - 1].v.lkSeq = k.v; k.v.edgeIn = k.edge; });
      if (v.n.t === 'test') {
        // jet : place 0 = RÉUSSI, on continue le cercle ; place 1 = ÉCHOUÉ, on
        // s'en va sur l'orbite suivante (même quand l'autre issue est vide)
        const yes = v.kids.filter((k) => k.ok);
        const no = v.kids.filter((k) => !k.ok);
        if (yes.length > 1 || no.length > 3) ok = false;
        // places suivantes : les issues ÉCHOUÉES, côte à côte sur l'orbite suivante
        v.lk = [yes.length ? yes[0].v : null].concat(no.map((k) => k.v));
      } else v.lk = v.kids.filter((k) => k.edge !== 'seq').map((k) => k.v);
      v.kids.forEach((k) => lay(k.v));
      if (v.lkSeq) {
        // l'étape suivante d'une suite continue la chaîne : un jet dont la
        // réussite a une suite n'a plus de place sur le cercle → éventail
        if (v.n.t !== 'test') v.lk.unshift(v.lkSeq);
        else if (v.lk[0]) ok = false;
        else v.lk[0] = v.lkSeq;
      }
      while (v.lk.length && !v.lk[v.lk.length - 1]) v.lk.pop();
      if (v.n.t !== 'test' && v.lk.length > 2) ok = false;
    };
    roots.forEach((k) => lay(k.v));
    const fail = () => { all.forEach((v) => { delete v.orbit; }); return false; };
    if (!ok) return fail();
    // orbites
    const rowsOf = (v, o) => {
      v.orbit = o;
      if (!v.lk.length) return 1;
      const h0 = v.lk[0] ? rowsOf(v.lk[0], o) : 1;
      const ups = v.lk.slice(1);
      return ups.length ? h0 + Math.max(...ups.map((u) => rowsOf(u, o + h0))) : h0;
    };
    let nRows = 0;
    roots.forEach((k) => { nRows = Math.max(nRows, rowsOf(k.v, 0)); });
    if (all.some((v) => v.orbit === 0 && v.r > G.ON_BODY_MAX)) return fail();
    const maxE = new Array(nRows).fill(0);
    for (const v of all) maxE[v.orbit] = Math.max(maxE[v.orbit], ext(v));
    const R = [G.RB];
    for (let o = 1; o < nRows; o++) R.push(R[o - 1] + maxE[o - 1] + maxE[o] + ROW_GAP);
    // angles relatifs : la suite tourne (pas « st » étiré de « k »), la seconde
    // issue monte d'une orbite
    const step = (a, b, Ro) => 2 * asinD(Math.min(1, (a.r + linkK(b.edgeIn, b) * G.LINK + b.r) / (2 * Ro)));
    const half = (v) => asinD(Math.min(1, ext(v) / R[v.orbit]));
    const subtree = (v) => [v].concat(...v.lk.filter(Boolean).map(subtree));
    const ang = (v, th, k) => {
      v.rel = th;
      // (le trait vers la perle ½ reste court : il ne s'étire pas avec les arcs)
      if (v.lk[0]) ang(v.lk[0], th + (v.lk[0].kind === 'half' ? 1 : k) * step(v, v.lk[0], R[v.orbit]), k);
      const ups = v.lk.slice(1);
      if (ups.length === 1) ang(ups[0], th, k);
      else if (ups.length > 1) {
        // plusieurs issues qui s'en vont : côte à côte sur l'orbite suivante,
        // chacune après la chaîne de la précédente, centrées au-dessus du jet
        const Ro = R[ups[0].orbit];
        const at = [0];
        ang(ups[0], 0, k);
        for (let i = 1; i < ups.length; i++) {
          const hi = Math.max(...subtree(ups[i - 1]).map((w) => w.rel + half(w)));
          at.push(hi + half(ups[i]) + 2 * asinD(Math.min(1, 4 / Ro)));
          ang(ups[i], at[i], k);
        }
        const shift = th - (at[0] + at[at.length - 1]) / 2;
        ups.forEach((u, i) => ang(u, at[i] + shift, k));
      }
    };
    const segsFor = (k) => roots.map((r) => {
      const nodes = [];
      const walk = (v) => { nodes.push(v); v.kids.forEach((c) => walk(c.v)); };
      walk(r.v);
      ang(r.v, 0, k);
      const lo = Math.min(...nodes.map((v) => v.rel - half(v)));
      const hi = Math.max(...nodes.map((v) => v.rel + half(v)));
      return { nodes, lo, hi };
    });
    const totalOf = (segs) => segs.reduce((s2, g) => s2 + g.hi - g.lo, 0);
    // figure plus ronde : les arcs s'allongent pour couvrir environ la moitié du tour
    const t1 = totalOf(segsFor(1));
    const kFill = Math.max(1, Math.min(2, (0.5 * avail) / t1));
    for (const k of kFill > 1.01 ? [kFill, (1 + kFill) / 2, 1] : [1]) {
      if (placeWrapped(segsFor(k))) return true;
    }
    return fail();

    function placeWrapped(segs) {
    const total = totalOf(segs);
    if (total + 4 * segs.length > avail) return false;
    const gap = (avail - total) / segs.length;
    let a = -90 + held.cw + 1 + gap / 2;
    for (const g of segs) {
      for (const v of g.nodes) {
        v.th = v.rel + a - g.lo;
        v.Rc = R[v.orbit];
        v.x = v.Rc * Math.cos(SC.rad(v.th));
        v.y = v.Rc * Math.sin(SC.rad(v.th));
      }
      a += g.hi - g.lo + gap;
    }
    // contrôle : aucune veine ne touche une autre ; aucun lien ne traverse une veine
    const e2 = (v) => v.r + (v.bmax || v.b || 0);
    for (let i = 0; i < all.length; i++) {
      for (let j = i + 1; j < all.length; j++) {
        if (Math.hypot(all[i].x - all[j].x, all[i].y - all[j].y) < e2(all[i]) + e2(all[j]) + 3) return false;
      }
    }
    for (const v of all) {
      for (const c of v.lk) {
        if (!c) continue;
        const others = all.filter((w) => w !== v && w !== c);
        if (onArc(v, c)) {
          const q = arcBetween(v, c);
          if (q.t1 - q.t0 < 2) return false;
          for (let t = q.t0; t <= q.t1; t += 2) {
            const [x, y] = p.pt(0, 0, q.R, t);
            if (others.some((w) => Math.hypot(w.x - x, w.y - y) < e2(w) + 4)) return false;
          }
        } else {
          const d = Math.hypot(c.x - v.x, c.y - v.y) || 1;
          const ux = (c.x - v.x) / d;
          const uy = (c.y - v.y) / d;
          const x1 = v.x + ux * v.r;
          const y1 = v.y + uy * v.r;
          const x2 = c.x - ux * c.r;
          const y2 = c.y - uy * c.r;
          if (others.some((w) => segDist(x1, y1, x2, y2, w.x, w.y) < e2(w) + 5)) return false;
        }
      }
    }
    return true;
    }
  }

  // ============================================================ LAYOUT
  let LMODE = 'cistercian'; // mode des chiffres de la figure en cours (mesures de lisibilité)
  let GROW = 'all'; // croissance des veines dont les noms écrits seraient trop petits : all · outer · none
  SC.layout = function layout(sp0, opt = {}) {
    const sp = SC.prog.ensure(sp0);
    const theme = opt.theme || SC.themes.light;
    const mode = opt.numerals || 'cistercian';
    LMODE = mode;
    const mono = !!opt.mono;
    const scene = { tokens: [], shapes: [], disks: [], theme, mode };
    const L = { body: [], core: [], bones: [], arteries: [], veins: [], nerves: [], beads: [] };

    const pal = (k) => (mono ? theme.ink : SC.tone(PALETTE[k] || null, theme));
    const held = layoutBody(sp, scene, L, theme, mode, pal);
    layoutCore(sp, scene, L, theme, mode, pal);

    // ---- programme : arbre de satellites ----
    const prog = sp.program;
    const roots = prog.t === 'all'
      ? (prog.children || []).map((c, i) => ({ v: buildTree(c, 'p.' + i), edge: 'plain' }))
      : [{ v: buildTree(prog, 'p'), edge: 'plain' }];
    const top = { kids: roots };
    roots.forEach((k) => { k.v.isRoot = true; prepare(k.v, theme); });
    // le haut du corps (portée · œil · durée) est réservé
    const avail = 360 - held.cw - held.ccw - 2;
    // d'abord : la chaîne enroulée autour du corps ; sinon l'éventail
    // (les noms écrits trop petits font grandir leur veine ; si cela empêche l'enroulement, on
    // enroule sans croissance, puis on laisse grandir les seules veines des orbites extérieures)
    const sizeAll = (g) => { GROW = g; roots.forEach((k) => size(k.v, 1)); };
    sizeAll('all');
    let wrapped = wrapLayout(roots, held, avail);
    if (!wrapped) {
      sizeAll('none');
      wrapped = wrapLayout(roots, held, avail);
      if (wrapped) {
        sizeAll('outer');
        if (!wrapLayout(roots, held, avail)) { sizeAll('none'); wrapLayout(roots, held, avail); }
      } else GROW = 'all';
    }
    let scale = 1;
    let spread = 1;
    let push = 0;
    for (let iter = 0; iter < 40 && !wrapped; iter++) {
      roots.forEach((k) => size(k.v, scale));
      roots.forEach((k) => radii(k.v, G.RB + push + Math.max(0, (k.v.r - G.ON_BODY_MAX) * (1 + G.BEAD)), spread));
      const total = roots.reduce((s, k) => s + widths(k.v), 0);
      if (total <= avail) break;
      if (iter < 10) spread *= 1.18;
      else if (iter < 20) push += 30;
      else scale *= 0.92;
    }
    const total = wrapped ? 0 : roots.reduce((s, k) => s + k.v.W, 0);
    const gap = roots.length ? (avail - total) / roots.length : 0;
    // le plus grand éventail qui ne fait se croiser aucune artère et aucune veine
    for (const f of wrapped ? [] : [0.7, 0.5, 0.35, 0.24, 0.16, 0.1, 0.05, 0]) {
      let a = -90 + held.cw + 1 + gap / 2;
      for (const k of roots) { angles(k.v, a + k.v.W / 2, k.v.W + gap, f); a += k.v.W + gap; }
      if (!collides(roots)) break;
    }
    top.x = 0;
    top.y = 0;
    roots.forEach((k) => { k.v.edge = 'plain'; attachments(k.v, null, true); });
    roots.forEach((k) => drawVein(k.v, scene, L, theme, mode, pal));
    scene.wrapped = wrapped;

    scene.shapes = [].concat(L.body, L.arteries, L.core, L.bones, L.veins, L.nerves, L.beads);
    for (const t of scene.tokens) if (!t.color || mono) t.color = theme.ink;

    // cadre : carré qui contient tout
    let x0 = -G.RB - 10;
    let y0 = -G.RB - G.EYE - 10;
    let x1 = G.RB + 10;
    let y1 = G.RB + 10;
    for (const d of scene.disks) {
      x0 = Math.min(x0, d.x - d.r);
      y0 = Math.min(y0, d.y - d.r);
      x1 = Math.max(x1, d.x + d.r);
      y1 = Math.max(y1, d.y + d.r);
    }
    const m = 24;
    const side = Math.max(x1 - x0, y1 - y0) + 2 * m;
    const cx = (x0 + x1) / 2;
    const cy = (y0 + y1) / 2;
    scene.view = [SC.r2(cx - side / 2), SC.r2(cy - side / 2), SC.r2(side), SC.r2(side)];
    return scene;
  };

  // ---------- contrôle des chevauchements ----------
  // jetons (boîtes) et disques (veines, perles) : deux veines ou deux perles ne
  // doivent jamais se toucher ; une perle peut être posée sur le bord de sa veine.
  SC.overlaps = function overlaps(scene, tol = 0.5) {
    const box = (t) => {
      const w = t.box || t.w;
      const h = t.box || t.h;
      return [t.x - w / 2 + tol, t.y - h / 2 + tol, t.x + w / 2 - tol, t.y + h / 2 - tol];
    };
    const B = scene.tokens.map(box);
    const out = [];
    for (let i = 0; i < B.length; i++) {
      for (let j = i + 1; j < B.length; j++) {
        const a = B[i];
        const b = B[j];
        if (a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]) out.push([scene.tokens[i], scene.tokens[j]]);
      }
    }
    const D = scene.disks || [];
    for (let i = 0; i < D.length; i++) {
      for (let j = i + 1; j < D.length; j++) {
        let a = D[i];
        let b = D[j];
        if (a.kind !== b.kind) {
          // une perle peut être posée sur le bord de sa propre veine, pas sur une autre
          if (a.kind === 'vein') [a, b] = [b, a];
          if (a.owner === b.ref) continue;
        }
        if (Math.hypot(a.x - b.x, a.y - b.y) < a.r + b.r - tol) out.push([a, b]);
      }
    }
    return out;
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC.layout;
})(typeof window !== 'undefined' ? window : globalThis);

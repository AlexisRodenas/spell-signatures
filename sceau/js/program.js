/* Sceau — le programme d'un sort : un arbre de blocs, comme du code.
 *
 *   effet     { t:'effect', verb, objects, qty, recipient, dur, entity }      (feuille)
 *   portée    { t:'scope', bind, children }    « pour ces cibles / dans cette zone »
 *   condition { t:'test', roll, win, lose }    jet : branche « réussite du lanceur »
 *                                              (cible rate sa sauvegarde, attaque touche)
 *                                              et branche « échec du lanceur »
 *   moment    { t:'when', on, children }       « quand… » (début de tour, entrée…)
 *   suite     { t:'seq', children }            dans l'ordre, l'un après l'autre
 *   ensemble  { t:'all', children }            simultané (racine par défaut)
 *
 * Un bloc peut contenir n'importe quel bloc : le langage est récursif, donc il
 * peut décrire des sorts aussi complexes qu'on veut.
 *
 * sort = { level, casting, components, range, duration, upcast, program }
 */
(function (root) {
  'use strict';
  const SC = root.SC;
  const M = SC.model;

  const P = (SC.prog = {});
  P.CONTAINERS = ['scope', 'test', 'when', 'seq', 'all'];
  P.WHEN = ['startTurn', 'endTurn', 'startEach', 'endEach', 'enter', 'trigger', 'action', 'bonus', 'hit', 'endSpell'];
  P.BIND_KINDS = ['targets', 'area', 'self', 'summoned'];

  // ---------- fabriques ----------
  P.effect = (c) => ({
    t: 'effect', verb: c.verb, objects: (c.objects || []).slice(), qty: c.qty ? SC.clone(c.qty) : null,
    recipient: c.recipient && c.recipient !== 'target' ? c.recipient : 'target', dur: c.dur || null, entity: c.entity || null,
  });
  P.blankEffect = () => P.effect({ verb: 'inflict', objects: ['fire'] });
  P.blank = (t) => {
    if (t === 'effect') return P.blankEffect();
    if (t === 'scope') return { t, bind: { kind: 'targets', who: 'creature', count: 1, upTo: false, all: false, filters: [], except: [] }, children: [] };
    if (t === 'test') return { t, roll: { kind: 'save', ability: 'dex', attack: null, adv: [], dis: [] }, win: [], lose: [] };
    if (t === 'when') return { t, on: 'startEach', children: [] };
    return { t, children: [] };
  };

  // ---------- parcours ----------
  // chemins : 'p' (racine), 'p.0', 'p.0.w1' (branche win, 2e bloc), 'p.0.l0'…
  P.kids = (n) => (n.t === 'test' ? null : n.children || []);
  P.walk = function walk(n, path, fn, ctx = []) {
    fn(n, path, ctx);
    if (n.t === 'test') {
      (n.win || []).forEach((c, i) => walk(c, path + '.w' + i, fn, ctx.concat([n.roll.kind + ':win'])));
      (n.lose || []).forEach((c, i) => walk(c, path + '.l' + i, fn, ctx.concat([n.roll.kind + ':lose'])));
    } else if (n.children) n.children.forEach((c, i) => walk(c, path + '.' + i, fn, ctx.concat([n.t === 'when' ? 'when:' + n.on : n.t === 'scope' ? 'scope:' + n.bind.kind : n.t])));
  };
  P.get = function get(rootNode, path) {
    let n = rootNode;
    for (const seg of path.split('.').slice(1)) {
      if (!n) return null;
      if (/^w\d+$/.test(seg)) n = n.win[+seg.slice(1)];
      else if (/^l\d+$/.test(seg)) n = n.lose[+seg.slice(1)];
      else n = (n.children || [])[+seg];
    }
    return n;
  };
  // liste qui contient le nœud au chemin donné, et son index
  P.parentList = function parentList(rootNode, path) {
    const segs = path.split('.');
    const last = segs.pop();
    const parent = P.get(rootNode, segs.join('.'));
    if (!parent) return null;
    if (/^w\d+$/.test(last)) return { list: parent.win, i: +last.slice(1) };
    if (/^l\d+$/.test(last)) return { list: parent.lose, i: +last.slice(1) };
    return { list: parent.children, i: +last };
  };
  // poids d'un sous-arbre (pour donner plus de place aux blocs riches)
  P.weight = function weight(n) {
    if (n.t === 'effect') return n.entity && SC.entities.hasStats(n.entity) ? 5 : 1;
    const ks = n.t === 'test' ? (n.win || []).concat(n.lose || []) : n.children || [];
    return 0.6 + ks.reduce((s, k) => s + weight(k), 0) + (n.t === 'test' ? 0.8 : 0);
  };

  // ---------- normalisation ----------
  function normQty(q) {
    if (!q) return null;
    const o = {};
    for (const [k, v] of Object.entries(q)) {
      if (v === null || v === undefined || v === '' || v === false) continue;
      if (v === 0 && !(k === 'n' && q.op === 'set')) continue;
      o[k] = v;
    }
    return Object.keys(o).length ? o : null;
  }
  P.normalizeNode = function normalizeNode(n) {
    if (!n) return null;
    if (n.t === 'effect') {
      const c = M.normalize({ clauses: [Object.assign({}, n, { t: undefined })] }).clauses[0];
      return { t: 'effect', verb: c.verb, objects: c.objects, qty: normQty(c.qty), recipient: c.recipient || 'target', dur: c.dur, entity: c.entity };
    }
    if (n.t === 'test') {
      const r = Object.assign({ kind: 'save', ability: null, attack: null, adv: [], dis: [] }, n.roll || {});
      r.adv = (r.adv || []).slice().sort();
      r.dis = (r.dis || []).slice().sort();
      return { t: 'test', roll: r, win: (n.win || []).map(normalizeNode).filter(Boolean), lose: (n.lose || []).map(normalizeNode).filter(Boolean) };
    }
    const o = { t: n.t, children: (n.children || []).map(normalizeNode).filter(Boolean) };
    if (n.t === 'when') o.on = n.on || 'startEach';
    if (n.t === 'scope') {
      const b = Object.assign({ kind: 'targets', who: 'creature', count: 1, upTo: false, all: false, filters: [], except: [], maxSize: null, maxHp: null, spread: null, scale: 0, area: null }, n.bind || {});
      b.filters = (b.filters || []).slice().sort();
      b.except = (b.except || []).slice().sort();
      if (b.area) b.area = Object.assign({ origin: 'point', size2: null, size3: null, scale: null, mobile: false }, b.area);
      o.bind = b;
    }
    return o;
  };

  // ---------- compilation : modèle à plat (encodeur) → programme ----------
  const OUTSIDE = ['summon', 'create', 'cast'];
  P.compile = function compile(flat) {
    const sp = M.normalize(flat);
    const r = sp.resolution;
    const t = sp.targets;
    const a = sp.area;
    const hasRoll = r.kind !== 'none';
    const roll = { kind: r.kind, ability: r.ability, attack: r.attack, adv: r.adv || [], dis: r.dis || [] };

    // corps d'un groupe de clauses : partage entre les branches du jet
    function body(clauses) {
      if (!hasRoll) return clauses.map(P.effect);
      const always = [];
      const win = [];
      const lose = [];
      for (const c of clauses) {
        const g = c.gate || 'default';
        if (g === 'half') {
          win.push(P.effect(c));
          const h = P.effect(c);
          h.qty = Object.assign({}, h.qty || {}, { op: 'half' });
          lose.push(h);
        } else if (g === 'success' || g === 'miss') lose.push(P.effect(c));
        else if (g === 'fail') win.push(P.effect(c));
        else if (g === 'always') always.push(P.effect(c));
        else if (M.HOSTILE.includes(c.verb)) win.push(P.effect(c));
        else always.push(P.effect(c));
      }
      const out = always;
      if (win.length || lose.length) out.push({ t: 'test', roll: SC.clone(roll), win, lose });
      return out;
    }

    // les clauses qui ne visent pas les cibles (créations, invocations, effets
    // sur vous, ordres donnés à la créature invoquée)
    const hasSummon = sp.clauses.some((c) => c.verb === 'summon');
    const outside = [];
    const selfClauses = [];
    const summonedClauses = [];
    const inside = [];
    for (const c of sp.clauses) {
      if (OUTSIDE.includes(c.verb) && c.recipient !== 'self') outside.push(c);
      else if (hasSummon && ['control', 'communicate'].includes(c.verb) && c.recipient !== 'self') summonedClauses.push(c);
      else if (c.recipient === 'self' && t.kind !== 'self') selfClauses.push(Object.assign({}, c, { recipient: 'target' }));
      else inside.push(c);
    }
    // Regroupement par moment. Un effet retardé qui a son propre jet devient
    // « quand … → jet → … » ; sans jet propre, il dépend du jet initial et se
    // place dans la branche de réussite : « jet → réussite → quand … → effet ».
    function byTiming(clauses) {
      const groups = new Map();
      for (const c of clauses) {
        const k = c.timing || 'cast';
        if (!groups.has(k)) groups.set(k, []);
        groups.get(k).push(c);
      }
      const out = body(groups.get('cast') || []);
      let mainTest = out.find((n) => n.t === 'test');
      const nestInWin = (node) => {
        if (!mainTest) { mainTest = { t: 'test', roll: SC.clone(roll), win: [], lose: [] }; out.push(mainTest); }
        mainTest.win.push(node);
      };
      for (const [k, cs] of groups) {
        if (k === 'cast') continue;
        const own = cs.some((c) => c.ownSave) || !hasRoll;
        if (own) out.push({ t: 'when', on: k, children: body(cs) });
        else {
          const hostile = cs.filter((c) => M.HOSTILE.includes(c.verb) || (c.gate && c.gate !== 'default'));
          const rest = cs.filter((c) => !hostile.includes(c));
          if (hostile.length) nestInWin({ t: 'when', on: k, children: hostile.map(P.effect) });
          if (rest.length) out.push({ t: 'when', on: k, children: rest.map(P.effect) });
        }
      }
      // nouveau jet à chaque tour pour mettre fin à l'effet : dans la branche de réussite
      const rep = clauses.filter((c) => c.repeatSave);
      if (rep.length && hasRoll) {
        const objs = [...new Set(rep.flatMap((c) => c.objects))];
        nestInWin({ t: 'when', on: 'endEach', children: [{ t: 'test', roll: SC.clone(roll), win: [], lose: [P.effect({ verb: 'end', objects: objs })] }] });
      }
      return out;
    }

    const nodes = [];
    if (inside.length) {
      let bind;
      if (t.kind === 'self' && !a) bind = { kind: 'self' };
      else {
        bind = {
          kind: a ? 'area' : 'targets', who: t.kind === 'self' ? 'creature' : t.kind, count: t.count, upTo: t.upTo, all: t.all,
          filters: t.filters, except: t.except, maxSize: t.maxSize, maxHp: t.maxHp, spread: t.spread, scale: t.scale, area: a ? SC.clone(a) : null,
        };
      }
      nodes.push({ t: 'scope', bind, children: byTiming(inside) });
    }
    if (selfClauses.length) nodes.push({ t: 'scope', bind: { kind: 'self' }, children: byTiming(selfClauses) });
    for (const c of outside) {
      const e = P.effect(c);
      if (c.timing && c.timing !== 'cast') nodes.push({ t: 'when', on: c.timing, children: [e] });
      else nodes.push(e);
    }
    if (summonedClauses.length) {
      const kids = summonedClauses.map((c) => {
        const e = P.effect(c);
        if (e.objects.every((o) => ['creature', 'beast', 'undead', 'object', 'elemental', 'fey', 'fiend', 'celestial', 'spirit', 'steed'].includes(o))) e.objects = [];
        return c.timing && c.timing !== 'cast' ? { t: 'when', on: c.timing, children: [e] } : e;
      });
      nodes.push({ t: 'scope', bind: { kind: 'summoned' }, children: kids });
    }
    const program = nodes.length === 1 ? nodes[0] : { t: 'all', children: nodes };
    return P.normalizeNode(program);
  };

  // Sort complet (en-tête + programme) à partir du modèle à plat
  P.fromFlat = function fromFlat(flat) {
    const s = M.normalize(flat);
    return {
      name: s.name, school: s.school, meta: s.meta,
      level: s.level, casting: s.casting, components: s.components, range: s.range, duration: s.duration, upcast: s.upcast || null,
      program: P.compile(s),
    };
  };
  P.normalize = function normalize(sp) {
    const s = SC.clone(sp);
    const b = M.blank();
    for (const k of ['casting', 'components', 'range', 'duration']) s[k] = Object.assign({}, b[k], s[k] || {});
    s.level = Math.max(0, Math.min(9, s.level | 0));
    s.upcast = s.upcast || null;
    s.program = P.normalizeNode(s.program || { t: 'all', children: [] });
    return s;
  };
  // Signature : tout ce que la figure dessine, et rien d'autre.
  P.signature = function signature(sp) {
    const s = P.normalize(sp);
    const out = { level: s.level, casting: s.casting, components: s.components, range: s.range, duration: s.duration, upcast: s.upcast, program: s.program };
    P.walk(out.program, 'p', (n) => { if (n.t === 'effect' && n.entity) delete n.entity.form; });
    return SC.stable(out);
  };
  // Traits de chaque feuille avec son contexte (pour comparer deux figures)
  P.features = function features(sp) {
    const s = P.normalize(sp);
    const out = [];
    P.walk(s.program, 'p', (n, path, ctx) => {
      if (n.t === 'effect') out.push({ ctx: ctx.join('/'), verb: n.verb, objects: n.objects.slice().sort().join('+'), qty: SC.stable(n.qty || null), entity: SC.stable(n.entity || null) });
      if (n.t === 'scope') out.push({ ctx: ctx.join('/'), verb: 'scope', objects: SC.stable(n.bind), qty: '', entity: '' });
      if (n.t === 'test') out.push({ ctx: ctx.join('/'), verb: 'test', objects: SC.stable(n.roll), qty: '', entity: '' });
      if (n.t === 'when') out.push({ ctx: ctx.join('/'), verb: 'when', objects: n.on, qty: '', entity: '' });
    });
    return out;
  };
  // Migration : ancien modèle à plat → programme
  P.ensure = (sp) => (sp && sp.program ? P.normalize(sp) : P.fromFlat(sp));

  if (typeof module !== 'undefined' && module.exports) module.exports = P;
})(typeof window !== 'undefined' ? window : globalThis);

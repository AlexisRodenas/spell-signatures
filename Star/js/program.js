/* Star — le programme d'un sort : un arbre de blocs, comme du code.
 *
 *   effet     { t:'effect', verb, objects, qty, recipient, dur, entity }      (feuille)
 *   portée    { t:'scope', bind, children }    « pour ces cibles / dans cette zone »
 *   condition { t:'test', roll, win, lose }    jet : branche « réussite du lanceur »
 *                                              (cible rate sa sauvegarde, attaque touche)
 *                                              et branche « échec du lanceur »
 *   moment    { t:'when', on, arg?, children } « quand… » (début de tour, entrée, déplacement…)
 *   tirage    { t:'pick', die:{n,d}, children } on lance le dé : ses enfants sont des cas
 *   cas       { t:'case', lo, hi, children }   ce qui arrive si le dé donne lo à hi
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
  P.CONTAINERS = ['scope', 'test', 'when', 'seq', 'all', 'pick', 'case'];
  P.WHEN = ['startTurn', 'endTurn', 'startEach', 'endEach', 'enter', 'moves', 'casts', 'trigger', 'action', 'bonus', 'hit', 'hitBy', 'damaged', 'escape', 'endSpell'];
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
    if (t === 'pick') return { t, die: { n: 1, d: 6 }, children: [{ t: 'case', lo: 1, hi: 3, children: [] }, { t: 'case', lo: 4, hi: 6, children: [] }] };
    if (t === 'case') return { t, lo: 1, hi: 1, children: [] };
    return { t, children: [] };
  };
  // le nom d'une issue de tirage : « 1 », « 2-6 »
  P.caseKey = (n) => (n.lo === n.hi ? String(n.lo) : n.lo + '-' + n.hi);

  // ---------- parcours ----------
  // chemins : 'p' (racine), 'p.0', 'p.0.w1' (branche win, 2e bloc), 'p.0.l0'…
  P.kids = (n) => (n.t === 'test' ? null : n.children || []);
  P.walk = function walk(n, path, fn, ctx = []) {
    fn(n, path, ctx);
    if (n.t === 'test') {
      (n.win || []).forEach((c, i) => walk(c, path + '.w' + i, fn, ctx.concat([n.roll.kind + ':win'])));
      (n.lose || []).forEach((c, i) => walk(c, path + '.l' + i, fn, ctx.concat([n.roll.kind + ':lose'])));
    } else if (n.children) {
      const here = n.t === 'when' ? 'when:' + n.on + (n.arg ? SC.stable(n.arg) : '') : n.t === 'scope' ? 'scope:' + n.bind.kind : n.t === 'pick' ? 'pick:' + n.die.n + 'd' + n.die.d : n.t === 'case' ? 'case:' + P.caseKey(n) : n.t;
      n.children.forEach((c, i) => walk(c, path + '.' + i, fn, ctx.concat([here])));
    }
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
    return 0.6 + ks.reduce((s, k) => s + weight(k), 0) + (n.t === 'test' || n.t === 'pick' ? 0.8 : 0);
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
    if (n.t === 'when') {
      o.on = n.on || 'startEach';
      // précision du moment (« se déplace volontairement d'au moins 5 pieds », « tous les 5 pieds »)
      const a = n.arg ? Object.fromEntries(Object.entries(n.arg).filter(([, v]) => v != null && v !== false && v !== 0)) : null;
      if (a && Object.keys(a).length) o.arg = a;
    }
    if (n.t === 'pick') {
      const d = n.die || {};
      o.die = { n: Math.max(1, d.n | 0 || 1), d: Math.max(2, d.d | 0 || 6) };
      o.children = o.children.filter((k) => k.t === 'case').sort((a, b) => a.lo - b.lo || a.hi - b.hi);
    }
    if (n.t === 'case') {
      o.lo = Math.max(1, n.lo | 0 || 1);
      o.hi = Math.max(o.lo, n.hi | 0 || o.lo);
    }
    if (n.t === 'scope') {
      const b = Object.assign({ kind: 'targets', who: 'creature', count: 1, upTo: false, all: false, filters: [], except: [], maxSize: null, maxHp: null, spread: null, scale: 0, area: null, abil: null }, n.bind || {});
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
    // le jet a-t-il lieu au lancement ? (sinon il n'a lieu qu'à un moment donné : début de ses tours…)
    const initRoll = hasRoll && r.initial !== false;
    // contexte du jet du sort ; une ligne de tirage qui a lieu plus tard (après l'échec) n'a pas ce jet
    const MAIN = { hasRoll, roll, initRoll };
    const NOROLL = { hasRoll: false, roll: null, initRoll: false };
    const groupBy = (xs, key) => {
      const g = new Map();
      for (const x of xs) {
        const k = key(x);
        if (!g.has(k)) g.set(k, []);
        g.get(k).push(x);
      }
      return g;
    };
    // le moment d'une clause, avec sa précision éventuelle (« se déplace d'au moins 5 pieds »)
    const timingKey = (c) => (c.timing || 'cast') + (c.whenArg ? '|' + SC.stable(c.whenArg) : '');
    const whenNode = (k, children) => {
      const i = k.indexOf('|');
      return i < 0 ? { t: 'when', on: k, children } : { t: 'when', on: k.slice(0, i), arg: JSON.parse(k.slice(i + 1)), children };
    };

    // corps d'un groupe de clauses : partage entre les branches du jet. Un effet
    // qui a son propre jet (une autre caractéristique, « must succeed on a Strength
    // saving throw or become restrained ») a son propre test ; s'il suit l'échec du
    // premier jet, il se place dans la branche d'échec de celui-ci.
    function body(all, R = initRoll ? roll : null) {
      // autour de la cible (« each creature within 10 feet of the target ») : sa propre portée
      const splash = all.filter((c) => c.splash);
      // conditions « si … » sur un fait (les compteurs vont dans le jet répété, voir byTiming)
      const conds = all.filter((c) => !c.splash && c.cond);
      const clauses = all.filter((c) => !c.splash && !c.cond);
      const out = bodyRolls(clauses, R);
      let first = R ? out.find((n) => n.t === 'test' && n.roll.kind === R.kind && n.roll.ability === R.ability) : null;
      // ce qui dépend du jet du sort (effet hostile, issue choisie) se place dans sa branche « échoue »
      // (le jet existe même si tout ce qu'il commande est sous condition : Divine Word, Toll the Dead)
      const dependsOnRoll = (cs) => cs.some((c) => (M.HOSTILE.includes(c.verb) || (c.gate && c.gate !== 'default') || c.nestWin) && !c.roll);
      const place = (node, cs) => {
        if (!(R && dependsOnRoll(cs))) return out.push(node);
        if (!first) { first = { t: 'test', roll: SC.clone(R), win: [], lose: [] }; out.push(first); }
        return first.win.push(node);
      };
      for (const [node, cs] of condNodes(conds)) place(node, cs);
      const sg = new Map();
      for (const c of splash) {
        const k = SC.stable(c.splash);
        if (!sg.has(k)) sg.set(k, []);
        sg.get(k).push(c);
      }
      for (const cs of sg.values()) {
        const sp0 = cs[0].splash;
        const node = {
          t: 'scope',
          bind: { kind: 'area', who: 'creature', count: sp0.all ? 0 : 1, upTo: false, all: !!sp0.all, filters: [], except: [], area: { shape: 'sphere', size: sp0.size, origin: 'creature' } },
          // les créatures autour de la cible subissent l'effet sans relancer le jet du sort (leur propre jet éventuel
          // reste) — sauf si elles font elles-mêmes le jet (« each creature within 5 feet of it must make a Dexterity saving throw »)
          children: sp0.save ? bodyRolls(cs, hasRoll ? roll : null) : inner(cs),
        };
        if (sp0.always || sp0.save) out.push(node);
        else place(node, cs.map((c) => Object.assign({}, c, { nestWin: true })));
      }
      return out;
    }
    // effets sans jet du sort : un jet propre éventuel (autre caractéristique), sinon l'effet seul
    function inner(cs) {
      const out = cs.filter((c) => !c.roll).map(P.effect);
      const g = new Map();
      for (const c of cs.filter((x) => x.roll)) {
        const k = SC.stable(c.roll);
        if (!g.has(k)) g.set(k, []);
        g.get(k).push(c);
      }
      for (const x of g.values()) out.push(...bodyWith(x, Object.assign({ attack: null, adv: [], dis: [] }, x[0].roll)));
      return out;
    }
    // les conditions « si … » : un cercle par condition ; une liste de seuils devient une
    // cascade « si ≤ 20 … sinon si ≤ 30 … sinon … » (du plus petit seuil au plus grand)
    function condNodes(conds) {
      const groups = new Map();
      for (const c of conds) {
        const p = Object.assign({}, c.cond);
        const k = p.chain ? 'chain:' + p.chain : SC.stable(Object.assign(p, { neg: undefined }));
        if (!groups.has(k)) groups.set(k, []);
        groups.get(k).push(c);
      }
      const res = [];
      const predOf = (c) => { const p = Object.assign({}, c.cond); delete p.neg; delete p.chain; return p; };
      for (const [k, cs] of groups) {
        if (k.startsWith('chain:')) {
          const ns = [...new Set(cs.filter((c) => !c.cond.neg).map((c) => c.cond.n))].sort((x, y) => x - y);
          let tail = inner(cs.filter((c) => c.cond.neg));
          for (let i = ns.length - 1; i >= 0; i--) {
            const here = cs.filter((c) => !c.cond.neg && c.cond.n === ns[i]);
            tail = [{ t: 'test', roll: { kind: 'if', pred: predOf(here[0]), ability: null, attack: null, adv: [], dis: [] }, win: inner(here), lose: tail }];
          }
          res.push([tail[0], cs]);
        } else {
          const yes = cs.filter((c) => !c.cond.neg);
          const no = cs.filter((c) => c.cond.neg);
          res.push([{ t: 'test', roll: { kind: 'if', pred: predOf(cs[0]), ability: null, attack: null, adv: [], dis: [] }, win: inner(yes), lose: inner(no) }, cs]);
        }
      }
      return res;
    }
    function bodyRolls(clauses, R) {
      const out = bodyWith(clauses.filter((c) => !c.roll), R);
      const groups = new Map();
      for (const c of clauses.filter((x) => x.roll)) {
        const k = SC.stable(c.roll);
        if (!groups.has(k)) groups.set(k, []);
        groups.get(k).push(c);
      }
      const first = out.find((n) => n.t === 'test');
      for (const cs of groups.values()) {
        const nodes = bodyWith(cs, Object.assign({ attack: null, adv: [], dis: [] }, cs[0].roll));
        if (first && cs.every((c) => c.nestWin)) first.win.push(...nodes);
        else out.push(...nodes);
      }
      return out;
    }
    function bodyWith(clauses, roll) {
      if (!roll) return clauses.map(P.effect);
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
      // déplacer ce que le sort a créé (sa zone, ses lumières, sa lame) : pas un effet sur les cibles
      // (sauf la cible déplacée au hasard : « moves in a random direction »)
      if ((OUTSIDE.includes(c.verb) || (c.verb === 'move' && c.objects.length && !M.TARGET_KINDS.includes(c.objects[0]) && c.objects[0] !== 'random')) && c.recipient !== 'self') outside.push(c);
      else if (hasSummon && (['control', 'communicate'].includes(c.verb) || (c.verb === 'end' && c.objects.includes('control'))) && c.recipient !== 'self') summonedClauses.push(c);
      else if (c.recipient === 'self' && t.kind !== 'self') selfClauses.push(Object.assign({}, c, { recipient: 'target' }));
      else inside.push(c);
    }
    // Regroupement par moment. Un effet retardé qui a son propre jet devient
    // « quand … → jet → … » ; sans jet propre, il dépend du jet initial et se
    // place dans la branche de réussite : « jet → réussite → quand … → effet ».
    // Tirage au dé (« roll a d8 to determine… », « On a roll of 11 or higher… ») : un cercle
    // dont le centre est le dé ; chaque issue part sur son propre trait, qui porte ses valeurs.
    // Tiré au lancement, chaque ligne garde le jet du sort (Prismatic Spray : chaque rayon a
    // sa sauvegarde) ; tiré plus tard (« at the start of each of its turns »), le tirage suit
    // l'échec du jet du sort et ses lignes n'ont plus ce jet (Confusion).
    function pickTree(rest, picked, C) {
      const out = rest.length ? byTiming(rest, C) : [];
      for (const cs of groupBy(picked, (c) => c.pick.g).values()) {
        const pk = cs[0].pick;
        const later = !!pk.at && pk.at !== 'cast';
        // tiré plus tard, ou après la réussite du jet (le type des dégâts : Chaos Bolt) : les lignes n'ont plus le jet du sort
        const nested = later || !!pk.afterWin;
        const Cc = nested ? NOROLL : C;
        const cases = [...groupBy(cs, (c) => c.pick.lo + '-' + c.pick.hi).values()].sort((a, b) => a[0].pick.lo - b[0].pick.lo);
        const kids = cases.map((ccs) => ({ t: 'case', lo: ccs[0].pick.lo, hi: ccs[0].pick.hi, children: byTiming(ccs.map((c) => Object.assign({}, c, { pick: null })), Cc) }));
        let node = { t: 'pick', die: { n: pk.n || 1, d: pk.d }, children: kids };
        if (later) node = { t: 'when', on: pk.at, children: [node] };
        const dependent = C.initRoll && nested && cs.some((c) => c.recipient !== 'self');
        if (dependent) {
          let t0 = out.find((n) => n.t === 'test' && n.roll.kind === C.roll.kind && n.roll.ability === C.roll.ability);
          if (!t0) { t0 = { t: 'test', roll: SC.clone(C.roll), win: [], lose: [] }; out.push(t0); }
          t0.win.push(node);
        } else out.push(node);
      }
      return out;
    }
    function byTiming(all, C = MAIN) {
      const picked = all.filter((c) => c.pick);
      if (picked.length) return pickTree(all.filter((c) => !c.pick), picked, C);
      const escapes = all.filter((c) => c.escape);
      const clauses = all.filter((c) => !c.escape && !(C.hasRoll && c.cond && c.cond.kind === 'times'));
      const groups = groupBy(clauses, timingKey);
      const out = body(groups.get('cast') || [], C.initRoll ? C.roll : null);
      let mainTest = C.initRoll ? out.find((n) => n.t === 'test') : null;
      // sans jet au lancement, ce qui suit le jet se place au même niveau
      const nestInWin = (node) => {
        if (!C.initRoll) return out.push(node);
        if (!mainTest) { mainTest = { t: 'test', roll: SC.clone(C.roll), win: [], lose: [] }; out.push(mainTest); }
        mainTest.win.push(node);
      };
      // un effet qui dépend d'un état imposé (« While restrained by this spell… ») se range là où l'état est imposé
      const deferred = [];
      for (const [k, cs0] of groups) {
        if (k === 'cast') continue;
        const dep = cs0.filter((c) => c.dependsOn && !c.ownSave);
        const cs = cs0.filter((c) => !dep.includes(c));
        if (dep.length) deferred.push([whenNode(k, dep.map(P.effect)), dep[0].dependsOn]);
        if (!cs.length) continue;
        const own = cs.some((c) => c.ownSave) || !C.hasRoll;
        // un jet prévu plus tard qui suit l'échec du jet du sort (« It must then make a Wisdom saving throw at the start of your next turn ») : dans sa branche
        if (own && C.initRoll && cs.every((c) => c.nestWin)) nestInWin(whenNode(k, body(cs, C.roll)));
        else if (own) out.push(whenNode(k, body(cs, C.hasRoll ? C.roll : null)));
        else {
          const hostile = cs.filter((c) => M.HOSTILE.includes(c.verb) || (c.gate && c.gate !== 'default'));
          const rest = cs.filter((c) => !hostile.includes(c));
          if (hostile.length) nestInWin(whenNode(k, hostile.map(P.effect)));
          if (rest.length) out.push(whenNode(k, rest.map(P.effect)));
        }
      }
      // nouveau jet à chaque tour pour mettre fin à l'effet : dans la branche de réussite
      // se libérer par un test (« can use its action to make a Strength check… ») : dans la branche de réussite
      // le test (ou la branche) qui impose un état donné, n'importe où dans ce qui est déjà construit
      const imposer = (nodes, cond) => {
        for (const n of nodes) {
          if (n.t === 'test') {
            if (n.win.some((e) => e.t === 'effect' && e.verb === 'impose' && e.objects.includes(cond))) return n.win;
            const r2 = imposer(n.win, cond) || imposer(n.lose, cond);
            if (r2) return r2;
          } else if (n.children) {
            if (n.children.some((e) => e.t === 'effect' && e.verb === 'impose' && e.objects.includes(cond))) return n.children;
            const r2 = imposer(n.children, cond);
            if (r2) return r2;
          }
        }
        return null;
      };
      for (const [node, cond] of deferred) {
        const at = imposer(out, cond);
        if (at) at.push(node);
        else nestInWin(node);
      }
      for (const c of escapes) {
        const node = { t: 'when', on: 'escape', children: [{ t: 'test', roll: { kind: c.escape.kind || 'check', ability: c.escape.ability || 'str', attack: null, adv: [], dis: [] }, win: [], lose: [P.effect({ verb: 'end', objects: c.objects })] }] };
        const at = c.objects.length ? imposer(out, c.objects[0]) : null;
        if (at) at.push(node);
        else if (C.hasRoll) nestInWin(node);
        else out.push(node);
      }
      const rep = clauses.filter((c) => c.repeatSave);
      // compteurs (« after three failed saves… », « if it succeeds three times, the spell ends ») :
      // dans les branches du jet répété, derrière une condition « au bout de N fois »
      const counters = all.filter((c) => c.cond && c.cond.kind === 'times');
      // le jet répété a sa propre caractéristique quand le texte la donne (« It must then make a Constitution saving throw at the end of each of its turns »)
      const rr = (rep.concat(counters).find((c) => c.repRoll) || {}).repRoll;
      if ((rep.length || counters.length) && (C.hasRoll || rr)) {
        // mettre fin à « cet effet » (« this effect ends », « ending the spell on itself ») : aux états imposés, sinon au sort
        const objs = [...new Set(rep.flatMap((c) => c.objects))];
        const ifN = (cs) => ({ t: 'test', roll: { kind: 'if', pred: { kind: 'times', n: cs[0].cond.n, of: cs[0].cond.of }, ability: null, attack: null, adv: [], dis: [] }, win: inner(cs), lose: [] });
        const fails = counters.filter((c) => c.cond.of !== 'success');
        const succ = counters.filter((c) => c.cond.of === 'success');
        const win = fails.length ? [ifN(fails)] : [];
        const lose = succ.length ? [ifN(succ)] : objs.length ? [P.effect({ verb: 'end', objects: rep.some((c) => c.endsSpell) ? ['magic'] : objs })] : [];
        const node = { t: 'when', on: 'endEach', children: [{ t: 'test', roll: rr ? Object.assign({ attack: null, adv: [], dis: [] }, rr) : SC.clone(C.roll), win, lose }] };
        // à l'endroit où l'état est imposé (sous sa condition éventuelle), sinon après le jet du sort
        const at = objs.length ? imposer(out, objs[0]) : null;
        if (at) at.push(node);
        else nestInWin(node);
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
          filters: t.filters, except: t.except, maxSize: t.maxSize, maxHp: t.maxHp, spread: t.spread, scale: t.scale, area: a ? SC.clone(a) : null, abil: t.abil || null,
        };
      }
      nodes.push({ t: 'scope', bind, children: byTiming(inside) });
    }
    // ce qui vous revient quand le sort réussit (« and you regain hit points… ») : dans la branche de réussite
    const mainOf = (n) => (n && n.t === 'scope' ? (n.children || []).find((k) => k.t === 'test') : null);
    const winTest = mainOf(nodes[0]);
    const after = winTest ? selfClauses.filter((c) => c.afterWin) : [];
    if (after.length) winTest.win.push({ t: 'scope', bind: { kind: 'self' }, children: after.map(P.effect) });
    const selfRest = selfClauses.filter((c) => !after.includes(c));
    if (selfRest.length) nodes.push({ t: 'scope', bind: { kind: 'self' }, children: byTiming(selfRest) });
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

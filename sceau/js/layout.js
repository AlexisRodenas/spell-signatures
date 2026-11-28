/* Sceau — mise en page : sort (en-tête + programme) → scène (jetons + tracés).
 *
 *   POURTOUR  : une dent par niveau de sort (aucune = sort mineur)
 *   COURONNE  : midi incantation · 3 h composantes · 6 h portée · 9 h durée
 *   PROGRAMME : à l'intérieur, l'arbre de blocs du sort, dessiné récursivement.
 *     portée    = cercle dont le bord porte l'inscription « pour ces cibles »
 *     moment    = double cercle (anneau du temps) dont le bord dit « quand »
 *     condition = cercle coupé en deux : à gauche la réussite du lanceur
 *                 (cible qui rate / attaque qui touche), à droite son échec ;
 *                 le jet est dans le médaillon en haut
 *     suite     = cercle pointillé, ses blocs reliés par des flèches
 *     effet     = cellule : verbe à gauche, objet au centre, quantité en haut,
 *                 durée propre en bas, bénéficiaire ou plan d'origine à droite
 *
 * Chaque bloc est dessiné dans un disque ; ses enfants sont rangés dans des
 * disques disjoints à l'intérieur. Les inscriptions restent dans la bande du
 * bord. Rien ne peut donc se chevaucher, quelle que soit la profondeur.
 */
(function (root) {
  'use strict';
  const SC = root.SC;
  const LEX = SC.lex;
  const p = SC.P;

  const G = (SC.geom = {
    R_RIM: 470,
    TOOTH: 24,
    CROWN_IN: 380,
    CORE: 370,
  });
  G.CROWN_MID = (G.R_RIM + G.CROWN_IN) / 2;
  const CROWN_SECTORS = { casting: -90, components: 0, range: 90, duration: 180 };
  SC.layoutSectors = { crown: CROWN_SECTORS };

  // ---------- jetons ----------
  const tg = (id, extra) => Object.assign({ kind: 'g', id }, extra || {});
  const tn = (n, extra) => Object.assign({ kind: 'num', n }, extra || {});
  const td = (d, extra) => Object.assign({ kind: 'die', d }, extra || {});
  const tf = (a, b, extra) => Object.assign({ kind: 'frac', a, b }, extra || {});
  const W1 = (t) => Object.assign(t, { word: true });

  function aspectOf(t, mode) {
    if (t.kind === 'num') return SC.numAspect(t.n, mode);
    if (t.kind === 'frac') return mode === 'arabic' ? 0.32 * Math.max(String(t.a).length, String(t.b).length) + 0.2 : 0.5;
    if (t.kind === 'die') return SC.dieAspect(t.d);
    const it = LEX.get(t.id);
    return it ? it.aspect : 1;
  }
  function colorOf(id, theme) {
    const it = LEX.get(id);
    if (!it) return null;
    const c = it.color || (LEX.cats[it.cat] || {}).color;
    return c ? SC.tone(c, theme) : null;
  }
  const crTokens = (cr, R) => (cr ? [tg('cr', R), tg('upto', R), cr.b ? tf(cr.a, cr.b, R) : tn(cr.n, R)] : []);

  // ---------- flux le long d'un arc (glyphes droits, non tournés) ----------
  // o : { cx, cy, r, center, span, hMax, band }
  function arcFlow(items, o, scene, mode) {
    if (!items.length) return;
    const { r, center, span, hMax, band } = o;
    const cx = o.cx || 0;
    const cy = o.cy || 0;
    const sinc = Math.sin(SC.rad(center));
    const cosc = Math.cos(SC.rad(center));
    const dir = sinc > 0.7 || cosc < -0.7 ? -1 : 1;
    let h = hMax;
    let thetas = [];
    for (let iter = 0; iter < 10; iter++) {
      const ext = (t, th) => {
        const a = SC.rad(th);
        const w = h * aspectOf(t, mode);
        return w * Math.abs(Math.sin(a)) + h * Math.abs(Math.cos(a));
      };
      const gapOf = (t, i) => (i === 0 ? 0 : t.word ? h * 0.5 : h * 0.16);
      let L = 0;
      items.forEach((t, i) => { L += gapOf(t, i) + ext(t, thetas[i] != null ? thetas[i] : center); });
      const avail = r * SC.rad(span);
      let radialOk = true;
      items.forEach((t, i) => {
        const a = SC.rad(thetas[i] != null ? thetas[i] : center);
        const radial = h * aspectOf(t, mode) * Math.abs(Math.cos(a)) + h * Math.abs(Math.sin(a));
        if (radial > band) radialOk = false;
      });
      if (L > avail || !radialOk) { h *= Math.min(0.94, avail / L); continue; }
      const s = center - ((dir * (L / 2)) / r) * (180 / Math.PI);
      let cum = 0;
      thetas = items.map((t, i) => {
        cum += gapOf(t, i);
        const e = ext(t, thetas[i] != null ? thetas[i] : center);
        const th = s + ((dir * (cum + e / 2)) / r) * (180 / Math.PI);
        cum += e;
        return th;
      });
      if (iter >= 2) break;
    }
    if (thetas.length !== items.length) {
      const gaps = items.map((t, i) => (i === 0 ? 0 : t.word ? h * 0.5 : h * 0.16));
      const exts = items.map((t) => h * Math.max(1, aspectOf(t, mode)));
      const L = gaps.reduce((a, b) => a + b, 0) + exts.reduce((a, b) => a + b, 0);
      let cum = 0;
      thetas = items.map((t, i) => { cum += gaps[i]; const th = center + ((dir * (cum + exts[i] / 2 - L / 2)) / r) * (180 / Math.PI); cum += exts[i]; return th; });
    }
    const placed = items.map((t, i) => {
      const q = p.pt(cx, cy, r, thetas[i]);
      return Object.assign({}, t, { x: q[0], y: q[1], h, w: h * aspectOf(t, mode) });
    });
    const clash = (a, b) => Math.abs(a.x - b.x) * 2 < a.w + b.w + 1 && Math.abs(a.y - b.y) * 2 < a.h + b.h + 1;
    if (!o.retry || o.retry < 8) {
      for (let i = 1; i < placed.length; i++) {
        if (clash(placed[i - 1], placed[i])) return arcFlow(items, Object.assign({}, o, { hMax: h * 0.9, retry: (o.retry || 0) + 1 }), scene, mode);
      }
    }
    scene.tokens.push(...placed);
  }

  // ---------- flux horizontal dans un rectangle (avec retour à la ligne) ----------
  function rectFlow(items, rect, scene, mode, opt = {}) {
    if (!items.length) return;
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
        if (!items[k].brk && !items[k].word) continue;
        const cand = [items.slice(0, k), items.slice(k)];
        const hh = fit(cand);
        if (!best || hh > best.h) best = { lines: cand, h: hh };
      }
      if (best && best.h > h * 1.15) { lines = best.lines; h = best.h; }
    }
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

  // ---------- quantités ----------
  function qtyItems(q, ref) {
    if (!q) return [];
    const out = [];
    const R = { ref };
    if (q.times && (q.times > 1 || (q.scale && q.scale.times))) out.push(tn(q.times, R), tg('times', R));
    if (q.op === 'set') out.push(tg('set', R));
    if (q.op === 'minus') out.push(tg('minus', R));
    if (q.op === 'times') out.push(tg('times', R));
    if (q.op === 'upto') out.push(tg('upto', R));
    if (q.op === 'half') out.push(tg('halfOp', R));
    if (q.op === 'all') out.push(tg('infinite', R));
    if (q.dice) out.push(tn(q.dice.n, R), td(q.dice.d, R));
    if (q.n != null && q.op !== 'all' && !(q.op === 'half' && !q.dice && q.n == null)) {
      if (q.dice) out.push(tg('plus', R));
      out.push(tn(q.n, R));
    }
    if (q.bonus) out.push(tg('plus', R), tn(q.bonus, R));
    if (q.mod) { if (out.length) out.push(tg('plus', R)); out.push(tg('mod', R)); }
    if (q.lvl) out.push(tg('plus', R), tg('lvl', R));
    if (q.n2) out.push(W1(tg('dim', R)), tn(q.n2, R));
    if (q.unit && LEX.items[q.unit]) out.push(tg(q.unit, R));
    if (q.scale) {
      const s = q.scale;
      const first = out.length;
      out.push(tg(s.kind === 'char' ? 'upChar' : 'upSlot', Object.assign({ brk: true, word: true }, R)));
      if (s.dice) out.push(tn(s.dice.n, R), td(s.dice.d, R));
      if (s.n) out.push(tn(s.n, R));
      if (s.times) out.push(tn(s.times, R), tg('times', R));
      if (out.length === first + 1) out.pop();
    }
    return out;
  }
  SC.qtyItems = qtyItems;

  // ---------- inscription d'une portée ----------
  function bindItems(b, ref, theme) {
    const it = [];
    const R = { ref };
    if (b.kind === 'self') return [tg('self', R)];
    if (b.kind === 'summoned') return [tg('summon', R)];
    if (b.area) {
      const a = b.area;
      const RA = { ref: ref + '.area' };
      it.push(tg(a.origin === 'self' ? 'self' : a.origin === 'creature' ? 'creature' : 'point', RA));
      if (a.mobile) it.push(tg('follow', RA));
      it.push(tg(a.shape, RA), tn(a.size, RA));
      if (a.scale) it.push(tg('upSlot', RA), tn(a.scale, RA));
      if (a.size2) it.push(W1(tg(a.shape === 'wall' ? 'dimT' : 'dimW', RA)), tn(a.size2, RA));
      if (a.size3) it.push(W1(tg('dimH', RA)), tn(a.size3, RA));
    }
    const head = [];
    if (b.all) head.push(tg('crowd', R));
    else {
      if (b.upTo) head.push(tg('upto', R));
      if (b.count > 1 || b.upTo) head.push(tn(b.count, R));
    }
    if (!(b.all && b.who === 'creature')) head.push(tg(b.who, Object.assign({ color: colorOf(b.who, theme) }, R)));
    if (it.length) head[0].word = true;
    it.push(...head);
    let first = true;
    for (const f of b.filters || []) { it.push(tg(f, Object.assign({ word: first }, R))); first = false; }
    if (b.maxSize) it.push(W1(tg('upto', { ref: ref + '.size' })), tg('size' + b.maxSize, { ref: ref + '.size' }));
    if (b.maxHp) it.push(W1(tg('hp', { ref: ref + '.hp', color: colorOf('hp', theme) })), tg('upto', { ref: ref + '.hp' }), tn(b.maxHp, { ref: ref + '.hp' }));
    if (b.spread) it.push(W1(tg('spread', { ref: ref + '.spread' })), tn(b.spread, { ref: ref + '.spread' }));
    if (b.except && b.except.length) {
      it.push(W1(tg('except', { ref: ref + '.except' })));
      for (const k of b.except) it.push(tg(k, { ref: ref + '.except', color: colorOf(k, theme) }));
    }
    if (b.scale) it.push(W1(tg('upSlot', R)), tn(b.scale, R));
    return it;
  }
  const TIMING_GLYPHS = {
    startTurn: ['startTurn'], endTurn: ['endTurn'], startEach: ['startTurn', 'each'], endEach: ['endTurn', 'each'],
    enter: ['enter'], trigger: ['reaction'], action: ['action', 'each'], bonus: ['bonus', 'each'], hit: ['hit'], endSpell: ['endSpell'],
  };
  SC.timingGlyphs = TIMING_GLYPHS;
  const rollId = (r) => (r.kind === 'save' ? 'save' + (r.ability ? ':' + r.ability : '') : r.kind === 'check' ? 'check' + (r.ability ? ':' + r.ability : '') : r.kind === 'attack' ? 'attack' + (r.attack ? ':' + r.attack : '') : 'noroll');
  SC.rollId = rollId;
  const branchGlyph = (r, win) => (r.kind === 'attack' ? (win ? 'hit' : 'miss') : win ? 'fail' : 'success');
  SC.branchGlyph = branchGlyph;

  // ---------- rangement de disques dans un disque ----------
  const PACK = {
    3: { d: 0.536, rho: 0.44, ring: [-90, 30, 150] },
    4: { d: 0.586, rho: 0.39, ring: [-135, -45, 45, 135] },
    5: { d: 0.63, rho: 0.35, ring: [-90, -18, 54, 126, 198] },
    6: { d: 0.667, rho: 0.315, ring: [-90, -30, 30, 90, 150, 210] },
  };
  function packing(n) {
    if (PACK[n]) return PACK[n].ring.map((a) => { const q = p.pt(0, 0, PACK[n].d, a); return { x: q[0], y: q[1], rho: PACK[n].rho }; });
    const k = n - 1;
    const s = Math.sin(Math.PI / k);
    const rho = Math.min(1 / 3, s / (1 + s)) * 0.955;
    const d = 1 - rho / 0.955;
    const out = [{ x: 0, y: 0, rho }];
    for (let i = 0; i < k; i++) { const q = p.pt(0, 0, d, -90 + (360 * i) / k); out.push({ x: q[0], y: q[1], rho }); }
    return out;
  }
  SC.packing = packing;
  // disques des enfants : un seul → tout ; deux → partagés selon leur richesse
  function kidDisks(kids, disk) {
    const n = kids.length;
    if (!n) return [];
    if (n === 1) return [{ cx: disk.cx, cy: disk.cy, r: disk.r * 0.97 }];
    if (n === 2) {
      const w1 = Math.sqrt(SC.prog.weight(kids[0]));
      const w2 = Math.sqrt(SC.prog.weight(kids[1]));
      const f = Math.max(0.25, Math.min(0.75, w1 / (w1 + w2)));
      const R = disk.r;
      const r1 = R * f * 0.97;
      const r2 = R * (1 - f) * 0.97;
      return [{ cx: disk.cx - R + R * f, cy: disk.cy, r: r1 }, { cx: disk.cx + R - R * (1 - f), cy: disk.cy, r: r2 }];
    }
    // un bloc nettement plus riche que les autres : grand disque à gauche,
    // les petits disposés en arc sur sa droite
    const ws = kids.map((k) => SC.prog.weight(k));
    const bi = ws.indexOf(Math.max(...ws));
    const rest = ws.reduce((s, w) => s + w, 0) - ws[bi];
    if (ws[bi] > 1.6 * rest / (n - 1) && ws[bi] >= 2.5) {
      const R = disk.r;
      const others = kids.map((k, i) => i).filter((i) => i !== bi);
      for (let fb = Math.max(0.5, Math.min(0.78, Math.sqrt(ws[bi]) / (Math.sqrt(ws[bi]) + Math.sqrt(rest)) + 0.12)); fb >= 0.45; fb -= 0.03) {
        const rb = R * fb;
        const bx = -R + rb + R * 0.01;
        for (let rs = (R - rb) * 0.96; rs > R * 0.08; rs *= 0.94) {
          const D = rb + rs + R * 0.02;
          const step = 2 * Math.asin(Math.min(1, (rs + R * 0.015) / D));
          const k = others.length;
          const ok = [];
          for (let j = 0; j < k; j++) {
            const th = (j - (k - 1) / 2) * step;
            const x = bx + D * Math.cos(th);
            const y = D * Math.sin(th);
            if (Math.hypot(x, y) + rs > R * 0.985) break;
            ok.push([x, y]);
          }
          if (ok.length === k) {
            const out = new Array(n);
            out[bi] = { cx: disk.cx + bx, cy: disk.cy, r: rb };
            others.forEach((i, j) => { out[i] = { cx: disk.cx + ok[j][0], cy: disk.cy + ok[j][1], r: rs }; });
            // ne retenir que si les petits restent lisibles par rapport au rangement égal
            const eq = packing(n)[0].rho * R;
            if (rs >= eq * 0.6) return out;
            break;
          }
        }
      }
    }
    return packing(n).map((c) => ({ cx: disk.cx + c.x * disk.r, cy: disk.cy + c.y * disk.r, r: c.rho * disk.r }));
  }

  // ---------- feuille : un effet ----------
  function lowItems(c, ref) {
    const low = [];
    if (c.dur) {
      if (c.dur.n !== 1) low.push(tn(c.dur.n, { ref: ref + '.dur' }));
      low.push(tg(c.dur.unit, { ref: ref + '.dur' }));
    }
    return low;
  }
  function layoutLeaf(c, ref, disk, scene, theme, mode) {
    const { cx, cy } = disk;
    const rho = disk.r;
    scene.shapes.push({ type: 'circle', cx, cy, r: rho, stroke: theme.ink, width: Math.max(1.2, Math.min(2.2, rho / 60)), ref, cell: true });
    const rect = (x0, y0, x1, y1) => ({ x: cx + x0 * rho, y: cy + y0 * rho, w: (x1 - x0) * rho, h: (y1 - y0) * rho });
    const objs = c.objects || [];
    // sans objet, le verbe prend le centre
    if (objs.length) rectFlow([tg(c.verb, { ref: ref + '.verb' })], rect(-0.9, -0.21, -0.5, 0.21), scene, mode);
    else rectFlow([tg(c.verb, { ref: ref + '.verb' })], rect(-0.43, -0.43, 0.43, 0.43), scene, mode);
    if (objs.length) {
      const per = objs.length <= 2 ? objs.length : objs.length <= 4 ? 2 : 3;
      const rows = [];
      for (let k = 0; k < objs.length; k += per) rows.push(objs.slice(k, k + per));
      const box = rect(-0.43, -0.43, 0.43, 0.43);
      const rh = box.h / rows.length;
      rows.forEach((row, ri) => {
        const items = [];
        row.forEach((o, oi) => {
          if (oi && c.op === 'or') items.push(tg('or', { ref: ref + '.obj' }));
          items.push(tg(o, { ref: ref + '.obj', color: colorOf(o, theme) }));
        });
        rectFlow(items, { x: box.x, y: box.y + ri * rh, w: box.w, h: rh * (rows.length > 1 ? 0.92 : 1) }, scene, mode, { gap: 0.12 });
      });
    }
    let top = qtyItems(c.qty, ref + '.qty');
    if (c.entity) {
      const e = c.entity;
      const RE = { ref: ref + '.entity' };
      const head = [];
      if (e.count && e.count > 1) head.push(tn(e.count, RE), tg('times', RE));
      head.push(...crTokens(e.cr, RE).map((t, k) => (k === 0 && head.length ? W1(t) : t)));
      if (e.size) head.push(W1(tg('size' + e.size, RE)));
      top = head.concat(top);
    }
    rectFlow(top, rect(-0.46, -0.87, 0.46, -0.5), scene, mode);
    rectFlow(lowItems(c, ref), rect(-0.46, 0.5, 0.46, 0.87), scene, mode);
    const rcp = { self: 'self', against: 'against', crowd: 'crowd' }[c.recipient];
    const right = rcp ? tg(rcp, { ref: ref + '.recipient' }) : c.entity && c.entity.plane ? tg(c.entity.plane, { ref: ref + '.plane', color: colorOf(c.entity.plane, theme) }) : null;
    if (right) rectFlow([right], rect(0.5, -0.21, 0.9, 0.21), scene, mode);
  }

  // ---------- feuille : fiche d'une entité invoquée ----------
  function layoutCard(c, ref, disk, scene, theme, mode) {
    const { cx, cy } = disk;
    const rho = disk.r;
    const e = c.entity;
    scene.shapes.push({ type: 'circle', cx, cy, r: rho, stroke: theme.ink, width: 2.6, ref, cell: true });
    scene.shapes.push({ type: 'circle', cx, cy, r: rho - Math.max(4, rho * 0.03), stroke: theme.ink, width: 1, ref, cell: true });
    const col = (id) => ({ color: colorOf(id, theme) });
    const rows = [];
    const ident = [tg(c.verb, { ref: ref + '.verb' })];
    for (const o of c.objects) ident.push(W1(tg(o, Object.assign({ ref: ref + '.obj' }, col(o)))));
    if (e.size) ident.push(W1(tg('size' + e.size, { ref: ref + '.ent.size' })));
    if (e.plane) ident.push(W1(tg(e.plane, Object.assign({ ref: ref + '.plane' }, col(e.plane)))));
    rows.push({ items: ident, w: 1.6 });
    const def = [];
    if (e.ac) {
      const R1 = { ref: ref + '.ent.ac' };
      def.push(tg('ac', Object.assign({}, R1, col('ac'))), tn(e.ac.n, R1));
      if (e.ac.lvl) def.push(tg('plus', R1), tg('lvl', R1));
    }
    if (e.hp) {
      const R2 = { ref: ref + '.ent.hp' };
      def.push(W1(tg('hp', Object.assign({}, R2, col('hp')))), tn(e.hp.n, R2));
      if (e.hp.per) def.push(W1(tg('upSlot', R2)), tn(e.hp.per, R2));
    }
    if (def.length) { def[0].word = false; rows.push({ items: def, w: 1 }); }
    const mv = [];
    const SP = { walk: 'speed', fly: 'fly', swim: 'swim', climb: 'climb', burrow: 'burrow' };
    for (const k of Object.keys(SP)) if (e.speed && e.speed[k]) mv.push(W1(tg(SP[k], Object.assign({ ref: ref + '.ent.speed' }, col(SP[k])))), tn(e.speed[k], { ref: ref + '.ent.speed' }));
    if (e.senses && e.senses.darkvision) mv.push(W1(tg('darkvision', Object.assign({ ref: ref + '.ent.speed' }, col('darkvision')))), tn(e.senses.darkvision, { ref: ref + '.ent.speed' }));
    if (e.senses && e.senses.telepathy) mv.push(W1(tg('telepathy', Object.assign({ ref: ref + '.ent.speed' }, col('telepathy')))), tn(e.senses.telepathy, { ref: ref + '.ent.speed' }));
    if (mv.length) { mv[0].word = false; rows.push({ items: mv, w: 1 }); }
    const at = [];
    (e.attacks || []).forEach((a, k) => {
      const RA = { ref: ref + '.ent.attack' };
      if (k) at.push(W1(tg('sep', RA)));
      if (e.multi === 'half') at.push(tg('halfOp', RA), tg('lvl', RA), tg('times', RA));
      else if (e.multi > 1) at.push(tn(e.multi, RA), tg('times', RA));
      at.push(tg('attack:' + a.kind, RA));
      if (a.range && a.range > 5) at.push(tn(a.range, RA));
      if (a.dice) at.push(W1(tn(a.dice.n, RA)), td(a.dice.d, RA));
      if (a.bonus) at.push(tg('plus', RA), tn(a.bonus, RA));
      if (a.lvl) at.push(tg('plus', RA), tg('lvl', RA));
      at.push(tg(a.type, Object.assign({}, RA, col(a.type))));
      if (a.plus && a.plus.dice) at.push(W1(tg('plus', RA)), tn(a.plus.dice.n, RA), td(a.plus.dice.d, RA), tg(a.plus.type, Object.assign({}, RA, col(a.plus.type))));
    });
    if (at.length) rows.push({ items: at, w: 1 });
    const df = [];
    if (e.resist && e.resist.length) { df.push(tg('resist', { ref: ref + '.ent.resist' })); for (const x of e.resist) df.push(tg(x, Object.assign({ ref: ref + '.ent.resist' }, col(x)))); }
    const imm = (e.immune || []).concat(e.condImmune || []);
    if (imm.length) { df.push(W1(tg('immune', { ref: ref + '.ent.resist' }))); for (const x of imm) df.push(tg(x, Object.assign({ ref: ref + '.ent.resist' }, col(x)))); }
    if (df.length) { df[0].word = false; rows.push({ items: df, w: 1 }); }
    const tr = [];
    (e.traits || []).forEach((t, k) => {
      const RT = { ref: ref + '.ent.traits' };
      tr.push(Object.assign(tg(t.verb, RT), { word: k > 0 }));
      for (const o of t.objects || []) tr.push(tg(o, Object.assign({}, RT, col(o))));
      tr.push(...qtyItems(t.qty, ref + '.ent.traits').map((x) => Object.assign(x, { brk: false, word: false })));
    });
    if (tr.length) rows.push({ items: tr, w: 1 });
    const top = -0.9;
    const gap = 0.05;
    const totalW = rows.reduce((s, r) => s + r.w, 0);
    const avail = 1.8 - gap * (rows.length - 1);
    let y = top;
    rows.forEach((r) => {
      const hgt = (avail * r.w) / totalW;
      const ext = Math.max(Math.abs(y), Math.abs(y + hgt));
      const half = Math.sqrt(Math.max(0.05, 1 - ext * ext)) * 0.94;
      rectFlow(r.items, { x: cx - half * rho, y: cy + y * rho, w: 2 * half * rho, h: hgt * rho }, scene, mode, { gap: 0.12 });
      y += hgt + gap;
    });
  }

  // ---------- bloc conteneur ----------
  function layoutContainer(n, ref, disk, scene, theme, mode) {
    const { cx, cy, r } = disk;
    const ink = theme.ink;
    const band = Math.min(60, r * 0.15);
    // bord : style propre au type de bloc
    if (n.t === 'scope') scene.shapes.push({ type: 'circle', cx, cy, r, stroke: ink, width: 2.4, ref, cell: true });
    if (n.t === 'when') {
      scene.shapes.push({ type: 'circle', cx, cy, r, stroke: ink, width: 1.6, ref, cell: true });
      scene.shapes.push({ type: 'circle', cx, cy, r: r - Math.max(3, band * 0.12), stroke: ink, width: 1, ref, cell: true });
      const hp = p.pt(cx, cy, r, 210);
      scene.shapes.push({ type: 'path', d: p.head(hp[0], hp[1], 300, Math.max(8, band * 0.35), 30), stroke: ink, width: 2, ref });
    }
    if (n.t === 'seq') scene.shapes.push({ type: 'circle', cx, cy, r, stroke: ink, width: 1.4, dash: '3 6', ref, cell: true });
    // inscription sur le bord (en haut)
    let items = [];
    if (n.t === 'scope') items = bindItems(n.bind, ref + '.bind', theme);
    if (n.t === 'when') items = (TIMING_GLYPHS[n.on] || ['special']).map((id) => tg(id, { ref: ref + '.on' }));
    if (n.t === 'seq') items = [tg('move', { ref })];
    const span = Math.min(230, (Math.max(1, items.length) * band * 1.4) / (r - band / 2) * (180 / Math.PI) + 10);
    arcFlow(items, { cx, cy, r: r - band / 2 - 1, center: -90, span, hMax: band * 0.78, band: band * 0.92 }, scene, mode);
    // enfants dans le disque intérieur
    const inner = { cx, cy, r: r - band - Math.max(2, r * 0.02) };
    const kids = n.children || [];
    const disks = kidDisks(kids, inner);
    kids.forEach((k, i) => layoutNode(k, ref + '.' + i, disks[i], scene, theme, mode));
    if (n.t === 'seq') {
      for (let i = 1; i < disks.length; i++) {
        const a = disks[i - 1];
        const b = disks[i];
        const dx = b.cx - a.cx;
        const dy = b.cy - a.cy;
        const d = Math.hypot(dx, dy);
        if (d - a.r - b.r < 8) continue;
        const ux = dx / d;
        const uy = dy / d;
        const x1 = a.cx + ux * (a.r + 2);
        const y1 = a.cy + uy * (a.r + 2);
        const x2 = b.cx - ux * (b.r + 2);
        const y2 = b.cy - uy * (b.r + 2);
        scene.shapes.push({ type: 'path', d: p.line(x1, y1, x2, y2) + p.head(x2, y2, (Math.atan2(uy, ux) * 180) / Math.PI, 8), stroke: ink, width: 1.6, ref });
      }
    }
  }

  // ---------- condition : cercle coupé en deux ----------
  // Sur le bord, en haut : [marque de réussite du lanceur] [jet] [marque d'échec].
  // Dessous, le disque est coupé : à gauche ce qui arrive si la cible rate (ou si
  // l'attaque touche), à droite l'autre issue. Une branche vide est petite.
  function layoutTest(n, ref, disk, scene, theme, mode) {
    const { cx, cy, r } = disk;
    const ink = theme.ink;
    const roll = n.roll || {};
    const band = Math.min(60, r * 0.18);
    scene.shapes.push({ type: 'circle', cx, cy, r, stroke: ink, width: 2, ref, cell: true });
    const it = [
      tg(branchGlyph(roll, true), { ref: ref + '.win' }),
      W1(tg(rollId(roll), { ref: ref + '.roll' })),
    ];
    for (const [list, verb] of [[roll.adv, 'advantage'], [roll.dis, 'disadvantage']]) {
      if (!list || !list.length) continue;
      it.push(tg(verb, { ref: ref + '.roll' }));
      for (const k of list) it.push(tg(k, { ref: ref + '.roll', color: colorOf(k, theme) }));
    }
    const winKids = n.win || [];
    const loseKids = n.lose || [];
    // une seule issue a un effet : pas de coupure, l'anneau ne garde que sa marque
    const single = !winKids.length || !loseKids.length;
    if (!single) it.push(W1(tg(branchGlyph(roll, false), { ref: ref + '.lose' })));
    else if (!winKids.length) it[0] = tg(branchGlyph(roll, false), { ref: ref + '.lose' });
    const span = Math.min(200, (it.length * band * 1.5) / (r - band / 2) * (180 / Math.PI) + 12);
    arcFlow(it, { cx, cy, r: r - band / 2 - 1, center: -90, span, hMax: band * 0.8, band: band * 0.92 }, scene, mode);
    const ri = r - band - Math.max(2, r * 0.02);
    if (single) {
      const kids = winKids.length ? winKids : loseKids;
      const pre = winKids.length ? '.w' : '.l';
      const disks = kidDisks(kids, { cx, cy, r: ri });
      kids.forEach((k, i) => layoutNode(k, ref + pre + i, disks[i], scene, theme, mode));
      return;
    }
    // les deux moitiés, proportionnées à leur contenu
    const wOf = (kids) => (kids.length ? Math.sqrt(kids.reduce((s, k) => s + SC.prog.weight(k), 0)) : 0.3);
    const w1 = wOf(n.win || []);
    const w2 = wOf(n.lose || []);
    const f = Math.max(0.2, Math.min(0.8, w1 / (w1 + w2)));
    const r1 = ri * f;
    const r2 = ri * (1 - f);
    const xt = cx - ri + 2 * r1; // point de contact des deux moitiés
    const yl = Math.sqrt(Math.max(0, r * r - (xt - cx) ** 2));
    scene.shapes.push({ type: 'path', d: p.line(xt, cy - yl + band * 0.95, xt, cy + yl), stroke: ink, width: 1.3, ref });
    const halves = [
      ['win', '.w', { cx: cx - ri + r1, cy, r: r1 * 0.96 }],
      ['lose', '.l', { cx: cx + ri - r2, cy, r: r2 * 0.96 }],
    ];
    for (const [key, pre, half] of halves) {
      const kids = n[key] || [];
      const disks = kidDisks(kids, half);
      kids.forEach((k, i) => layoutNode(k, ref + pre + i, disks[i], scene, theme, mode));
    }
  }

  function layoutNode(n, ref, disk, scene, theme, mode) {
    if (!n || !disk || disk.r < 6) return;
    if (n.t === 'effect') {
      if (n.entity && SC.entities.hasStats(n.entity)) return layoutCard(n, ref, disk, scene, theme, mode);
      return layoutLeaf(n, ref, disk, scene, theme, mode);
    }
    if (n.t === 'test') return layoutTest(n, ref, disk, scene, theme, mode);
    if (n.t === 'all') {
      const disks = kidDisks(n.children || [], disk);
      return (n.children || []).forEach((k, i) => layoutNode(k, ref + '.' + i, disks[i], scene, theme, mode));
    }
    return layoutContainer(n, ref, disk, scene, theme, mode);
  }

  // ============================================================ LAYOUT
  SC.layout = function layout(sp0, opt = {}) {
    const sp = SC.prog.ensure(sp0);
    const theme = opt.theme || SC.themes.light;
    const mode = opt.numerals || 'cistercian';
    const ink = theme.ink;
    const scene = { tokens: [], shapes: [], theme, mode };
    const S = scene.shapes;

    // ---- structure ----
    S.push({ type: 'circle', cx: 0, cy: 0, r: G.R_RIM, fill: theme.paper2, stroke: ink, width: 4, ref: 'crown.level' });
    if (sp.level > 0) {
      const n = sp.level;
      const half = Math.min(7, 150 / n);
      for (let i = 0; i < n; i++) {
        const a = -90 + (360 * i) / n;
        const t = p.pt(0, 0, G.R_RIM + G.TOOTH, a);
        const b1 = p.pt(0, 0, G.R_RIM - 1, a - half);
        const b2 = p.pt(0, 0, G.R_RIM - 1, a + half);
        S.push({ type: 'path', d: p.poly([t, b1, b2]), fill: ink, stroke: ink, width: 1.5, ref: 'crown.level' });
      }
    } else {
      S.push({ type: 'circle', cx: 0, cy: 0, r: G.R_RIM + 9, stroke: ink, width: 1.2, dash: '2 7', ref: 'crown.level' });
    }
    S.push({ type: 'circle', cx: 0, cy: 0, r: G.CROWN_IN, stroke: ink, width: 1.6 });
    const tick = (a, r0, r1) => {
      const u = p.pt(0, 0, r0, a);
      const v = p.pt(0, 0, r1, a);
      S.push({ type: 'path', d: p.line(u[0], u[1], v[0], v[1]), stroke: theme.faint, width: 1.4 });
    };
    for (const a of [-45, 45, 135, 225]) tick(a, G.CROWN_IN + 6, G.R_RIM - 6);

    // ---- COURONNE ----
    const crown = { r: G.CROWN_MID, span: 82, hMax: 60, band: G.R_RIM - G.CROWN_IN - 16 };
    {
      const it = [];
      const R = { ref: 'crown.casting' };
      const cs = sp.casting;
      if (cs.unit === 'special') it.push(tg('special', R));
      else {
        if (cs.n !== 1) it.push(tn(cs.n, R));
        it.push(tg(cs.unit, R));
        if (cs.unit === 'reaction' && cs.trigger && SC.model.TRIGGERS[cs.trigger]) it.push(tg(SC.model.TRIGGERS[cs.trigger], R));
      }
      if (cs.ritual) it.push(W1(tg('ritual', { ref: 'crown.ritual' })));
      if (sp.upcast) it.push(W1(tg('upSlot', { ref: 'crown.upcast' })), tg('special', { ref: 'crown.upcast' }));
      arcFlow(it, Object.assign({ center: CROWN_SECTORS.casting }, crown), scene, mode);
    }
    {
      const cp = sp.components;
      const RC = { ref: 'crown.components' };
      const it = [];
      if (cp.v) it.push(tg('V', RC));
      if (cp.s) it.push(tg('S', RC));
      if (cp.m) {
        it.push(tg(cp.consumed ? 'Mc' : 'M', RC));
        if (cp.cost) it.push(tn(cp.cost, RC), tg('gp', RC));
      }
      arcFlow(it, Object.assign({ center: CROWN_SECTORS.components }, crown), scene, mode);
    }
    {
      const R = { ref: 'crown.range' };
      const rg = sp.range;
      const it = [];
      if (rg.kind === 'self') it.push(tg('self', R));
      else if (rg.kind === 'touch') it.push(tg('touch', R));
      else if (rg.kind === 'ft') it.push(tg('distance', R), tn(rg.n, R));
      else if (rg.kind === 'mile') it.push(tg('distance', R), tn(rg.n, R), tg('mile', R));
      else if (rg.kind === 'sight') it.push(tg('distance', R), tg('eye', R));
      else if (rg.kind === 'unlimited') it.push(tg('distance', R), tg('infinite', R));
      else it.push(tg('special', R));
      arcFlow(it, Object.assign({ center: CROWN_SECTORS.range }, crown), scene, mode);
    }
    {
      const R = { ref: 'crown.duration' };
      const du = sp.duration;
      const it = [];
      if (du.concentration) it.push(tg('concentration', { ref: 'crown.duration.conc' }));
      if (du.kind === 'instant') it.push(tg('instant', R));
      else if (du.kind === 'dispelled') it.push(tg('infinite', R));
      else if (du.kind === 'dispelled_trigger') it.push(tg('infinite', R), tg('reaction', R));
      else if (du.kind === 'special') it.push(tg('special', R));
      else {
        if (du.n !== 1) it.push(tn(du.n, R));
        it.push(tg(du.kind, R));
      }
      arcFlow(it, Object.assign({ center: CROWN_SECTORS.duration }, crown), scene, mode);
    }

    // ---- PROGRAMME ----
    layoutNode(sp.program, 'p', { cx: 0, cy: 0, r: G.CORE }, scene, theme, mode);

    for (const t of scene.tokens) if (!t.color) t.color = ink;
    return scene;
  };

  // ---------- contrôle des chevauchements ----------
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
    return out;
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC.layout;
})(typeof window !== 'undefined' ? window : globalThis);

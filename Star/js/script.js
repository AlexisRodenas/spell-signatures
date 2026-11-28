/* Star — écriture phonétique (portage de ../phonetic_glyphs.py, MODÈLE 3
 * « D20 sur arête »).
 *
 * Un nom (être, chose, plan, état) n'a pas de pictogramme : il est ÉCRIT, en
 * latin, avec les glyphes phonétiques du spell signature V6.
 *   - un glyphe porte une syllabe : une consonne et une voyelle (CV), ou une
 *     voyelle puis une consonne (VC, marquée d'un petit cercle au centre), ou un son seul ;
 *   - le dessin est un d20 posé sur une arête, vu de face (projection
 *     orthographique exacte de ../d20_geometry.py) : un hexagone à base plate
 *     et ses arêtes intérieures ;
 *   - la VOYELLE = les arêtes du contour (6 arêtes, tracées d'un seul tenant) ;
 *   - la CONSONNE = les traits intérieurs (5 traits : le trait central et
 *     quatre chevrons).
 * Les sommets, les traits et les masques (quels traits pour quel son) sont
 * ceux du V6 (MODEL_PATHS / MODEL_MASKS « model3 »).
 *
 * Les glyphes d'un mot sont groupés en un bloc (comme une syllabe coréenne ou un
 * bloc maya) : lecture de gauche à droite, puis de haut en bas.
 */
(function (root) {
  'use strict';
  const SC = root.SC;
  const p = SC.P;
  const r2 = SC.r2;

  const CONS = ['p', 'b', 't', 'd', 'k', 'kw', 'ɡ', 'f', 'v', 's', 'z', 'h', 'ʃ', 'ʒ', 'm', 'n', 'ɲ', 'ŋ', 'l', 'ʁ', 'j', 'w', 'ɥ'];
  const VOW = ['i', 'e', 'ɛ', 'a', 'y', 'ø', 'œ', 'ə', 'u', 'o', 'ɔ', 'ae', 'oe', 'au', 'eu', 'ei', 'ui', 'ɛ̃', 'ɑ̃', 'ɔ̃', 'œ̃', 'ɑ'];
  const isV = (x) => VOW.includes(x);

  // combinaisons de k positions parmi n (ordre d'itertools.combinations)
  function combos(n, k) {
    const out = [];
    const rec = (start, left, acc) => {
      if (!left) { out.push(acc.reduce((m, i) => m | (1 << i), 0)); return; }
      for (let i = start; i < n; i++) rec(i + 1, left - 1, acc.concat([i]));
    };
    rec(0, k, []);
    return out;
  }
  // _segment_masks du V6 : 1 trait, puis 2, … (consonnes)
  function segmentMasks(count, n) {
    let out = [];
    for (let k = 1; k <= n; k++) out = out.concat(combos(n, k));
    return out.slice(0, count);
  }
  // _outer_loop_vowel_masks du V6 : des arêtes voisines d'un seul tenant, de la
  // plus longue course à la plus courte, puis le contour complet (voyelles)
  function loopMasks(count, n) {
    const starts = [];
    for (let s0 = 0; s0 < Math.max(1, Math.floor(n / 2)); s0++) starts.push((s0 + 1) % n, (s0 + 1 + Math.floor(n / 2)) % n);
    const full = (1 << n) - 1;
    const out = [];
    for (let run = n - 1; run >= 1; run--) {
      for (const st of starts) {
        let m = 0;
        for (let o = 0; o < run; o++) m |= 1 << ((st + o) % n);
        if (m !== full && !out.includes(m)) out.push(m);
      }
    }
    out.push(full);
    return out.slice(0, count);
  }
  // le d20 posé sur une arête : sommets projetés (unités de R ; y vers le bas)
  const K3 = 2 / (1 + Math.sqrt(5)); // 1/φ
  const PTS = { A: [-K3, 1], B: [-K3, -1], C: [K3, 1], D: [K3, -1], G: [-1, 0], H: [1, 0], K: [0, K3], L: [0, -K3] };
  const VOW_PATHS = ['BD', 'DH', 'HC', 'CA', 'AG', 'GB']; // le contour
  const CONS_PATHS = ['LK', 'BLH', 'DLG', 'GKC', 'HKA']; // l'intérieur
  const CM = {};
  segmentMasks(CONS.length, CONS_PATHS.length).forEach((m, i) => (CM[CONS[i]] = m));
  const VM = {};
  loopMasks(VOW.length, VOW_PATHS.length).forEach((m, i) => (VM[VOW[i]] = m));

  // lecture régulière du latin du système (latin_word_to_phonemes du V6)
  function latinPhones(word) {
    const v = String(word || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z]/g, '');
    const out = [];
    let i = 0;
    while (i < v.length) {
      const c2 = v.slice(i, i + 2);
      const c = v[i];
      if (c2 === 'qu') { out.push('kw'); i += 2; }
      else if (['ae', 'oe', 'au', 'eu', 'ei', 'ui'].includes(c2)) { out.push(c2); i += 2; }
      else if (c2 === 'ph') { out.push('f'); i += 2; }
      else if (c2 === 'th') { out.push('t'); i += 2; }
      else if (c2 === 'ch') { out.push('k'); i += 2; }
      else if (c2 === 'rh') { out.push('ʁ'); i += 2; }
      else if (c === 'x') { out.push('k', 's'); i += 1; }
      else if (c === 'c' || c === 'q') { out.push('k'); i += 1; }
      else if (c === 'g') { out.push('ɡ'); i += 1; }
      else if (c === 'r') { out.push('ʁ'); i += 1; }
      else if (c === 'y') { out.push('i'); i += 1; }
      else if (c === 'v') { out.push('w'); i += 1; }
      else if ('aeiou'.includes(c)) { out.push(c); i += 1; }
      else if ('pbtdkfszmnljwh'.includes(c)) { out.push(c); i += 1; }
      else i += 1;
    }
    return out;
  }
  // regroupe les sons voisins C+V ou V+C (group_phonemes du V6)
  function group(ph) {
    const out = [];
    let i = 0;
    while (i < ph.length) {
      if (i + 1 < ph.length && isV(ph[i]) !== isV(ph[i + 1])) { out.push([ph[i], ph[i + 1]]); i += 2; }
      else { out.push([ph[i]]); i += 1; }
    }
    return out.map((u) => ({
      ph: u,
      c: u.find((x) => !isV(x)) || null,
      v: u.find(isV) || null,
      vc: u.length === 2 && isV(u[0]),
    }));
  }
  const units = (latin) => group(latinPhones(latin));

  // ---------- dessin ----------
  // un glyphe de rayon R centré en (cx, cy) ; renvoie un tracé
  const pathOf = (names, cx, cy, R) => names.split('').map((nm, i) => `${i ? 'L' : 'M'}${r2(cx + PTS[nm][0] * R)} ${r2(cy + PTS[nm][1] * R)}`).join('');
  function unitPath(u, cx, cy, R) {
    let d = '';
    if (u.v) VOW_PATHS.forEach((q, i) => { if (VM[u.v] & (1 << i)) d += pathOf(q, cx, cy, R); });
    if (u.c) CONS_PATHS.forEach((q, i) => { if (CM[u.c] & (1 << i)) d += pathOf(q, cx, cy, R); });
    // voyelle puis consonne (VC) : un petit cercle au centre du d20 (il ne prend
    // pas de place au-dessus du glyphe, comme le faisait l'ancien chevron)
    if (u.vc) d += p.circle(r2(cx), r2(cy), r2(VC_R * R));
    return d;
  }
  // cellule d'un glyphe (en unités de R) : le d20 tient dans un carré 2R × 2R
  // (la marque VC est au centre : plus de place à garder au-dessus)
  const CELL_W = 2, GAP_X = 0.42, GAP_Y = 0.24;
  const VC_R = 0.24; // rayon du cercle VC (le trait central le traverse ; les autres traits passent à plus de 0,5 R)
  function arrange(n) {
    if (n <= 2) return [n];
    if (n <= 4) return [2, n - 2];
    if (n <= 6) return [3, n - 3];
    const rows = [];
    for (let k = n; k > 0; k -= 3) rows.push(Math.min(3, k));
    return rows;
  }
  // dimensions du bloc pour R = 1 : lignes (nombre de glyphes)
  function blockDims(us) {
    const counts = arrange(us.length);
    const rows = counts.map((nr) => ({ n: nr, h: 2 }));
    const cols = Math.max(...counts);
    return { rows, w: cols * CELL_W + (cols - 1) * GAP_X, h: rows.reduce((s, r) => s + r.h, 0) + (rows.length - 1) * GAP_Y };
  }
  // tracé du bloc, centré en (cx, cy), à l'échelle R
  function blockPath(us, cx, cy, R) {
    const bd = blockDims(us);
    let d = '';
    let k = 0;
    let y = cy - (bd.h * R) / 2;
    for (const row of bd.rows) {
      const rw = row.n * CELL_W + (row.n - 1) * GAP_X;
      let x = cx - (rw * R) / 2 + (CELL_W * R) / 2;
      const yc = y + R;
      for (let i = 0; i < row.n; i++, k++) {
        d += unitPath(us[k], x, yc, R);
        x += (CELL_W + GAP_X) * R;
      }
      y += (row.h + GAP_Y) * R;
    }
    return d;
  }

  // ---------- cadres (non utilisés : le nom suffit) ----------
  // Essai de la v4 : la forme du cadre disait la catégorie du nom
  //   être = arche (haut arrondi) · chose = carré · plan = double cadre arrondi · état = octogone.
  // L'utilisateur a préféré le nom seul ; word(latin, kind) dessine encore un
  // cadre si on lui passe une catégorie.
  const FRAMES = {
    being: { pad: [11, 6, 6, 6] },
    thing: { pad: [6, 6, 6, 6] },
    plane: { pad: [12, 12, 12, 12] },
    cond: { pad: [8, 8, 8, 8] },
  };
  const FW = 4; // marge entre le cadre et le bord de la boîte
  function framePaths(kind, W, H, dashed) {
    const x0 = -W / 2 + FW, x1 = W / 2 - FW, y0 = -H / 2 + FW, y1 = H / 2 - FW;
    const out = [];
    const t = dashed ? 'd' : 's';
    if (kind === 'being') {
      const rr = Math.min((x1 - x0) / 2, (y1 - y0) * 0.42);
      out.push({ t, sw: 0.75, d: `M${r2(x0)} ${r2(y1)}L${r2(x0)} ${r2(y0 + rr)}A${r2(rr)} ${r2(rr)} 0 0 1 ${r2(x0 + rr)} ${r2(y0)}L${r2(x1 - rr)} ${r2(y0)}A${r2(rr)} ${r2(rr)} 0 0 1 ${r2(x1)} ${r2(y0 + rr)}L${r2(x1)} ${r2(y1)}Z` });
    } else if (kind === 'thing') {
      out.push({ t, sw: 0.75, d: p.rect(x0, y0, x1 - x0, y1 - y0) });
    } else if (kind === 'plane') {
      const rr = (x, y, w, h, r) => `M${r2(x + r)} ${r2(y)}L${r2(x + w - r)} ${r2(y)}A${r2(r)} ${r2(r)} 0 0 1 ${r2(x + w)} ${r2(y + r)}L${r2(x + w)} ${r2(y + h - r)}A${r2(r)} ${r2(r)} 0 0 1 ${r2(x + w - r)} ${r2(y + h)}L${r2(x + r)} ${r2(y + h)}A${r2(r)} ${r2(r)} 0 0 1 ${r2(x)} ${r2(y + h - r)}L${r2(x)} ${r2(y + r)}A${r2(r)} ${r2(r)} 0 0 1 ${r2(x + r)} ${r2(y)}Z`;
      const r0 = Math.min(22, (x1 - x0) / 2, (y1 - y0) / 2);
      out.push({ t, sw: 0.75, d: rr(x0, y0, x1 - x0, y1 - y0, r0) });
      out.push({ t, sw: 0.45, d: rr(x0 + 6, y0 + 6, x1 - x0 - 12, y1 - y0 - 12, Math.max(4, r0 - 6)) });
    } else if (kind === 'cond') {
      const c = Math.min(18, (x1 - x0) * 0.28, (y1 - y0) * 0.28);
      out.push({ t, sw: 0.75, d: p.poly([[x0 + c, y0], [x1 - c, y0], [x1, y0 + c], [x1, y1 - c], [x1 - c, y1], [x0 + c, y1], [x0, y1 - c], [x0, y0 + c]]) });
    }
    return out;
  }

  // ---------- mot écrit ----------
  // Sans catégorie : le mot seul. Renvoie { parts, aspect, unit } : unit =
  // hauteur d'un glyphe (fraction de la boîte), pour mesurer la lisibilité.
  const BARE = { pad: [3, 3, 3, 3] };
  const STROKE = 0.7; // épaisseur du trait (facteur du trait normal d'un glyphe ; 0,42 avant)
  function word(latin, kind, opt = {}) {
    const us = latin ? units(latin) : [];
    const fr = kind ? FRAMES[kind] || FRAMES.thing : BARE;
    const fw = kind ? FW : 0;
    const [pt_, pr, pb, pl] = fr.pad;
    const H = 100;
    let parts = [];
    let aspect = opt.minAspect || (kind ? 0.86 : 0.5);
    let unit = 0;
    if (us.length) {
      const bd = blockDims(us);
      const innerH = H - 2 * fw - pt_ - pb;
      let R = innerH / bd.h;
      let W = bd.w * R + 2 * fw + pl + pr;
      if (W < aspect * 100) W = aspect * 100;
      aspect = W / 100;
      const cx = (pl - pr) / 2;
      const cy = (pt_ - pb) / 2;
      parts.push({ t: 's', sw: STROKE, d: blockPath(us, cx, cy, R) });
      unit = (2 * R) / 100;
    }
    const W = aspect * 100;
    if (kind) parts = framePaths(kind, W, H, !!opt.dashed).concat(parts);
    if (opt.inner) parts = parts.concat(opt.inner);
    return { parts, aspect, unit, units: us };
  }

  SC.script = { VC_R, CONS, VOW, CM, VM, PTS, VOW_PATHS, CONS_PATHS, latinPhones, group, units, unitPath, blockPath, blockDims, word, framePaths };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC.script;
})(typeof window !== 'undefined' ? window : globalThis);

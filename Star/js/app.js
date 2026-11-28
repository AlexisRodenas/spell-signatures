/* Star — application : liste (gauche), figure (milieu), lecture (droite). */
(function () {
  'use strict';
  const SC = window.SC;
  const M = SC.model;
  const RAW = window.SCEAU_SPELLS || [];
  const $ = (s) => document.querySelector(s);
  const LS_CUSTOM = 'star.custom.v1';
  const LS_PREFS = 'star.prefs.v1';

  // ---------- stockage local (protégé : navigation privée, etc.) ----------
  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } },
  };
  const prefs = Object.assign({ theme: null, numerals: 'cistercian', mono: false, last: null }, store.get(LS_PREFS, {}));
  const savePrefs = () => store.set(LS_PREFS, prefs);

  // ---------- état ----------
  const state = {
    cur: null, // { kind: 'dnd'|'custom'|'free', id, name }
    ast: null,
    base: null, // arbre d'origine (pour les écarts)
    versions: null, // toutes les versions du sort courant (une par choix)
    vi: 0,
    edited: false,
    editing: false,
  };
  // sorts perso : { id, name, rec?, versions: [{ label, ast }] } (ancien format { ast } converti)
  let custom = store.get(LS_CUSTOM, [])
    .map((c) => (c.versions ? c : { id: c.id, name: c.name, rec: c.rec, versions: [{ label: '', ast: c.ast }] }))
    .map((c) => Object.assign(c, { versions: c.versions.map((v) => ({ label: v.label, ast: SC.prog.ensure(v.ast) })) }));
  const saveCustom = () => { if (!store.set(LS_CUSTOM, custom)) toast('Impossible d’enregistrer dans ce navigateur (stockage bloqué) — utilise Exporter.'); };

  const cache = new Map();
  const versionsOfDnd = (r) => { if (!cache.has(r.id)) cache.set(r.id, SC.encodeAll(r).versions); return cache.get(r.id); };
  const astOfDnd = (r) => versionsOfDnd(r)[0].ast;
  const recById = new Map(RAW.map((r) => [r.id, r]));

  const theme = () => (document.documentElement.dataset.theme === 'dark' ? SC.themes.dark : SC.themes.light);
  const norm = (s) => String(s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');

  function toast(msg) {
    const t = $('#toast');
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(() => { t.hidden = true; }, 2600);
  }

  // ---------- thème ----------
  function applyTheme() {
    const dark = prefs.theme ? prefs.theme === 'dark' : window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  }

  // ================= LISTE =================
  const listEl = $('#list');
  let io = null;
  function entries() {
    const q = norm($('#q').value.trim());
    const lv = $('#fLevel').value;
    const sc = $('#fSchool').value;
    const ok = (name, level, school, aliases) => {
      if (lv !== '' && String(level) !== lv) return false;
      if (sc && school !== sc) return false;
      if (!q) return true;
      return norm(name).includes(q) || (aliases || []).some((a) => norm(a).includes(q)) || norm(SC.SCHOOL_FR[school]).includes(q);
    };
    const mine = custom.filter((c) => ok(c.name, c.versions[0].ast.level, c.versions[0].ast.school)).map((c) => ({ key: 'custom:' + c.id, name: c.name, level: c.versions[0].ast.level, school: c.versions[0].ast.school, get: () => c.versions }));
    const dnd = RAW.filter((r) => ok(r.name, r.level, r.school, r.aliases)).map((r) => ({ key: 'dnd:' + r.id, name: r.name, level: r.level, school: r.school, get: () => versionsOfDnd(r) }));
    return { mine, dnd };
  }
  function renderList() {
    const { mine, dnd } = entries();
    const row = (e) => `<li data-key="${SC.esc(e.key)}" class="${state.cur && keyOf(state.cur) === e.key ? 'sel' : ''}" tabindex="0"><span class="thumb" data-thumb="${SC.esc(e.key)}"></span><div><div class="nm">${SC.esc(e.name)}</div><div class="meta">${e.level === 0 ? 'Mineur' : 'Niveau ' + e.level} · ${SC.SCHOOL_FR[e.school] || e.school}<span class="nv"></span></div></div></li>`;
    let h = '';
    if (mine.length) h += `<li class="group">Mes sorts (${mine.length})</li>` + mine.map(row).join('');
    h += `<li class="group">Sorts D&amp;D 5e (${dnd.length})</li>` + dnd.map(row).join('');
    listEl.innerHTML = h;
    $('#count').textContent = `${mine.length + dnd.length} sort(s)`;
    const getters = new Map([...mine, ...dnd].map((e) => [e.key, e.get]));
    if (io) io.disconnect();
    io = new IntersectionObserver((items) => {
      for (const it of items) {
        if (!it.isIntersecting) continue;
        const span = it.target;
        const g = getters.get(span.dataset.thumb);
        if (g && !span.firstChild) {
          const vs = g();
          span.innerHTML = SC.renderSVG(vs[0].ast, { theme: theme(), numerals: prefs.numerals, mono: prefs.mono, size: 42 });
          if (vs.length > 1) span.parentNode.querySelector('.nv').textContent = ` · ${vs.length} versions`;
        }
        io.unobserve(span);
      }
    }, { root: listEl, rootMargin: '200px' });
    listEl.querySelectorAll('[data-thumb]').forEach((s) => io.observe(s));
  }
  const keyOf = (cur) => (cur.kind === 'free' ? 'free' : cur.kind + ':' + cur.id);

  function selectKey(key, vi = 0) {
    const [kind, id] = key.split(/:(.+)/);
    if (kind === 'dnd') {
      const r = recById.get(id);
      if (!r) return;
      state.cur = { kind, id, name: r.name };
      state.versions = versionsOfDnd(r);
    } else if (kind === 'custom') {
      const c = custom.find((x) => x.id === id);
      if (!c) return;
      state.cur = { kind, id, name: c.name };
      state.versions = c.versions;
    } else return;
    state.vi = Math.max(0, Math.min(state.versions.length - 1, vi | 0));
    const v = state.versions[state.vi];
    state.base = v.ast;
    state.ast = SC.clone(v.ast);
    state.edited = false;
    zoomRef = null;
    prefs.lastV = state.vi;
    prefs.last = key;
    savePrefs();
    listEl.querySelectorAll('li.sel').forEach((li) => li.classList.remove('sel'));
    const li = listEl.querySelector(`li[data-key="${CSS.escape(key)}"]`);
    if (li) li.classList.add('sel');
    refresh();
  }
  function newFree() {
    state.cur = { kind: 'free', id: null, name: 'Figure libre' };
    state.base = null;
    state.versions = null;
    state.vi = 0;
    state.ast = SC.prog.fromFlat(M.blank());
    state.edited = true;
    listEl.querySelectorAll('li.sel').forEach((li) => li.classList.remove('sel'));
    setEditing(true);
    refresh();
  }

  // ================= FIGURE =================
  const figEl = $('#figure');
  let figScene = null; // la scène dessinée (jetons) : relie le survol au sens exact
  function renderFigure() {
    const out = {};
    figEl.innerHTML = SC.renderSVG(state.ast, { theme: theme(), numerals: prefs.numerals, mono: prefs.mono, title: state.cur ? state.cur.name : 'Star', probe: true, out });
    figScene = out.scene;
    const svg = figEl.querySelector('svg');
    svg.classList.toggle('editable', state.editing);
    $('#figName').textContent = state.cur ? state.cur.name : '—';
    // une version par choix : sélecteur
    const vb = $('#versions');
    if (state.versions && state.versions.length > 1) {
      vb.hidden = false;
      vb.innerHTML = '<span class="vlab">Versions :</span>' + state.versions.map((v, k) => `<button type="button" class="vchip${k === state.vi ? ' on' : ''}" data-v="${k}" title="${SC.esc(v.label)}">${SC.esc(v.label || 'version ' + (k + 1))}</button>`).join('');
    } else vb.hidden = true;
    const chip = $('#figKind');
    const kindTxt = { dnd: 'Sort D&D', custom: 'Mon sort', free: 'Figure libre' }[state.cur.kind];
    chip.textContent = state.edited && state.cur.kind !== 'free' ? kindTxt + ' · modifiée' : kindTxt;
    chip.classList.toggle('edited', state.edited);
    $('#btnReset').hidden = !(state.edited && state.cur.kind !== 'free');
    $('#btnDelete').hidden = state.cur.kind !== 'custom';
    $('#brandMark').innerHTML = SC.renderSVG(state.ast, { theme: theme(), numerals: prefs.numerals, mono: prefs.mono, size: 40 });
    applyZoom(false);
  }

  // ---------- zoom : un clic sur un cercle l'agrandit ; molette ; glisser ----------
  let zoomRef = null;
  let zoomAnim = null;
  let freeVB = null; // cadre libre (molette, glisser) : { base, vb }
  const cellAt = (svg, ref) => svg.querySelector(`circle.cell[data-ref="${CSS.escape(ref)}"]`);
  // le bloc (cercle) le plus profond qui contient un élément de la figure
  function blockOf(ref) {
    const svg = figEl.querySelector('svg');
    if (!svg || !ref) return null;
    const segs = ref.split('.');
    for (let k = segs.length; k > 0; k--) { const r = segs.slice(0, k).join('.'); if (cellAt(svg, r)) return r; }
    return null;
  }
  function parentBlock(ref) {
    const segs = ref.split('.');
    return segs.length > 1 ? blockOf(segs.slice(0, -1).join('.')) : null;
  }
  function applyZoom(animate) {
    const svg = figEl.querySelector('svg');
    if (!svg) return;
    let vb = (svg.dataset.vb || '-500 -500 1000 1000').split(/\s+/).map(Number);
    if (freeVB && freeVB.base !== svg.dataset.vb) freeVB = null; // autre figure
    if (freeVB && !zoomRef) vb = freeVB.vb.slice();
    else if (zoomRef) {
      const c = cellAt(svg, zoomRef);
      if (c) {
        const r = +c.getAttribute('r') * 1.08;
        vb = [+c.getAttribute('cx') - r, +c.getAttribute('cy') - r, 2 * r, 2 * r];
      } else zoomRef = null;
    }
    $('#btnZoomOut').hidden = !zoomRef && !freeVB;
    figEl.classList.toggle('zoomed', !!(zoomRef || freeVB));
    cancelAnimationFrame(zoomAnim);
    const from = (svg.getAttribute('viewBox') || svg.dataset.vb).split(/\s+/).map(Number);
    if (!animate) { svg.setAttribute('viewBox', vb.join(' ')); return; }
    const t0 = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - t0) / 260);
      const e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
      svg.setAttribute('viewBox', from.map((v, i) => v + (vb[i] - v) * e).join(' '));
      if (k < 1) zoomAnim = requestAnimationFrame(step);
    };
    zoomAnim = requestAnimationFrame(step);
    // filet de sécurité si l'animation ne tourne pas (onglet en arrière-plan)
    clearTimeout(applyZoom.t);
    applyZoom.t = setTimeout(() => { if (figEl.querySelector('svg') === svg) svg.setAttribute('viewBox', vb.join(' ')); }, 320);
  }
  function zoomTo(ref) {
    const b = blockOf(ref);
    if (!b) return;
    zoomRef = zoomRef === b ? parentBlock(b) : b;
    freeVB = null;
    applyZoom(true);
  }
  $('#btnZoomOut').addEventListener('click', () => { zoomRef = null; freeVB = null; applyZoom(true); });
  const curVB = (svg) => (svg.getAttribute('viewBox') || svg.dataset.vb).split(/\s+/).map(Number);
  // unités de la figure par pixel d'écran
  const unitsPerPx = (svg, vb) => { const r = svg.getBoundingClientRect(); return Math.max(vb[2] / r.width, vb[3] / r.height); };
  function setFree(svg, vb) {
    const full = svg.dataset.vb.split(/\s+/).map(Number);
    zoomRef = null;
    cancelAnimationFrame(zoomAnim);
    clearTimeout(applyZoom.t);
    if (vb[2] >= full[2] * 0.999) { freeVB = null; vb = full; } else freeVB = { base: svg.dataset.vb, vb };
    svg.setAttribute('viewBox', vb.join(' '));
    $('#btnZoomOut').hidden = !freeVB;
    figEl.classList.toggle('zoomed', !!freeVB);
  }
  // molette : zoom centré sur le curseur
  figEl.addEventListener('wheel', (e) => {
    const svg = figEl.querySelector('svg');
    if (!svg) return;
    e.preventDefault();
    const vb = curVB(svg);
    const full = svg.dataset.vb.split(/\s+/).map(Number);
    const r = svg.getBoundingClientRect();
    const u = unitsPerPx(svg, vb);
    // point visé, en unités de la figure (cadre centré dans l'élément)
    const px = vb[0] + vb[2] / 2 + (e.clientX - (r.left + r.width / 2)) * u;
    const py = vb[1] + vb[3] / 2 + (e.clientY - (r.top + r.height / 2)) * u;
    const dy = e.deltaMode === 1 ? e.deltaY * 33 : e.deltaY;
    let k = Math.exp(Math.max(-300, Math.min(300, dy)) * 0.0015);
    const w = Math.max(full[2] * 0.03, Math.min(full[2], vb[2] * k));
    k = w / vb[2];
    setFree(svg, [px - (px - vb[0]) * k, py - (py - vb[1]) * k, w, vb[3] * k]);
  }, { passive: false });
  // glisser : déplace la figure zoomée (sans déclencher le clic)
  let drag = null;
  let dragged = false;
  figEl.addEventListener('pointerdown', (e) => {
    const svg = figEl.querySelector('svg');
    if (!svg || e.button !== 0 || !(zoomRef || freeVB)) return;
    drag = { x: e.clientX, y: e.clientY, vb: curVB(svg), u: unitsPerPx(svg, curVB(svg)), id: e.pointerId, moved: false };
    dragged = false;
  });
  figEl.addEventListener('pointermove', (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.x;
    const dy = e.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 5) return;
    if (!drag.moved) { drag.moved = true; figEl.setPointerCapture(e.pointerId); figEl.classList.add('panning'); }
    const svg = figEl.querySelector('svg');
    if (svg) setFree(svg, [drag.vb[0] - dx * drag.u, drag.vb[1] - dy * drag.u, drag.vb[2], drag.vb[3]]);
  });
  const endDrag = (e) => {
    if (!drag || (e && e.pointerId !== drag.id)) return;
    dragged = drag.moved;
    drag = null;
    figEl.classList.remove('panning');
  };
  figEl.addEventListener('pointerup', endDrag);
  figEl.addEventListener('pointercancel', endDrag);

  // ---------- surbrillance croisée figure ↔ lecture ----------
  const covers = (lineRef, tokRef) => tokRef === lineRef || tokRef.startsWith(lineRef + '.');
  function highlight(ref, from) {
    const svg = figEl.querySelector('svg');
    const lines = document.querySelectorAll('#reading .rline');
    if (!ref) {
      if (svg) { svg.classList.remove('dim'); svg.querySelectorAll('.on').forEach((n) => n.classList.remove('on')); }
      lines.forEach((l) => l.classList.remove('on'));
      return;
    }
    if (svg) {
      svg.classList.add('dim');
      svg.querySelectorAll('[data-ref]').forEach((n) => {
        const r = n.dataset.ref;
        n.classList.toggle('on', from === 'line' ? covers(ref, r) : covers(lineFor(ref), r));
      });
    }
    lines.forEach((l) => l.classList.toggle('on', from === 'line' ? (l.dataset.hl || l.dataset.ref) === ref : l.dataset.ref === lineFor(ref)));
  }
  // la ligne de lecture qui décrit un élément de la figure
  function lineFor(tokRef) {
    let best = null;
    document.querySelectorAll('#reading .rline').forEach((l) => { const r = l.dataset.ref; if (covers(r, tokRef) && (!best || r.length > best.length)) best = r; });
    return best || tokRef;
  }
  // ---------- survol précis : le sens exact de CE glyphe ----------
  // bulle près du curseur + anneau autour du glyphe + détail de sa ligne dans la lecture
  const tip = document.createElement('div');
  tip.className = 'probe-tip';
  tip.hidden = true;
  document.body.appendChild(tip);
  function placeTip(e) {
    const w = tip.offsetWidth;
    const h = tip.offsetHeight;
    let x = e.clientX + 18;
    let y = e.clientY + 18;
    if (x + w > window.innerWidth - 8) x = e.clientX - w - 14;
    if (y + h > window.innerHeight - 8) y = e.clientY - h - 14;
    tip.style.left = Math.max(4, x) + 'px';
    tip.style.top = Math.max(4, y) + 'px';
  }
  // petit dessin d'un jeton de la figure (glyphe, nombre, dé, fraction)
  function miniTok(t, size) {
    const h = 86;
    const a = t.w && t.h ? t.w / t.h : 1;
    const W = Math.max(100, h * a + 14);
    const tt = Object.assign({}, t, { x: 0, y: 0, h, w: h * a, ref: null, tok: null });
    return `<svg class="ico" viewBox="${SC.r2(-W / 2)} -50 ${SC.r2(W)} 100" width="${Math.round((size * W) / 100)}" height="${size}">${SC.drawToken(tt, theme(), figScene.mode)}</svg>`;
  }
  function clearRings() { figEl.querySelectorAll('.probe-ring').forEach((n) => n.remove()); }
  function ringTok(i) {
    const svg = figEl.querySelector('svg');
    const t = figScene && figScene.tokens[i];
    if (!svg || !t) return;
    const bead = svg.querySelector(`.shapes [data-tok="${i}"]`);
    const r = bead ? +bead.getAttribute('r') + 2.5 : Math.max(t.w, t.h) * 0.62;
    const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    c.setAttribute('class', 'probe-ring');
    c.setAttribute('cx', SC.r2(t.x));
    c.setAttribute('cy', SC.r2(t.y));
    c.setAttribute('r', SC.r2(r));
    svg.appendChild(c);
  }
  // détail d'une ligne de la lecture : ses glyphes, dans l'ordre, chacun avec son sens
  let detailRef = null;
  function clearDetail() { document.querySelectorAll('#reading .rdetail').forEach((n) => n.remove()); detailRef = null; }
  function showDetail(lineRef, cur) {
    if (!figScene) return;
    const line = [...document.querySelectorAll('#reading .rline')].find((l) => l.dataset.ref === lineRef);
    if (detailRef !== lineRef) {
      clearDetail();
      if (!line) return;
      const toks = [];
      figScene.tokens.forEach((t, j) => { if (t.ref && lineFor(t.ref) === lineRef) toks.push(j); });
      if (!toks.length) return;
      const d = document.createElement('div');
      d.className = 'rdetail';
      d.style.marginLeft = (parseFloat(line.style.marginLeft) || 0) + 34 + 'px';
      d.innerHTML = toks.map((j) => `<span class="tchip" data-tok="${j}">${miniTok(figScene.tokens[j], 18)}<span>${SC.esc(SC.tokenInfo(figScene.tokens[j]).what)}</span></span>`).join('');
      line.after(d);
      detailRef = lineRef;
    }
    document.querySelectorAll('#reading .rdetail .tchip').forEach((c) => c.classList.toggle('cur', +c.dataset.tok === cur));
  }
  function probeTok(i, e) {
    const t = figScene && figScene.tokens[i];
    if (!t) return hideProbe();
    const info = SC.tokenInfo(t);
    tip.innerHTML = `<div class="pt-head">${miniTok(t, 34)}<b>${SC.esc(info.what)}</b></div>`
      + (info.role ? `<div class="pt-role">${SC.esc(info.role)}</div>` : '')
      + (info.how ? `<div class="pt-how">${SC.esc(info.how)}</div>` : '');
    tip.hidden = false;
    placeTip(e);
    clearRings();
    ringTok(i);
    if (t.ref) showDetail(lineFor(t.ref), i);
  }
  function probeSay(say, ref, e) {
    tip.innerHTML = `<div class="pt-head"><b>${SC.esc(say)}</b></div>`;
    tip.hidden = false;
    placeTip(e);
    clearRings();
    if (ref) showDetail(lineFor(ref), -1);
  }
  function hideProbe() { tip.hidden = true; clearRings(); }
  figEl.addEventListener('mouseover', (e) => {
    const n = e.target.closest('[data-ref]');
    highlight(n ? n.dataset.ref : null, 'fig');
    const tk = e.target.closest('[data-tok]');
    const sy = e.target.closest('[data-say]');
    if (tk) probeTok(+tk.dataset.tok, e);
    else if (sy) probeSay(sy.dataset.say, sy.dataset.ref, e);
    else { hideProbe(); clearDetail(); }
  });
  figEl.addEventListener('mousemove', (e) => { if (!tip.hidden) placeTip(e); });
  figEl.addEventListener('mouseleave', () => { highlight(null); hideProbe(); clearDetail(); });
  // clic : zoom sur le cercle (ou, en édition, ouverture du bloc dans l'éditeur) ;
  // double-clic en édition : zoom
  figEl.addEventListener('click', (e) => {
    if (dragged) { dragged = false; return; } // fin d'un glisser
    const n = e.target.closest('[data-ref]');
    if (!n) { if (zoomRef) { zoomRef = parentBlock(zoomRef); applyZoom(true); } return; }
    if (state.editing) SC.Editor.focus(n.dataset.ref);
    else zoomTo(n.dataset.ref);
  });
  figEl.addEventListener('dblclick', (e) => {
    const n = e.target.closest('[data-ref]');
    if (n && state.editing) zoomTo(n.dataset.ref);
  });

  // ================= LECTURE =================
  function renderReading() {
    const d = SC.describe(state.ast);
    let h = '<div class="reading">';
    for (const s of d.sections) {
      h += `<h4>${SC.esc(s.title)}</h4>`;
      let n = 0;
      s.lines.forEach((l) => {
        let lead;
        if (false) lead = `<span class="n">${++n}</span>`;
        else lead = l.glyph ? SC.glyphIcon(l.glyph, 20, theme()) : '<span style="width:20px;flex:none"></span>';
        const hl = l.block ? l.ref.replace(/\.(bind|roll|on)$/, '') : l.ref;
        h += `<div class="rline${l.sub ? ' sub' : ''}${l.block ? ' block' : ''}${l.branch ? ' branch' : ''}" style="margin-left:${(l.depth || 0) * 16}px" data-ref="${SC.esc(l.ref)}" data-hl="${SC.esc(hl)}">${lead}<span>${SC.esc(l.text)}</span></div>`;
      });
      for (const n of s.notes || []) h += `<p class="note">${SC.esc(n)}</p>`;
    }
    // les noms ÉCRITS de la figure (latin, glyphes phonétiques) et leur sens
    const written = new Map();
    for (const t of SC.layout(state.ast, {}).tokens) {
      const it = t.kind === 'g' && SC.lex.get(t.id);
      if (it && it.unit && it.latin && !written.has(t.id)) written.set(t.id, it);
    }
    if (written.size) {
      h += '<h4>Noms écrits</h4>';
      for (const [id, it] of written) h += `<div class="rline" data-gid="${SC.esc(id)}">${SC.glyphIcon(id, 20, theme())}<span><i>${SC.esc(it.latin)}</i> = ${SC.esc(it.fr)}</span></div>`;
    }
    $('#reading').innerHTML = h + '</div>';
  }
  $('#reading').addEventListener('mouseover', (e) => {
    // une puce du détail : anneau autour de CE glyphe dans la figure
    const chip = e.target.closest('.tchip');
    if (chip) {
      clearRings();
      ringTok(+chip.dataset.tok);
      document.querySelectorAll('#reading .rdetail .tchip').forEach((c) => c.classList.toggle('cur', c === chip));
      return;
    }
    if (e.target.closest('.rdetail')) return;
    const l = e.target.closest('.rline');
    highlight(l ? l.dataset.hl || l.dataset.ref : null, 'line');
    clearRings();
    // un nom écrit : anneau autour de chacune de ses occurrences
    if (l && l.dataset.gid && figScene) { clearDetail(); figScene.tokens.forEach((t, j) => { if (t.id === l.dataset.gid) ringTok(j); }); return; }
    if (l && l.dataset.ref) showDetail(l.dataset.ref, -1);
    else clearDetail();
  });
  $('#reading').addEventListener('click', (e) => { const l = e.target.closest('.rline'); if (l && /^p(\.|$)/.test(l.dataset.hl || '')) zoomTo(l.dataset.hl); });
  $('#reading').addEventListener('mouseleave', () => { highlight(null); clearRings(); clearDetail(); });

  // ================= IDENTIFICATION =================
  let candidates = null;
  function buildCandidates(done) {
    const out = [];
    let i = 0;
    const step = () => {
      const end = Math.min(RAW.length, i + 60);
      for (; i < end; i++) {
        versionsOfDnd(RAW[i]).forEach((v, k) => out.push({ key: 'dnd:' + RAW[i].id, v: k, name: RAW[i].name + (v.label ? ' — ' + v.label : ''), ast: v.ast, sig: SC.prog.signature(v.ast) }));
      }
      if (i < RAW.length) setTimeout(step, 0);
      else { candidates = out; done(); }
    };
    step();
  }
  function allCandidates() {
    const mine = [];
    custom.forEach((c) => c.versions.forEach((v, k) => mine.push({ key: 'custom:' + c.id, v: k, name: c.name + (v.label ? ' — ' + v.label : '') + ' (mon sort)', ast: v.ast, sig: SC.prog.signature(v.ast) })));
    return (candidates || []).concat(mine);
  }
  function renderMatches() {
    const el = $('#matches');
    if (!candidates) { el.innerHTML = '<li>Indexation des sorts…</li>'; return; }
    const sig = SC.prog.signature(state.ast);
    const res = SC.identify(state.ast, allCandidates(), 6);
    const same = allCandidates().filter((c) => c.sig === sig);
    let verdict = '';
    if (same.length === 1) verdict = `Cette figure est exactement celle de <b>${SC.esc(same[0].name)}</b>, et d’aucun autre sort.`;
    else if (same.length > 1) verdict = `Figure partagée par ${same.length} sorts : ${same.map((c) => SC.esc(c.name)).join(', ')}.`;
    else verdict = 'Aucun sort connu n’a exactement cette figure. Les plus proches :';
    el.innerHTML = `<p class="verdict">${verdict}</p>` + res.map((r) => `<li data-key="${SC.esc(r.c.key)}" data-v="${r.c.v || 0}" class="${r.score === 1 ? 'exact' : ''}"><span>${SC.esc(r.c.name)}</span><span class="pct">${Math.round(r.score * 100)} %</span><span class="bar"><i style="width:${Math.round(r.score * 100)}%"></i></span></li>`).join('');
  }
  $('#matches').addEventListener('click', (e) => { const li = e.target.closest('li[data-key]'); if (li) selectKey(li.dataset.key, +li.dataset.v || 0); });
  $('#versions').addEventListener('click', (e) => { const b = e.target.closest('[data-v]'); if (b && state.cur) selectKey(keyOf(state.cur), +b.dataset.v); });

  // ================= RÉFÉRENCE =================
  const FIELD_FR = { level: 'niveau', casting: 'incantation', components: 'composantes', range: 'portée', duration: 'durée', upcast: 'montée en niveau', program: 'programme (effets)' };
  function renderReference() {
    const card = $('#refCard');
    const rec = state.cur.kind === 'dnd' ? recById.get(state.cur.id) : state.cur.kind === 'custom' ? (custom.find((c) => c.id === state.cur.id) || {}).rec : null;
    if (!rec) { card.hidden = true; return; }
    card.hidden = false;
    const comp = [rec.components.v && 'V', rec.components.s && 'S', rec.components.m && 'M'].filter(Boolean).join(', ') + (rec.material ? ` (${rec.material})` : '');
    const lvl = rec.level === 0 ? `${SC.SCHOOL_FR[rec.school]}, sort mineur` : `${SC.SCHOOL_FR[rec.school]}, niveau ${rec.level}`;
    $('#reference').innerHTML = `<div class="statblock"><div class="lv">${SC.esc(lvl)}${rec.ritual ? ' (rituel)' : ''} — ${SC.esc(rec.source || '')}</div>
      <dl><dt>Incantation</dt><dd>${SC.esc(rec.castingTime)}${rec.trigger ? ' — ' + SC.esc(rec.trigger) : ''}</dd>
      <dt>Portée</dt><dd>${SC.esc(rec.range)}${rec.area ? ' — zone : ' + SC.esc(rec.area) : ''}</dd>
      <dt>Composantes</dt><dd>${SC.esc(comp)}</dd>
      <dt>Durée</dt><dd>${rec.concentration ? 'Concentration, ' : ''}${SC.esc(rec.duration)}</dd>
      ${rec.save ? `<dt>Sauvegarde</dt><dd>${SC.esc(rec.save)}</dd>` : ''}${rec.attack ? `<dt>Attaque</dt><dd>${SC.esc(rec.attack)}</dd>` : ''}</dl>
      <div class="desc">${SC.esc(rec.description)}</div></div>`;
    let diffs = '';
    if (state.edited && state.base) {
      const f = SC.compareFields(state.ast, state.base);
      const changed = Object.keys(FIELD_FR).filter((k) => f[k] < 0.999);
      diffs = changed.length ? `<p class="diff">La figure a été modifiée par rapport au sort : ${changed.map((k) => FIELD_FR[k]).join(', ')}.</p>` : '';
    }
    $('#diffs').innerHTML = diffs;
  }

  // ================= ÉDITION =================
  function setEditing(on) {
    state.editing = on;
    $('#editor').hidden = !on;
    $('#mid').classList.toggle('editing', on);
    $('#btnEdit').classList.toggle('on', on);
    $('#btnEdit').textContent = on ? '✓ Terminer' : '✎ Éditer';
    if (on) SC.Editor.render();
    const svg = figEl.querySelector('svg');
    if (svg) svg.classList.toggle('editable', on);
  }
  SC.Editor.mount($('#editor'), () => state.ast, (sp) => {
    state.ast = SC.prog.normalize(sp);
    state.edited = true;
    refresh(true);
  }, { theme });

  let matchTimer = null;
  function refresh(fromEditor) {
    renderFigure();
    renderReading();
    renderReference();
    clearTimeout(matchTimer);
    matchTimer = setTimeout(renderMatches, fromEditor ? 150 : 0);
    if (!fromEditor && state.editing) SC.Editor.render();
  }

  // ================= ACTIONS =================
  $('#btnEdit').addEventListener('click', () => setEditing(!state.editing));
  $('#btnNew').addEventListener('click', newFree);
  $('#btnReset').addEventListener('click', () => { if (state.cur.kind !== 'free') selectKey(keyOf(state.cur), state.vi); });
  $('#btnSave').addEventListener('click', () => {
    if (state.cur.kind === 'custom') {
      const c = custom.find((x) => x.id === state.cur.id);
      const name = prompt('Nom du sort :', c.name);
      if (name === null) return;
      c.name = name.trim() || c.name;
      c.versions[state.vi].ast = SC.prog.normalize(state.ast);
      saveCustom();
      state.cur.name = c.name;
      state.edited = false;
      renderList();
      selectKey('custom:' + c.id, state.vi);
      toast('Sort enregistré.');
      return;
    }
    const def = state.cur.kind === 'dnd' ? state.cur.name + (state.edited ? ' (variante)' : ' (copie)') : 'Nouveau sort';
    const name = prompt('Nom du nouveau sort :', def);
    if (name === null) return;
    const label = state.versions && state.versions[state.vi] ? state.versions[state.vi].label : '';
    const c = { id: 'c' + Date.now().toString(36), name: name.trim() || def, versions: [{ label, ast: SC.prog.normalize(state.ast) }] };
    custom.unshift(c);
    saveCustom();
    renderList();
    selectKey('custom:' + c.id);
    toast('Ajouté à « Mes sorts ».');
  });
  $('#btnDelete').addEventListener('click', () => {
    if (state.cur.kind !== 'custom') return;
    if (!confirm(`Supprimer « ${state.cur.name} » de tes sorts ?`)) return;
    custom = custom.filter((c) => c.id !== state.cur.id);
    saveCustom();
    renderList();
    selectKey('dnd:' + RAW[0].id);
  });

  // ---------- export / import ----------
  function download(name, mime, data) {
    const a = document.createElement('a');
    a.href = typeof data === 'string' && data.startsWith('data:') ? data : URL.createObjectURL(new Blob([data], { type: mime }));
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }
  const fileName = () => (state.cur.name || 'star').replace(/[^\w\- ]+/g, '').trim().replace(/\s+/g, '_') || 'star';
  $('#btnExport').addEventListener('click', (e) => { e.stopPropagation(); $('#exportMenu').hidden = !$('#exportMenu').hidden; });
  document.addEventListener('click', (e) => { if (!e.target.closest('.menu')) $('#exportMenu').hidden = true; });
  $('#exportMenu').addEventListener('click', (e) => {
    const k = e.target.dataset.export;
    if (!k) return;
    $('#exportMenu').hidden = true;
    const svg = SC.renderSVG(state.ast, { theme: theme(), numerals: prefs.numerals, mono: prefs.mono, standalone: true, size: 1000, title: state.cur.name });
    if (k === 'svg') download(fileName() + '.svg', 'image/svg+xml', svg);
    if (k === 'json') download(fileName() + '.json', 'application/json', JSON.stringify({ name: state.cur.name, versions: [{ label: state.versions && state.versions[state.vi] ? state.versions[state.vi].label : '', ast: SC.prog.normalize(state.ast) }] }, null, 2));
    if (k === 'all') download('mes_sorts_star.json', 'application/json', JSON.stringify(custom, null, 2));
    if (k === 'png') {
      const img = new Image();
      img.onload = () => {
        const c = document.createElement('canvas');
        c.width = c.height = 1600;
        c.getContext('2d').drawImage(img, 0, 0, 1600, 1600);
        download(fileName() + '.png', 'image/png', c.toDataURL('image/png'));
      };
      img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
    }
  });
  $('#fileImport').addEventListener('change', async (e) => {
    const f = e.target.files[0];
    e.target.value = '';
    $('#exportMenu').hidden = true;
    if (!f) return;
    try {
      const data = JSON.parse(await f.text());
      const arr = Array.isArray(data) ? data : [data];
      let n = 0;
      for (const d of arr) {
        const vs = d && Array.isArray(d.versions) ? d.versions.filter((v) => v && v.ast) : d && d.ast ? [{ label: '', ast: d.ast }] : [];
        if (!vs.length) continue;
        custom.unshift({ id: 'c' + Date.now().toString(36) + n, name: String(d.name || 'Sort importé'), rec: d.rec, versions: vs.map((v) => ({ label: String(v.label || ''), ast: SC.prog.ensure(v.ast) })) });
        n++;
      }
      saveCustom();
      renderList();
      toast(`${n} sort(s) importé(s).`);
    } catch (err) {
      toast('Fichier illisible : ' + err.message);
    }
  });

  // ---------- nouveau sort depuis un texte ----------
  const importBox = $('#importBox');
  $('#btnImport').addEventListener('click', () => { importBox.hidden = false; importBox.querySelector('input[name=name]').focus(); });
  $('#importForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const rec = {
      name: fd.get('name').trim(),
      level: +fd.get('level') || 0,
      school: fd.get('school'),
      castingTime: fd.get('castingTime'),
      trigger: '',
      range: fd.get('range'),
      area: fd.get('area'),
      duration: fd.get('duration'),
      concentration: fd.get('concentration') === 'on',
      ritual: fd.get('ritual') === 'on',
      components: { v: fd.get('v') === 'on', s: fd.get('s') === 'on', m: fd.get('m') === 'on' },
      material: fd.get('material'),
      attack: fd.get('attack'),
      save: fd.get('save'),
      category: '',
      source: 'Sort personnalisé',
      description: fd.get('description'),
    };
    const c = { id: 'c' + Date.now().toString(36), name: rec.name, rec, versions: SC.encodeAll(rec).versions };
    custom.unshift(c);
    saveCustom();
    importBox.hidden = true;
    e.target.reset();
    renderList();
    selectKey('custom:' + c.id);
    toast('Figure générée. Vérifie la lecture à droite et corrige-la si besoin.');
  });

  // ---------- guide ----------
  const guide = $('#guide');
  $('#btnGuide').addEventListener('click', () => { $('#guideBody').innerHTML = SC.renderGuide(theme()); guide.hidden = false; });
  document.querySelectorAll('.modal').forEach((m) => {
    m.addEventListener('click', (e) => { if (e.target === m || e.target.closest('[data-close]')) m.hidden = true; });
  });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') document.querySelectorAll('.modal').forEach((m) => { m.hidden = true; }); });

  // ---------- préférences ----------
  $('#btnTheme').addEventListener('click', () => {
    prefs.theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    savePrefs();
    applyTheme();
    renderList();
    refresh();
  });
  document.querySelectorAll('[data-color]').forEach((b) => b.addEventListener('click', () => {
    prefs.mono = b.dataset.color === 'mono';
    savePrefs();
    document.querySelectorAll('[data-color]').forEach((x) => x.classList.toggle('on', x === b));
    renderList();
    refresh();
  }));
  document.querySelectorAll('[data-num]').forEach((b) => b.addEventListener('click', () => {
    prefs.numerals = b.dataset.num;
    savePrefs();
    document.querySelectorAll('[data-num]').forEach((x) => x.classList.toggle('on', x === b));
    renderList();
    refresh();
  }));

  // ---------- liste : clic / clavier ----------
  listEl.addEventListener('click', (e) => { const li = e.target.closest('li[data-key]'); if (li) selectKey(li.dataset.key); });
  listEl.addEventListener('keydown', (e) => {
    const li = e.target.closest('li[data-key]');
    if (!li) return;
    if (e.key === 'Enter') selectKey(li.dataset.key);
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      let n = e.key === 'ArrowDown' ? li.nextElementSibling : li.previousElementSibling;
      while (n && !n.dataset.key) n = e.key === 'ArrowDown' ? n.nextElementSibling : n.previousElementSibling;
      if (n) { n.focus(); selectKey(n.dataset.key); }
    }
  });
  let qTimer = null;
  $('#q').addEventListener('input', () => { clearTimeout(qTimer); qTimer = setTimeout(renderList, 120); });
  $('#fLevel').addEventListener('change', renderList);
  $('#fSchool').addEventListener('change', renderList);

  // ================= DÉMARRAGE =================
  // lien direct : #spell=fireball&edit=1&theme=light&num=arabic&guide=1
  const H = new URLSearchParams(location.hash.slice(1));
  if (H.get('theme')) prefs.theme = H.get('theme');
  if (H.get('num')) prefs.numerals = H.get('num');
  if (H.get('spell')) { prefs.last = 'dnd:' + H.get('spell'); prefs.lastV = +H.get('v') || 0; }
  applyTheme();
  const schoolOpts = M.SCHOOLS.map((s) => `<option value="${s}">${SC.SCHOOL_FR[s]}</option>`).join('');
  $('#fSchool').insertAdjacentHTML('beforeend', schoolOpts);
  $('#importForm select[name=school]').innerHTML = schoolOpts;
  document.querySelectorAll('[data-num]').forEach((x) => x.classList.toggle('on', x.dataset.num === prefs.numerals));
  document.querySelectorAll('[data-color]').forEach((x) => x.classList.toggle('on', (x.dataset.color === 'mono') === !!prefs.mono));
  renderList();
  const start = prefs.last && (prefs.last.startsWith('custom:') ? custom.some((c) => 'custom:' + c.id === prefs.last) : recById.has(prefs.last.slice(4))) ? prefs.last : 'dnd:' + ((RAW.find((r) => r.name === 'Fireball') || RAW[0]).id);
  selectKey(start, start === prefs.last ? prefs.lastV || 0 : 0);
  buildCandidates(renderMatches);
  if (H.get('edit')) setEditing(true);
  if (H.get('guide')) $('#btnGuide').click();
  window.addEventListener('hashchange', () => {
    const h = new URLSearchParams(location.hash.slice(1));
    if (h.get('spell') && recById.has(h.get('spell'))) selectKey('dnd:' + h.get('spell'));
  });
})();

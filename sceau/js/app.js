/* Sceau — application : liste (gauche), figure (milieu), lecture (droite). */
(function () {
  'use strict';
  const SC = window.SC;
  const M = SC.model;
  const RAW = window.SCEAU_SPELLS || [];
  const $ = (s) => document.querySelector(s);
  const LS_CUSTOM = 'sceau.custom.v1';
  const LS_PREFS = 'sceau.prefs.v1';

  // ---------- stockage local (protégé : navigation privée, etc.) ----------
  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } },
  };
  const prefs = Object.assign({ theme: null, numerals: 'cistercian', last: null }, store.get(LS_PREFS, {}));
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
          span.innerHTML = SC.renderSVG(vs[0].ast, { theme: theme(), numerals: prefs.numerals, size: 42 });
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
  function renderFigure() {
    figEl.innerHTML = SC.renderSVG(state.ast, { theme: theme(), numerals: prefs.numerals, title: state.cur ? state.cur.name : 'Sceau' });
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
    $('#brandMark').innerHTML = SC.renderSVG(state.ast, { theme: theme(), numerals: prefs.numerals, size: 40 });
    applyZoom(false);
  }

  // ---------- zoom : un clic sur un cercle l'agrandit ----------
  let zoomRef = null;
  let zoomAnim = null;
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
    let vb = [-500, -500, 1000, 1000];
    if (zoomRef) {
      const c = cellAt(svg, zoomRef);
      if (c) {
        const r = +c.getAttribute('r') * 1.08;
        vb = [+c.getAttribute('cx') - r, +c.getAttribute('cy') - r, 2 * r, 2 * r];
      } else zoomRef = null;
    }
    $('#btnZoomOut').hidden = !zoomRef;
    cancelAnimationFrame(zoomAnim);
    const from = (svg.getAttribute('viewBox') || '-500 -500 1000 1000').split(/\s+/).map(Number);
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
    applyZoom(true);
  }
  $('#btnZoomOut').addEventListener('click', () => { zoomRef = null; applyZoom(true); });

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
  figEl.addEventListener('mouseover', (e) => { const n = e.target.closest('[data-ref]'); highlight(n ? n.dataset.ref : null, 'fig'); });
  figEl.addEventListener('mouseleave', () => highlight(null));
  // clic : zoom sur le cercle (ou, en édition, ouverture du bloc dans l'éditeur) ;
  // double-clic en édition : zoom
  figEl.addEventListener('click', (e) => {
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
    $('#reading').innerHTML = h + '</div>';
  }
  $('#reading').addEventListener('mouseover', (e) => { const l = e.target.closest('.rline'); highlight(l ? l.dataset.hl || l.dataset.ref : null, 'line'); });
  $('#reading').addEventListener('click', (e) => { const l = e.target.closest('.rline'); if (l && /^p(\.|$)/.test(l.dataset.hl || '')) zoomTo(l.dataset.hl); });
  $('#reading').addEventListener('mouseleave', () => highlight(null));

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
  const fileName = () => (state.cur.name || 'sceau').replace(/[^\w\- ]+/g, '').trim().replace(/\s+/g, '_') || 'sceau';
  $('#btnExport').addEventListener('click', (e) => { e.stopPropagation(); $('#exportMenu').hidden = !$('#exportMenu').hidden; });
  document.addEventListener('click', (e) => { if (!e.target.closest('.menu')) $('#exportMenu').hidden = true; });
  $('#exportMenu').addEventListener('click', (e) => {
    const k = e.target.dataset.export;
    if (!k) return;
    $('#exportMenu').hidden = true;
    const svg = SC.renderSVG(state.ast, { theme: theme(), numerals: prefs.numerals, standalone: true, size: 1000, title: state.cur.name });
    if (k === 'svg') download(fileName() + '.svg', 'image/svg+xml', svg);
    if (k === 'json') download(fileName() + '.json', 'application/json', JSON.stringify({ name: state.cur.name, versions: [{ label: state.versions && state.versions[state.vi] ? state.versions[state.vi].label : '', ast: SC.prog.normalize(state.ast) }] }, null, 2));
    if (k === 'all') download('mes_sorts_sceau.json', 'application/json', JSON.stringify(custom, null, 2));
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

/* Star — éditeur. L'en-tête (le cœur) se règle par champs ; le programme se
 * construit par blocs imbriqués, comme du code : chaque bloc peut contenir
 * d'autres blocs, être déplacé, supprimé ou enveloppé dans un autre bloc.
 * Tout est construit à partir du modèle et du lexique. */
(function (root) {
  'use strict';
  const SC = root.SC;
  const M = SC.model;
  const P = SC.prog;
  const LEX = SC.lex;

  const RANGE_G = { self: 'self', touch: 'touch', ft: 'distance', mile: 'mile', sight: 'eye', unlimited: 'infinite', special: 'special' };
  const RANGE_FR = { self: 'personnelle', touch: 'contact', ft: 'pieds', mile: 'miles', sight: 'vue', unlimited: 'illimitée', special: 'particulière' };
  const DUR_G = { instant: 'instant', round: 'round', minute: 'minute', hour: 'hour', day: 'day', year: 'year', dispelled: 'infinite', dispelled_trigger: 'reaction', special: 'special' };
  const DUR_FR = { instant: 'instantanée', round: 'rounds', minute: 'minutes', hour: 'heures', day: 'jours', year: 'ans', dispelled: 'jusqu’à dissipation', dispelled_trigger: 'dissipation ou déclenchement', special: 'particulière' };
  const RCP_FR = { target: 'la cible du bloc', self: 'vous (le lanceur)', against: 'qui agit contre la cible', crowd: 'toutes les créatures' };
  const OP_FR = { '': 'valeur', set: '= devient', minus: '− moins', times: '× fois', half: '½ moitié', upto: '≤ jusqu’à', all: '∞ totalité' };
  const UNIT_FR = { '': '(pieds / unité du sens)', mile: 'miles', round: 'rounds', minute: 'minutes', hour: 'heures', day: 'jours' };
  const DUR_UNIT_FR = { '': '—', round: 'rounds', minute: 'minutes', hour: 'heures', day: 'jours' };
  const TRIG_FR = { attacked: 'attaqué', damaged: 'blessé', spell: 'sort lancé', fall: 'chute', death: 'mort', other: 'autre' };
  const SIZE_FR = { '': '—', T: 'Très petite', S: 'Petite', M: 'Moyenne', L: 'Grande', H: 'Très grande', G: 'Gigantesque' };
  const SPEED_G = { walk: 'speed', fly: 'fly', swim: 'swim', climb: 'climb', burrow: 'burrow' };
  const BLOCK_FR = { effect: 'Effet', scope: 'Portée (pour…)', test: 'Condition (jet)', when: 'Moment (quand…)', seq: 'Suite (dans l’ordre)', all: 'Ensemble', pick: 'Tirage (on lance un dé)', case: 'Issue du tirage (si le dé donne…)' };
  const BLOCK_G = { effect: 'boost', scope: 'crowd', test: 'save', when: 'each', seq: 'move', all: 'or', pick: 'reroll', case: 'yes' };
  const ABIL_FR = Object.fromEntries([['', '—']].concat(M.ABILITIES.map((a) => [a, LEX.abilities[a].fr])));
  const BIND_FR = { targets: 'des cibles', area: 'les créatures d’une zone', self: 'vous (le lanceur)', summoned: 'la créature invoquée' };
  const ENERGIES = LEX.order.filter((id) => LEX.items[id].cat === 'energy');

  const getPath = (o, path) => path.split('.').reduce((a, k) => (a == null ? undefined : a[k]), o);
  function setPath(o, path, val) {
    const ks = path.split('.');
    let cur = o;
    for (let i = 0; i < ks.length - 1; i++) {
      if (cur[ks[i]] == null || typeof cur[ks[i]] !== 'object') cur[ks[i]] = /^\d+$/.test(ks[i + 1]) ? [] : {};
      cur = cur[ks[i]];
    }
    cur[ks[ks.length - 1]] = val;
  }
  function cleanQty(q) {
    if (!q) return null;
    if (q.dice && !(q.dice.n > 0)) delete q.dice;
    if (q.dice && !q.dice.d) q.dice.d = 6;
    if (q.scale) {
      const s = q.scale;
      if (s.dice && !(s.dice.n > 0)) delete s.dice;
      if (s.dice && !s.dice.d) s.dice.d = 6;
      if (!s.kind || (!s.dice && !s.n && !s.times)) delete q.scale;
    }
    for (const k of Object.keys(q)) if (q[k] === '' || q[k] === null || q[k] === undefined || q[k] === false || (q[k] === 0 && !(k === 'n' && q.op === 'set'))) delete q[k];
    return Object.keys(q).length ? q : null;
  }
  function cleanTree(n) {
    P.walk(n, 'p', (x) => {
      // un seuil de caractéristique incomplet (pas de caractéristique ou pas de valeur) n'existe pas
      if (x.t === 'scope' && x.bind && x.bind.abil && !(x.bind.abil.ab && x.bind.abil.n)) x.bind.abil = null;
      if (x.t !== 'effect') return;
      x.qty = cleanQty(x.qty);
      if (x.dur && ((!x.dur.n && !(x.dur.dice && x.dur.dice.n)) || !x.dur.unit)) x.dur = null;
      if (x.entity) {
        const e = x.entity;
        if (e.ac && !e.ac.n) e.ac = null;
        if (e.hp && !e.hp.n) e.hp = null;
        e.attacks = (e.attacks || []).map((a) => Object.assign(a, { dice: a.dice && a.dice.n ? a.dice : null }));
      }
    });
  }

  const Editor = (SC.Editor = {});
  let el = null;
  let get = null;
  let onChange = null;
  let theme = () => SC.themes.light;
  let picker = null; // { node, field, cats }

  const icon = (id, size = 24) => SC.glyphIcon(id, size, theme());
  const J = (v) => SC.esc(JSON.stringify(v));
  const fr = (id) => (LEX.get(id) || {}).fr || id;
  const dieOpts = { '': 'd?', ...Object.fromEntries(M.DICE.map((d) => [String(d), 'd' + d])) };
  const energyOpts = Object.fromEntries(ENERGIES.map((e) => [e, fr(e)]));
  const row = (lab, html, id = '') => `<div class="ed-row"${id ? ` id="${id}"` : ''}><span class="lab">${lab}</span>${html}</div>`;

  // Champs : en-tête (data-h = chemin dans le sort) ou bloc (data-n = chemin du bloc, data-f = champ)
  const A = (node, f) => (node == null ? `data-h="${f}"` : `data-n="${node}" data-f="${f}"`);
  const gbtn = (node, f, val, id, title, on) => `<button type="button" class="gbtn${on ? ' on' : ''}" ${A(node, f)} data-val="${J(val)}" title="${SC.esc(title)}" aria-pressed="${!!on}">${icon(id)}</button>`;
  const tbtn = (node, f, id, title, on) => `<button type="button" class="gbtn${on ? ' on' : ''}" ${A(node, f)} data-toggle="1" title="${SC.esc(title)}" aria-pressed="${!!on}">${icon(id)}</button>`;
  const lbtn = (node, f, item, on) => `<button type="button" class="gbtn${on ? ' on' : ''}" ${A(node, f)} data-item="${SC.esc(item)}" title="${SC.esc(fr(item))}" aria-pressed="${!!on}">${icon(item)}</button>`;
  const num = (node, f, val, title = '', max = 99999) => `<input type="number" ${A(node, f)} data-kind="num" value="${val == null ? '' : val}" min="0" max="${max}" title="${SC.esc(title)}" placeholder="${SC.esc(title)}">`;
  const sel = (node, f, val, opts) => `<select ${A(node, f)} data-kind="sel">${Object.entries(opts).map(([k, v]) => `<option value="${SC.esc(k)}"${String(val == null ? '' : val) === k ? ' selected' : ''}>${SC.esc(v)}</option>`).join('')}</select>`;
  const chk = (node, f, val, label) => `<label><input type="checkbox" ${A(node, f)} data-kind="chk"${val ? ' checked' : ''}> ${label}</label>`;
  const txt = (node, f, val, title = '') => `<input type="text" size="5" ${A(node, f)} data-kind="txt" value="${SC.esc(val == null ? '' : val)}" placeholder="${SC.esc(title)}">`;

  function catalog(cats) {
    const groups = [];
    for (const cat of cats) {
      if (cat === 'roll') {
        const rolls = ['attack', 'attack:melee', 'attack:ranged', 'save', 'check'];
        for (const a of M.ABILITIES) rolls.push('save:' + a, 'check:' + a, 'score:' + a);
        groups.push(['Jets', rolls]);
      } else if (cat === 'other') groups.push(['Autres', ['action', 'bonus', 'reaction', 'self', 'eye', 'V', 'teleport', 'enter', 'fall', 'sound', 'sphere', 'cube', 'wall']]);
      else groups.push([LEX.cats[cat].fr, LEX.order.filter((id) => LEX.items[id].cat === cat && !LEX.items[id].hidden)]);
    }
    return groups;
  }
  function chips(node, f, list, cats) {
    let h = (list || []).map((o, k) => `<span class="obj">${icon(o, 22)}${SC.esc(fr(o))}<button type="button" data-act="delitem" data-n="${node}" data-f="${f}" data-k="${k}" title="Retirer">×</button></span>`).join('');
    const open = picker && picker.node === node && picker.f === f;
    h += ` <button type="button" class="small" data-act="pick" data-n="${node}" data-f="${f}">${open ? 'Fermer' : '+ ajouter'}</button>`;
    let out = `<div class="objs">${h}</div>`;
    if (open) {
      out += '<div class="picker">';
      for (const [title, ids] of catalog(cats)) out += `<h5>${SC.esc(title)}</h5><div class="pal">${ids.map((id) => `<button type="button" class="gbtn" data-act="additem" data-n="${node}" data-f="${f}" data-id="${SC.esc(id)}" title="${SC.esc(fr(id))}">${icon(id)}</button>`).join('')}</div>`;
      out += '</div>';
    }
    return out;
  }
  function qtyRows(node, f, q) {
    q = q || {};
    return row('Quantité', `<div class="qty">
      ${num(node, f + '.times', q.times, 'exemplaires', 99)}×
      ${num(node, f + '.dice.n', q.dice && q.dice.n, 'dés', 99)}${sel(node, f + '.dice.d', q.dice && q.dice.d, dieOpts)}
      ${sel(node, f + '.op', q.op || '', OP_FR)} ${num(node, f + '.n', q.n, 'valeur')}
      + ${num(node, f + '.bonus', q.bonus, 'bonus', 99)}
      ${chk(node, f + '.mod', q.mod, '+ mod.')} ${chk(node, f + '.lvl', q.lvl, '+ niveau')}
      ${sel(node, f + '.unit', q.unit || '', UNIT_FR)} ${icon('dim', 18)}${num(node, f + '.n2', q.n2, 'lumière faible', 999)}</div>`);
  }

  function entityRows(node, e) {
    const f = 'entity';
    const crv = e.cr ? (e.cr.b ? `${e.cr.a}/${e.cr.b}` : String(e.cr.n)) : '';
    let h = row('Créature', `nombre ${num(node, f + '.count', e.count, 'nombre', 99)} FP ≤ ${txt(node, f + '.cr', crv, '2 ou 1/4')} taille ${sel(node, f + '.size', e.size || '', SIZE_FR)}`);
    h += row('Plan d’origine', `<div class="pal"><button type="button" class="gbtn${!e.plane ? ' on' : ''}" data-n="${node}" data-f="${f}.plane" data-val="null"><span class="txt">aucun</span></button>${M.PLANES.map((pl) => gbtn(node, f + '.plane', pl, pl, fr(pl), e.plane === pl)).join('')}</div>`);
    h += row('Défense', `${icon('ac', 20)} ${num(node, f + '.ac.n', e.ac && e.ac.n, 'CA', 40)} ${chk(node, f + '.ac.lvl', e.ac && e.ac.lvl, '+ niveau')}
      ${icon('hp', 20)} ${num(node, f + '.hp.n', e.hp && e.hp.n, 'PV', 999)}`);
    h += row('Vitesses & sens', Object.entries(SPEED_G).map(([k, g]) => `${icon(g, 20)}${num(node, f + '.speed.' + k, e.speed && e.speed[k], k, 300)}`).join(' ')
      + ` ${icon('darkvision', 20)}${num(node, f + '.senses.darkvision', e.senses && e.senses.darkvision, 'vision dans le noir', 300)} ${icon('telepathy', 20)}${num(node, f + '.senses.telepathy', e.senses && e.senses.telepathy, 'télépathie', 300)}`);
    h += row('Attaques multiples', sel(node, f + '.multi', e.multi == null ? '' : String(e.multi), { '': 'une', half: 'moitié du niveau du sort', 2: '2', 3: '3' }));
    (e.attacks || []).forEach((a, k) => {
      const F = `${f}.attacks.${k}`;
      h += row(`Attaque ${k + 1}`, `${sel(node, F + '.kind', a.kind, { melee: 'corps à corps', ranged: 'à distance' })} portée ${num(node, F + '.range', a.range, 'pieds', 600)}
        ${num(node, F + '.dice.n', a.dice && a.dice.n, 'dés', 20)}${sel(node, F + '.dice.d', a.dice && a.dice.d, dieOpts)} + ${num(node, F + '.bonus', a.bonus, 'bonus', 20)} ${chk(node, F + '.lvl', a.lvl, '+ niveau')}
        ${sel(node, F + '.type', a.type, energyOpts)} <button type="button" class="small danger" data-act="delitem" data-n="${node}" data-f="${f}.attacks" data-k="${k}">✕</button>`);
    });
    h += row('', `<button type="button" class="small" data-act="addattack" data-n="${node}">+ attaque</button> <button type="button" class="small" data-act="addtrait" data-n="${node}">+ capacité</button>`);
    h += row('Résistances', chips(node, f + '.resist', e.resist, ['energy']));
    h += row('Immunités', chips(node, f + '.immune', e.immune, ['energy']));
    h += row('États immunisés', chips(node, f + '.condImmune', e.condImmune, ['cond']));
    (e.traits || []).forEach((t, k) => {
      const F = `${f}.traits.${k}`;
      h += row(`Capacité ${k + 1}`, `${sel(node, F + '.verb', t.verb, Object.fromEntries(M.VERBS.map((v) => [v, fr(v)])))} ${chips(node, F + '.objects', t.objects, ['energy', 'cond', 'stat', 'being', 'thing', 'roll', 'other'])}
        ${num(node, F + '.qty.n', t.qty && t.qty.n, 'valeur', 999)} <button type="button" class="small danger" data-act="delitem" data-n="${node}" data-f="${f}.traits" data-k="${k}">✕</button>`);
    });
    return h;
  }

  function bindRows(node, b) {
    const f = 'bind';
    let h = row('Pour', `<div class="pal">${P.BIND_KINDS.map((k) => `<button type="button" class="gbtn${b.kind === k ? ' on' : ''}" data-act="bindkind" data-n="${node}" data-k="${k}" title="${SC.esc(BIND_FR[k])}">${icon({ targets: 'creature', area: 'sphere', self: 'self', summoned: 'summon' }[k])}</button>`).join('')}</div>`);
    if (b.kind === 'self' || b.kind === 'summoned') return h;
    h += row('Qui', `<div class="pal">${M.TARGET_KINDS.filter((k) => k !== 'self').map((k) => gbtn(node, f + '.who', k, k, fr(k), b.who === k)).join('')}</div>`);
    h += row('Nombre & filtres', `${tbtn(node, f + '.all', 'crowd', 'Chaque (toutes)', b.all)} ${b.all ? '' : tbtn(node, f + '.upTo', 'upto', 'Jusqu’à', b.upTo) + ' ' + num(node, f + '.count', b.count, 'nombre', 99)}
      ${M.FILTERS.map((x) => lbtn(node, f + '.filters', x, (b.filters || []).includes(x))).join('')}`);
    h += row('Restrictions', `taille ≤ ${sel(node, f + '.maxSize', b.maxSize || '', SIZE_FR)} ${icon('hp', 18)} ≤ ${num(node, f + '.maxHp', b.maxHp, 'PV max', 999)} ${icon('spread', 18)} ${num(node, f + '.spread', b.spread, 'écart max', 999)}`);
    h += row('Sans effet sur', `<div class="pal">${M.EXCEPT_KINDS.map((k) => lbtn(node, f + '.except', k, (b.except || []).includes(k))).join('')}</div>`);
    // seuil de caractéristique : INT = < 4 (« sauf » = la caractéristique barrée)
    const ab = b.abil || {};
    h += row('Caractéristique', `${sel(node, f + '.abil.ab', ab.ab || '', ABIL_FR)} ${sel(node, f + '.abil.op', ab.op || 'le', { le: '= < ou moins', ge: '= > ou plus' })} ${num(node, f + '.abil.n', ab.n, 'valeur', 30)} ${chk(node, f + '.abil.neg', ab.neg, 'sauf (barrée)')}`);
    if (b.kind === 'area') {
      const a = b.area || {};
      h += row('Zone', `<div class="pal">${M.AREA_SHAPES.map((s) => gbtn(node, f + '.area.shape', s, s, fr(s), a.shape === s)).join('')}</div>`);
      h += row('Origine & taille', `<div class="pal">${M.ORIGINS.map((o) => gbtn(node, f + '.area.origin', o, o, { point: 'centrée sur un point', self: 'sur vous / depuis vous', creature: 'sur une créature' }[o], a.origin === o)).join('')}</div>
        ${tbtn(node, f + '.area.mobile', 'follow', 'La zone vous suit', a.mobile)}
        ${num(node, f + '.area.size', a.size, 'dimension')} ↔ ${num(node, f + '.area.size2', a.size2, a.shape === 'wall' ? 'épaisseur' : 'largeur', 9999)} ↕ ${num(node, f + '.area.size3', a.size3, 'hauteur', 9999)}`);
    }
    return h;
  }

  function rollRows(node, r) {
    // une condition « si … » sur un fait : lue telle quelle (elle vient du texte du sort)
    if (r.kind === 'if') return row('Condition', `<span>${icon('yes', 16)} ${SC.esc(SC.predText(r.pred))}</span>`);
    let h = row('Jet', `<div class="pal">${['save', 'attack', 'check'].map((k) => gbtn(node, 'roll.kind', k, { save: 'save', attack: 'attack', check: 'check' }[k], { save: 'sauvegarde', attack: 'attaque', check: 'test' }[k], r.kind === k)).join('')}</div>
      ${r.kind === 'attack' ? `<div class="pal">${['melee', 'ranged'].map((k) => gbtn(node, 'roll.attack', k, 'attack:' + k, LEX.attackKinds[k].fr, r.attack === k)).join('')}</div>` : `<div class="pal">${M.ABILITIES.map((ab) => gbtn(node, 'roll.ability', ab, r.kind + ':' + ab, LEX.abilities[ab].fr, r.ability === ab)).join('')}</div>`}`);
    h += row(`${icon('advantage', 16)} pour`, `<div class="pal">${M.EXCEPT_KINDS.map((k) => lbtn(node, 'roll.adv', k, (r.adv || []).includes(k))).join('')}</div>`);
    h += row(`${icon('disadvantage', 16)} pour`, `<div class="pal">${M.EXCEPT_KINDS.map((k) => lbtn(node, 'roll.dis', k, (r.dis || []).includes(k))).join('')}</div>`);
    return h;
  }

  const addBar = (node, list) => `<div class="addbar">${['effect', 'scope', 'test', 'when', 'pick', 'seq'].map((t) => `<button type="button" class="small" data-act="add" data-n="${node}" data-list="${list}" data-t="${t}" title="Ajouter : ${SC.esc(BLOCK_FR[t])}">${icon(BLOCK_G[t], 16)} + ${SC.esc(BLOCK_FR[t].split(' ')[0].toLowerCase())}</button>`).join('')}</div>`;

  function nodeCard(n, path) {
    const isRoot = path === 'p';
    let h = `<div class="node node-${n.t}" id="ed-${path.replace(/\./g, '-')}">`;
    h += `<div class="node-head"><b>${icon(BLOCK_G[n.t], 18)} ${SC.esc(BLOCK_FR[n.t])}</b><span>`;
    if (!isRoot) {
      h += `<button type="button" class="small" data-act="up" data-n="${path}" title="Monter">↑</button> `;
      h += `<button type="button" class="small" data-act="down" data-n="${path}" title="Descendre">↓</button> `;
    }
    h += `<select data-act="wrap" data-n="${path}" title="Envelopper ce bloc dans un autre"><option value="">envelopper dans…</option>${['scope', 'test', 'when', 'seq'].map((t) => `<option value="${t}">${SC.esc(BLOCK_FR[t])}</option>`).join('')}</select> `;
    if (!isRoot) h += `<button type="button" class="small danger" data-act="del" data-n="${path}" title="Supprimer le bloc">✕</button>`;
    h += '</span></div>';
    if (n.t === 'effect') {
      h += row('Verbe', `<div class="pal">${M.VERBS.map((v) => gbtn(path, 'verb', v, v, fr(v), n.verb === v)).join('')}</div>`);
      h += row('Objet(s)', chips(path, 'objects', n.objects, ['energy', 'cond', 'stat', 'being', 'thing', 'plane', 'roll', 'other']));
      h += qtyRows(path, 'qty', n.qty);
      h += row('Durée propre', `${num(path, 'dur.n', n.dur && n.dur.n, 'durée', 999)} ${sel(path, 'dur.unit', (n.dur && n.dur.unit) || '', DUR_UNIT_FR)}`);
      h += row('Pour qui', sel(path, 'recipient', n.recipient || 'target', RCP_FR));
      if (n.verb === 'summon') h += n.entity ? entityRows(path, n.entity) : row('Créature', `<button type="button" class="small" data-act="addentity" data-n="${path}">+ fiche de la créature</button>`);
    } else if (n.t === 'scope') {
      h += bindRows(path, n.bind || {});
    } else if (n.t === 'when') {
      h += row('Quand', sel(path, 'on', n.on, SC.WHEN_FR));
      if (n.on === 'moves') h += row('Précision', `${chk(path, 'arg.willing', n.arg && n.arg.willing, 'volontairement')} au moins ${num(path, 'arg.n', n.arg && n.arg.n, 'pieds', 999)} pieds · tous les ${num(path, 'arg.per', n.arg && n.arg.per, 'pieds', 999)} pieds`);
    } else if (n.t === 'pick') {
      const d = n.die || { n: 1, d: 6 };
      h += row('Dé', `${num(path, 'die.n', d.n, 'nombre de dés', 20)} ${sel(path, 'die.d', String(d.d), Object.fromEntries([4, 6, 8, 10, 12, 20, 100].map((x) => [String(x), 'd' + x])))}`);
    } else if (n.t === 'case') {
      h += row('Si le dé donne', `de ${num(path, 'lo', n.lo, 'de', 100)} à ${num(path, 'hi', n.hi, 'à', 100)}`);
    } else if (n.t === 'test') {
      h += rollRows(path, n.roll || {});
      const r = n.roll || {};
      for (const [key, pre, win] of SC.branchOrder(r)) {
        const lab = r.kind === 'if' ? (win ? 'Si oui' : 'Sinon') : r.kind === 'attack' ? (win ? 'Si l’attaque touche' : 'Si l’attaque rate') : win ? 'Si la cible échoue' : 'Si la cible réussit';
        h += `<div class="branch">${icon(SC.branchGlyph(r, win), 18)} <b>${lab}</b>`;
        (n[key] || []).forEach((k, i) => { h += nodeCard(k, path + pre + i); });
        h += addBar(path, key) + '</div>';
      }
    }
    if (n.t !== 'effect' && n.t !== 'test') {
      (n.children || []).forEach((k, i) => { h += nodeCard(k, path + '.' + i); });
      // un tirage ne contient que ses issues
      h += n.t === 'pick' ? `<div class="addbar"><button type="button" class="small" data-act="add" data-n="${path}" data-list="children" data-t="case">${icon('yes', 16)} + issue</button></div>` : addBar(path, 'children');
    }
    return h + '</div>';
  }

  function render() {
    const sp = get();
    let h = '';
    h += '<section class="ed-sec" id="ed-crown"><h3>Cœur — l’incantation</h3>';
    h += row('Niveau', `<div class="pal">${[0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<button type="button" class="gbtn${sp.level === n ? ' on' : ''}" data-h="level" data-val="${n}"><span class="txt">${n}</span></button>`).join('')}</div>`, 'ed-level');
    let cast = `<div class="pal">${M.CAST_UNITS.map((u) => gbtn(null, 'casting.unit', u, u, fr(u), sp.casting.unit === u)).join('')}</div> × ${num(null, 'casting.n', sp.casting.n, '', 99)}`;
    cast += ' ' + tbtn(null, 'casting.ritual', 'ritual', 'Rituel', sp.casting.ritual);
    if (sp.casting.unit === 'reaction') cast += ' déclencheur ' + sel(null, 'casting.trigger', sp.casting.trigger || 'other', TRIG_FR);
    h += row('Incantation', cast, 'ed-casting');
    const cp = sp.components;
    h += row('Composantes', `${tbtn(null, 'components.v', 'V', 'Verbale', cp.v)}${tbtn(null, 'components.s', 'S', 'Somatique', cp.s)}${tbtn(null, 'components.m', 'M', 'Matérielle', cp.m)}
      ${cp.m ? tbtn(null, 'components.consumed', 'Mc', 'Consommée', cp.consumed) + ' coût ' + num(null, 'components.cost', cp.cost, 'po', 999999) + ' po' : ''}`, 'ed-components');
    h += row('Portée', `<div class="pal">${M.RANGE_KINDS.map((k) => gbtn(null, 'range.kind', k, RANGE_G[k], RANGE_FR[k], sp.range.kind === k)).join('')}</div> ${['ft', 'mile'].includes(sp.range.kind) ? num(null, 'range.n', sp.range.n) : ''}`, 'ed-range');
    h += row('Durée', `${tbtn(null, 'duration.concentration', 'concentration', 'Concentration', sp.duration.concentration)}<div class="pal">${M.DURATION_KINDS.map((k) => gbtn(null, 'duration.kind', k, DUR_G[k], DUR_FR[k], sp.duration.kind === k)).join('')}</div> ${['round', 'minute', 'hour', 'day', 'year'].includes(sp.duration.kind) ? num(null, 'duration.n', sp.duration.n, '', 999) : ''}`, 'ed-duration');
    h += '</section>';
    h += `<section class="ed-sec" id="ed-prog"><h3>Programme — les blocs du sort</h3><p class="hint">Chaque bloc peut contenir d’autres blocs. « Envelopper dans… » place le bloc à l’intérieur d’une portée, d’une condition, d’un moment ou d’une suite.</p>${nodeCard(sp.program, 'p')}${sp.program.t === 'effect' ? addBar('p', 'children') : ''}</section>`;
    el.innerHTML = h;
  }

  function commit(fn) {
    const sp = SC.clone(get());
    fn(sp);
    cleanTree(sp.program);
    onChange(sp);
    render();
  }
  // cible d'un champ : l'en-tête du sort ou un bloc du programme
  const target = (sp, t) => (t.dataset.n ? P.get(sp.program, t.dataset.n) : sp);
  const field = (t) => t.dataset.f || t.dataset.h;

  function bind() {
    el.addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b || !el.contains(b)) return;
      const act = b.dataset.act;
      if (!act) {
        if (b.dataset.val !== undefined) return commit((sp) => setPath(target(sp, b), field(b), JSON.parse(b.dataset.val)));
        if (b.dataset.toggle) return commit((sp) => { const o = target(sp, b); const f = field(b); setPath(o, f, !getPath(o, f)); if (f === 'bind.all' && getPath(o, f)) { o.bind.count = 0; o.bind.upTo = false; } });
        if (b.dataset.item) {
          return commit((sp) => {
            const o = target(sp, b);
            const list = getPath(o, field(b)) || [];
            const k = list.indexOf(b.dataset.item);
            if (k >= 0) list.splice(k, 1); else list.push(b.dataset.item);
            setPath(o, field(b), list);
          });
        }
        return;
      }
      const node = b.dataset.n;
      if (act === 'upcast') return commit((sp) => { sp.upcast = sp.upcast ? null : 'special'; });
      if (act === 'pick') { picker = picker && picker.node === node && picker.f === b.dataset.f ? null : { node, f: b.dataset.f }; return render(); }
      if (act === 'additem') return commit((sp) => { const o = P.get(sp.program, node); const l = getPath(o, b.dataset.f) || []; if (!l.includes(b.dataset.id)) l.push(b.dataset.id); setPath(o, b.dataset.f, l); });
      if (act === 'delitem') return commit((sp) => { const o = P.get(sp.program, node); const l = getPath(o, b.dataset.f) || []; l.splice(+b.dataset.k, 1); setPath(o, b.dataset.f, l); });
      if (act === 'addentity') return commit((sp) => { P.get(sp.program, node).entity = M.blankEntity(); });
      if (act === 'addattack') return commit((sp) => { const e = P.get(sp.program, node).entity; e.attacks = (e.attacks || []).concat([{ kind: 'melee', range: 5, dice: { n: 1, d: 8 }, bonus: 0, lvl: true, type: 'bludgeoning' }]); });
      if (act === 'addtrait') return commit((sp) => { const e = P.get(sp.program, node).entity; e.traits = (e.traits || []).concat([{ verb: 'advantage', objects: ['attack'] }]); });
      if (act === 'bindkind') {
        return commit((sp) => {
          const o = P.get(sp.program, node);
          const k = b.dataset.k;
          o.bind = Object.assign(P.blank('scope').bind, o.bind, { kind: k });
          if (k === 'area' && !o.bind.area) { o.bind.area = { shape: 'sphere', size: 20, origin: 'point' }; o.bind.all = true; }
          if (k !== 'area') o.bind.area = null;
        });
      }
      if (act === 'add') {
        return commit((sp) => {
          const o = P.get(sp.program, node);
          const nb = P.blank(b.dataset.t);
          if (o.t === 'effect') {
            // ajouter à côté d'un effet racine : la racine devient un ensemble
            sp.program = { t: 'all', children: [o, nb] };
            return;
          }
          (o[b.dataset.list] = o[b.dataset.list] || []).push(nb);
        });
      }
      if (act === 'del') return commit((sp) => { const pl = P.parentList(sp.program, node); if (pl) pl.list.splice(pl.i, 1); });
      if (act === 'up' || act === 'down') {
        return commit((sp) => {
          const pl = P.parentList(sp.program, node);
          if (!pl) return;
          const j = pl.i + (act === 'up' ? -1 : 1);
          if (j < 0 || j >= pl.list.length) return;
          [pl.list[pl.i], pl.list[j]] = [pl.list[j], pl.list[pl.i]];
        });
      }
    });
    el.addEventListener('change', (e) => {
      const t = e.target;
      if (t.dataset.act === 'wrap') {
        const kind = t.value;
        if (!kind) return;
        const node = t.dataset.n;
        return commit((sp) => {
          const box = P.blank(kind);
          const cur = P.get(sp.program, node);
          if (kind === 'test') box.win = [cur]; else box.children = [cur];
          if (node === 'p') sp.program = box;
          else { const pl = P.parentList(sp.program, node); pl.list[pl.i] = box; }
        });
      }
      const kind = t.dataset.kind;
      if (!kind) return;
      const f = field(t);
      if (kind === 'num') {
        const v = t.value === '' ? null : Math.max(0, parseInt(t.value, 10) || 0);
        return commit((sp) => setPath(target(sp, t), f, v));
      }
      if (kind === 'txt') {
        // FP : « 2 » ou « 1/4 »
        const m = t.value.trim().match(/^(\d+)(?:\s*\/\s*(\d+))?$/);
        return commit((sp) => setPath(target(sp, t), f, m ? (m[2] ? { a: +m[1], b: +m[2] } : { n: +m[1] }) : null));
      }
      if (kind === 'sel') {
        let v = t.value;
        if (/\.d$/.test(f) || /\.multi$/.test(f)) v = v === '' ? null : v === 'half' ? 'half' : +v;
        if (v === '') v = null;
        return commit((sp) => setPath(target(sp, t), f, v));
      }
      if (kind === 'chk') return commit((sp) => setPath(target(sp, t), f, t.checked));
    });
  }

  Editor.mount = function mount(container, getter, changed, opts = {}) {
    el = container;
    get = getter;
    onChange = changed;
    if (opts.theme) theme = opts.theme;
    bind();
  };
  Editor.render = () => { if (el && !el.hidden) render(); };
  // amène l'éditeur sur le bloc cliqué dans la figure
  Editor.focus = function focus(ref) {
    if (!el || !ref) return;
    let id = null;
    if (/^p(\.|$)/.test(ref)) {
      // remonte jusqu'au chemin d'un bloc existant
      const segs = ref.split('.');
      for (let k = segs.length; k > 0; k--) {
        const cand = el.querySelector('#ed-' + segs.slice(0, k).join('-'));
        if (cand) { id = cand.id; break; }
      }
    } else if (/^crown\.level/.test(ref)) id = 'ed-level';
    else if (/^crown\.(casting|ritual|upcast)/.test(ref)) id = 'ed-casting';
    else if (/^crown\.components/.test(ref)) id = 'ed-components';
    else if (/^crown\.range/.test(ref)) id = 'ed-range';
    else if (/^crown\.duration/.test(ref)) id = 'ed-duration';
    const node = id && el.querySelector('#' + id);
    if (!node) return;
    node.scrollIntoView({ behavior: 'smooth', block: 'center' });
    node.classList.remove('flash');
    void node.offsetWidth;
    node.classList.add('flash');
  };
})(typeof window !== 'undefined' ? window : globalThis);

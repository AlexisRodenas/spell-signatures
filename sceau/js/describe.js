/* Sceau — lecture : arbre du sort → description en français.
 * La description ne lit QUE l'arbre (donc la figure), jamais le texte du sort.
 * Chaque ligne porte la référence de la partie de la figure qu'elle décrit.
 */
(function (root) {
  'use strict';
  const SC = root.SC;
  const LEX = SC.lex;
  const M = SC.model;

  const SCHOOL_FR = { abjuration: 'Abjuration', conjuration: 'Invocation', divination: 'Divination', enchantment: 'Enchantement', evocation: 'Évocation', illusion: 'Illusion', necromancy: 'Nécromancie', transmutation: 'Transmutation' };
  SC.SCHOOL_FR = SCHOOL_FR;
  const UNIT_FR = { action: ['action', 'actions'], bonus: ['action bonus', 'actions bonus'], reaction: ['réaction', 'réactions'], minute: ['minute', 'minutes'], hour: ['heure', 'heures'], round: ['round', 'rounds'], day: ['jour', 'jours'], year: ['an', 'ans'] };
  const TRIGGER_FR = { attacked: 'quand vous êtes la cible d’une attaque', damaged: 'quand vous subissez des dégâts', spell: 'quand une créature lance un sort', fall: 'quand une créature tombe', death: 'quand une créature meurt', other: 'déclencheur particulier' };
  const KIND_FR = { creature: ['créature', 'créatures'], humanoid: ['humanoïde', 'humanoïdes'], beast: ['bête', 'bêtes'], undead: ['mort-vivant', 'morts-vivants'], plant: ['plante', 'plantes'], fiend: ['fiélon', 'fiélons'], celestial: ['céleste', 'célestes'], fey: ['fée', 'fées'], elemental: ['élémentaire', 'élémentaires'], construct: ['créature artificielle', 'créatures artificielles'], dragon: ['dragon', 'dragons'], giant: ['géant', 'géants'], corpse: ['créature morte', 'créatures mortes'], object: ['objet', 'objets'], weapon: ['arme', 'armes'], point: ['point de l’espace', 'points'], ooze: ['vase', 'vases'], aberration: ['aberration', 'aberrations'], monstrosity: ['monstruosité', 'monstruosités'], spirit: ['esprit', 'esprits'], steed: ['monture', 'montures'] };
  const SHAPE_FR = { sphere: 'sphère', cube: 'cube', cone: 'cône', line: 'ligne', cylinder: 'cylindre', square: 'surface carrée', wall: 'mur' };
  const SIZE_FR = { T: 'Très petite', S: 'Petite', M: 'Moyenne', L: 'Grande', H: 'Très grande', G: 'Gigantesque' };
  const SPEED_FR = { walk: 'marche', fly: 'vol', swim: 'nage', climb: 'escalade', burrow: 'creusement' };
  const ORDINAL = (n) => (n === 1 ? '1er' : n + 'e');
  // « dégâts … » au pluriel correct
  const DMG_FR = { acid: 'd’acide', bludgeoning: 'contondants', cold: 'de froid', fire: 'de feu', force: 'de force', lightning: 'de foudre', necrotic: 'nécrotiques', piercing: 'perforants', poison: 'de poison', psychic: 'psychiques', radiant: 'radiants', slashing: 'tranchants', thunder: 'de tonnerre', damage: 'd’un type variable' };
  const dmg = (ids, op) => join(ids.map((k) => DMG_FR[k] || k), op);

  const plural = (u, n) => (UNIT_FR[u] ? UNIT_FR[u][n > 1 ? 1 : 0] : u);
  const label = (id) => {
    const it = LEX.get(id);
    return it ? it.fr : id;
  };
  const kindFr = (k, n = 1) => (KIND_FR[k] ? KIND_FR[k][n > 1 ? 1 : 0] : label(k));
  const join = (arr, op) => {
    if (arr.length <= 1) return arr.join('');
    return arr.slice(0, -1).join(', ') + (op === 'or' ? ' ou ' : ' et ') + arr[arr.length - 1];
  };
  const dice = (d) => `${d.n}d${d.d}`;
  const cr = (c) => (!c ? '' : c.b ? `${c.a}/${c.b}` : String(c.n));

  function qtyText(q) {
    if (!q) return '';
    const parts = [];
    if (q.times && (q.times > 1 || (q.scale && q.scale.times))) parts.push(`${q.times} ×`);
    if (q.op === 'set') parts.push('=');
    if (q.op === 'minus') parts.push('−');
    if (q.op === 'times') parts.push('×');
    if (q.op === 'upto') parts.push('jusqu’à');
    let core = '';
    if (q.dice) core += dice(q.dice);
    if (q.n != null && q.op !== 'half' && q.op !== 'all') core += (core ? ' + ' : '') + q.n;
    if (q.bonus) core += ` + ${q.bonus}`;
    if (q.mod) core += (core ? ' + ' : '') + 'votre modificateur d’incantation';
    if (q.lvl) core += (core ? ' + ' : '') + 'le niveau du sort';
    if (core) parts.push(q.op === 'half' ? 'la moitié de ' + core : core);
    if (q.op === 'half' && !core) parts.push('de moitié');
    if (q.op === 'all') parts.push('en totalité');
    if (q.n2) parts.push(`(+ ${q.n2} de lumière faible)`);
    if (q.unit && UNIT_FR[q.unit]) parts.push(plural(q.unit, q.n || 1));
    if (q.unit === 'mile') parts.push('miles');
    return parts.join(' ');
  }
  function scaleText(q, sp) {
    if (!q || !q.scale) return '';
    const s = q.scale;
    const inc = [s.dice ? '+' + dice(s.dice) : '', s.n ? '+' + s.n : '', s.times ? `+${s.times} exemplaire` : ''].filter(Boolean).join(' ');
    return s.kind === 'char' ? ` (${inc} aux niveaux 5, 11 et 17 du personnage)` : ` (${inc} par niveau d’emplacement au-delà du ${ORDINAL(sp.level || 1)})`;
  }

  // ---------- phrase d'une clause ----------
  function clauseSentence(c, sp) {
    const objs = c.objects.map(label);
    const O = join(objs, c.op);
    const Q = qtyText(c.qty);
    const energies = c.objects.length && c.objects.every((o) => (LEX.get(o) || {}).cat === 'energy');
    const has = (id) => c.objects.includes(id);
    let s;
    switch (c.verb) {
      case 'inflict':
        if (energies) s = `Inflige ${Q ? Q + ' ' : ''}dégâts ${dmg(c.objects, c.op)}`;
        else if (has('life')) s = 'Tue la cible';
        else s = `Réduit ${O || 'la cible'}${Q ? ' : ' + Q : ''}`;
        break;
      case 'boost':
        if (has('hp')) s = `Rend ${Q ? Q + ' ' : ''}points de vie`;
        else if (has('temphp')) s = `Donne ${Q ? Q + ' ' : ''}points de vie temporaires`;
        else if (has('life')) s = 'Ramène à la vie';
        else if (c.objects.some((o) => /^(action|bonus|reaction)$/.test(o))) s = `Donne une ${O} supplémentaire`;
        else s = `Augmente ${O || 'la cible'}${Q ? ' : ' + Q : ''}`;
        break;
      case 'impose': s = `Impose l’état ${O}${Q ? ' (' + Q + ')' : ''}`; break;
      case 'end': s = `Met fin à : ${O}${Q ? ' (' + Q + ')' : ''}`; break;
      case 'resist': s = energies ? `Résistance aux dégâts ${dmg(c.objects, c.op)}` : `Résistance à ${O}`; break;
      case 'immune': s = energies ? `Immunité aux dégâts ${dmg(c.objects, c.op)}` : `Immunité à l’état ${O}`; break;
      case 'vulnerable': s = `Vulnérabilité aux dégâts ${dmg(c.objects, c.op)}`; break;
      case 'advantage': s = `Avantage : ${O}`; break;
      case 'disadvantage': s = `Désavantage : ${O}`; break;
      case 'prevent': s = `Empêche : ${O}${Q ? ' (' + Q + ')' : ''}`; break;
      case 'push': s = `Repousse ${O || 'la cible'}${Q ? ' de ' + Q + ' pieds' : ''}`; break;
      case 'pull': s = `Attire ${O || 'la cible'}${Q ? ' de ' + Q + ' pieds' : ''}`; break;
      case 'teleport': s = `Téléporte ${O || 'la cible'}${Q ? ' ' + Q + (c.qty && c.qty.unit === 'mile' ? '' : ' pieds') : ''}`; break;
      case 'move': s = `Déplace : ${O || 'la cible'}${Q ? ' ' + Q + ' pieds' : ''}`; break;
      case 'summon': {
        const e = c.entity || {};
        const n = e.count || 1;
        s = `Fait apparaître : ${n > 1 ? n + ' × ' : ''}${c.objects.map((o) => kindFr(o, n)).join(' ')}`;
        if (e.size) s += ` de taille ${SIZE_FR[e.size].toLowerCase()}`;
        if (e.cr) s += `, FP ${cr(e.cr)} ou moins`;
        s += e.plane ? ` — venue de : ${label(e.plane)}` : '';
        break;
      }
      case 'banish': s = `Bannit ${O || 'la cible'} vers un autre plan`; break;
      case 'create': s = `Crée : ${O}${Q ? ' (' + Q + ' pieds)' : ''}`; break;
      case 'transform': s = `Transforme (forme : ${O})`; break;
      case 'perceive': s = `Fait percevoir : ${O}${Q ? ' (' + Q + ' pieds)' : ''}`; break;
      case 'communicate': s = `Permet de communiquer${O ? ' : ' + O : ''}`; break;
      case 'control': s = O ? `Contrôle ${O}` : 'Obéit à vos ordres'; break;
      case 'cast': s = `Lance un sort${Q ? ' de niveau ' + Q : ''}`; break;
      default: s = `Effet particulier${O ? ' : ' + O : ''}`;
    }
    s += scaleText(c.qty, sp);
    const tail = [];
    const res = sp.resolution;
    const gate = c.gate || 'default';
    if (gate === 'half') tail.push(res.kind === 'attack' ? 'moitié si l’attaque rate' : 'moitié si la sauvegarde réussit');
    else if (gate === 'success') tail.push('seulement si la sauvegarde réussit');
    else if (gate === 'fail') tail.push('seulement si la sauvegarde échoue');
    else if (gate === 'always') tail.push('sans jet : s’applique dans tous les cas');
    else if (gate === 'miss') tail.push('si l’attaque rate');
    else if (M.HOSTILE.includes(c.verb) && res.kind !== 'none') tail.push({ save: 'si la sauvegarde échoue', attack: 'si l’attaque touche', check: 'si le test échoue' }[res.kind] + ' (règle implicite)');
    const T = {
      startTurn: 'au début de son prochain tour', endTurn: 'à la fin de son prochain tour', startEach: 'au début de chacun de ses tours',
      endEach: 'à la fin de chacun de ses tours', enter: 'quand une créature entre dans la zone (ou y commence son tour)', trigger: 'sur déclencheur',
      action: 'par une action à chacun de vos tours', bonus: 'par une action bonus à chacun de vos tours', hit: 'à votre prochain coup au but', endSpell: 'quand le sort prend fin',
    }[c.timing];
    if (T) tail.push(T);
    if (c.repeatSave) tail.push('nouveau jet à la fin de chacun de ses tours pour y mettre fin');
    if (c.dur) tail.push(`pendant ${c.dur.n} ${plural(c.dur.unit, c.dur.n)}`);
    const RC = { self: 'pour vous (le lanceur)', against: 'pour qui agit contre la cible', crowd: 'pour toutes les créatures concernées' }[c.recipient];
    if (RC) tail.push(RC);
    return s + (tail.length ? ' — ' + tail.join(' ; ') : '') + '.';
  }
  SC.clauseSentence = clauseSentence;

  // ---------- fiche d'une entité invoquée ----------
  function entityLines(e, ref, sp, L) {
    const out = [];
    const base = sp.level || 1;
    if (e.ac || e.hp) {
      const a = e.ac ? `CA ${e.ac.n}${e.ac.lvl ? ' + niveau du sort' : ''}` : '';
      const h = e.hp ? `PV ${e.hp.n}${e.hp.per ? ` (+${e.hp.per} par niveau au-delà du ${ORDINAL(base)})` : ''}` : '';
      out.push(L(ref + '.ent.ac', [a, h].filter(Boolean).join(' · '), 'ac'));
    }
    const sp2 = Object.entries(e.speed || {}).filter(([, v]) => v).map(([k, v]) => `${SPEED_FR[k]} ${v}`);
    const se = [];
    if (e.senses && e.senses.darkvision) se.push(`vision dans le noir ${e.senses.darkvision}`);
    if (e.senses && e.senses.telepathy) se.push(`télépathie ${e.senses.telepathy}`);
    if (sp2.length || se.length) out.push(L(ref + '.ent.speed', `Vitesse : ${sp2.join(', ') || '—'}${se.length ? ' · Sens : ' + se.join(', ') : ''} (pieds)`, 'speed'));
    (e.attacks || []).forEach((a) => {
      let t = e.multi === 'half' ? 'Attaques (moitié du niveau du sort) : ' : e.multi > 1 ? `${e.multi} attaques : ` : 'Attaque : ';
      t += a.kind === 'ranged' ? `à distance (${a.range || '?'} pieds)` : 'au corps à corps';
      t += ` — ${a.dice ? dice(a.dice) : ''}${a.bonus ? ' + ' + a.bonus : ''}${a.lvl ? ' + niveau du sort' : ''} ${label(a.type)}`;
      if (a.plus && a.plus.dice) t += ` + ${dice(a.plus.dice)} ${label(a.plus.type)}`;
      out.push(L(ref + '.ent.attack', t, 'attack:' + a.kind));
    });
    const def = [];
    if (e.resist && e.resist.length) def.push('résistance : ' + e.resist.map(label).join(', '));
    const imm = (e.immune || []).concat(e.condImmune || []);
    if (imm.length) def.push('immunité : ' + imm.map(label).join(', '));
    if (def.length) out.push(L(ref + '.ent.resist', def.join(' · '), 'resist'));
    if (e.traits && e.traits.length) {
      const tr = e.traits.map((t) => clauseSentence(Object.assign(M.blankClause(), { verb: t.verb, objects: t.objects || [], qty: t.qty || null }), Object.assign({}, sp, { resolution: { kind: 'none' } })).replace(/\.$/, ''));
      out.push(L(ref + '.ent.traits', 'Capacités : ' + tr.join(' ; ') + '.', 'special'));
    }
    return out;
  }

  // ---------- texte d'une portée ----------
  function bindText(b) {
    if (b.kind === 'self') return 'Pour vous (le lanceur)';
    if (b.kind === 'summoned') return 'Pour la créature invoquée';
    let who;
    if (b.all) who = `chaque ${kindFr(b.who, 1)}`;
    else who = `${b.upTo ? 'jusqu’à ' : ''}${b.count || 1} ${kindFr(b.who, b.count || 1)}`;
    const f = (b.filters || []).map((x) => ({ eye: 'que vous voyez', willing: 'consentante(s)', chosen: 'de votre choix' }[x])).filter(Boolean);
    if (f.length) who += ' ' + f.join(', ');
    let s = `Pour ${who}`;
    const a = b.area;
    if (a) {
      const dim = { sphere: 'de rayon', cylinder: 'de rayon', cube: 'd’arête', square: 'de côté', cone: 'de long', line: 'de long', wall: 'de long' }[a.shape];
      let at = `${SHAPE_FR[a.shape]} de ${a.size} pieds ${dim}`;
      if (a.size2) at += `, ${a.size2} pieds ${a.shape === 'wall' ? 'd’épaisseur' : 'de large'}`;
      if (a.size3) at += `, ${a.size3} pieds de haut`;
      at += { point: ' centré(e) sur un point choisi', self: ' centré(e) sur vous ou partant de vous', creature: ' centré(e) sur une créature' }[a.origin] || '';
      if (a.mobile) at += ' (elle vous suit)';
      if (a.scale) at += ` (+${a.scale} pieds par niveau)`;
      s += ` dans : ${at}`;
    }
    const extra = [];
    if (b.maxSize) extra.push(`taille ${SIZE_FR[b.maxSize].toLowerCase()} au plus`);
    if (b.maxHp) extra.push(`${b.maxHp} points de vie ou moins`);
    if (b.spread) extra.push(`à ${b.spread} pieds au plus les unes des autres`);
    if (b.except && b.except.length) extra.push(`sauf : ${b.except.map((k) => kindFr(k, 2)).join(', ')}`);
    if (b.scale) extra.push(`+${b.scale} cible par niveau d’emplacement supérieur`);
    if (extra.length) s += ' — ' + extra.join(' ; ');
    return s;
  }
  function rollText(r) {
    let s = r.kind === 'save' ? `Jet de sauvegarde${r.ability ? ' ' + (/^[AEIOUÉ]/.test(LEX.abilities[r.ability].fr) ? 'd’' : 'de ') + LEX.abilities[r.ability].fr : ''}`
      : r.kind === 'attack' ? `Jet d’attaque de sort ${r.attack ? LEX.attackKinds[r.attack].fr : ''}`.trim()
        : r.kind === 'check' ? `Test${r.ability ? ' de ' + LEX.abilities[r.ability].fr : ''} contre votre DD` : 'Jet';
    const mods = [];
    if (r.adv && r.adv.length) mods.push('avantage pour : ' + r.adv.map((k) => kindFr(k, 2)).join(', '));
    if (r.dis && r.dis.length) mods.push('désavantage pour : ' + r.dis.map((k) => kindFr(k, 2)).join(', '));
    return s + (mods.length ? ` (${mods.join(' ; ')})` : '');
  }
  const WHEN_FR = {
    startTurn: 'Au début de son prochain tour', endTurn: 'À la fin de son prochain tour', startEach: 'Au début de chacun de ses tours',
    endEach: 'À la fin de chacun de ses tours', enter: 'Quand une créature entre dans la zone (ou y commence son tour)', trigger: 'Sur déclencheur',
    action: 'Par une action, à chacun de vos tours', bonus: 'Par une action bonus, à chacun de vos tours', hit: 'À votre prochain coup au but', endSpell: 'Quand le sort prend fin',
  };
  SC.WHEN_FR = WHEN_FR;

  // ---------- programme → lignes indentées ----------
  function programLines(node, sp, L) {
    const out = [];
    const noRoll = Object.assign({}, sp, { resolution: { kind: 'none' } });
    function walk(n, path, depth) {
      if (n.t === 'effect') {
        out.push(Object.assign(L(path, effectSentence(n, noRoll), n.verb), { depth }));
        if (n.entity && SC.entities.hasStats(n.entity)) out.push(...entityLines(n.entity, path, sp, L).map((l) => Object.assign(l, { depth: depth + 1, sub: true })));
        return;
      }
      if (n.t === 'all') { (n.children || []).forEach((k, i) => walk(k, path + '.' + i, depth)); return; }
      if (n.t === 'test') {
        const r = n.roll || {};
        out.push(Object.assign(L(path + '.roll', rollText(r) + ' :', SC.rollId(r)), { depth, block: true }));
        for (const [key, pre, win] of [['win', '.w', true], ['lose', '.l', false]]) {
          const lab = r.kind === 'attack' ? (win ? 'si l’attaque touche' : 'si l’attaque rate') : win ? 'si la cible échoue' : 'si la cible réussit';
          const kids = n[key] || [];
          out.push(Object.assign(L(path + (win ? '.win' : '.lose'), lab + (kids.length ? ' :' : ' : rien.'), SC.branchGlyph(r, win)), { depth: depth + 1, branch: true }));
          kids.forEach((k, i) => walk(k, path + pre + i, depth + 2));
        }
        return;
      }
      if (n.t === 'scope') out.push(Object.assign(L(path + '.bind', bindText(n.bind) + ' :', n.bind.kind === 'self' ? 'self' : n.bind.kind === 'summoned' ? 'summon' : n.bind.area ? n.bind.area.shape : n.bind.all ? 'crowd' : n.bind.who), { depth, block: true }));
      else if (n.t === 'when') out.push(Object.assign(L(path + '.on', (WHEN_FR[n.on] || 'Quand…') + ' :', (SC.timingGlyphs[n.on] || ['special'])[0]), { depth, block: true }));
      else if (n.t === 'seq') out.push(Object.assign(L(path, 'Dans l’ordre :', 'move'), { depth, block: true }));
      (n.children || []).forEach((k, i) => walk(k, path + '.' + i, depth + 1));
    }
    walk(node, 'p', 0);
    return out;
  }

  // phrase d'un effet du programme (sans issue ni moment : c'est la structure qui les porte)
  function effectSentence(n, sp) {
    const c = Object.assign(M.blankClause(), n, { gate: 'default', timing: 'cast', repeatSave: false });
    return clauseSentence(c, sp);
  }

  // ---------- description complète ----------
  SC.describe = function describe(sp0) {
    const sp = SC.prog.ensure(sp0);
    const L = (ref, text, glyph) => ({ ref, text, glyph });
    const crown = [];
    crown.push(L('crown.level', sp.level === 0 ? 'Sort mineur (aucune dent)' : `Sort de niveau ${sp.level} (${sp.level} dent${sp.level > 1 ? 's' : ''})`));
    const cs = sp.casting;
    let ct = cs.unit === 'special' ? 'temps d’incantation particulier' : `${cs.n} ${plural(cs.unit, cs.n)}`;
    if (cs.unit === 'reaction' && cs.trigger) ct += ` — ${TRIGGER_FR[cs.trigger]}`;
    crown.push(L('crown.casting', `Incantation : ${ct}`, cs.unit === 'special' ? 'special' : cs.unit));
    if (cs.ritual) crown.push(L('crown.ritual', 'Peut être lancé en rituel', 'ritual'));
    if (sp.upcast) crown.push(L('crown.upcast', 'Lancé à plus haut niveau : effet amélioré particulier', 'upSlot'));
    const cp = sp.components;
    const comp = [cp.v && 'verbale', cp.s && 'somatique', cp.m && 'matérielle'].filter(Boolean);
    let ctext = comp.length ? comp.join(', ') : 'aucune';
    if (cp.m && (cp.cost || cp.consumed)) ctext += ` (${[cp.cost ? `valeur d’au moins ${cp.cost} po` : '', cp.consumed ? 'consommée par le sort' : ''].filter(Boolean).join(', ')})`;
    crown.push(L('crown.components', `Composantes : ${ctext}`, cp.m ? (cp.consumed ? 'Mc' : 'M') : cp.s ? 'S' : cp.v ? 'V' : null));
    const rg = sp.range;
    const rtext = { self: 'personnelle (vous)', touch: 'contact', ft: `${rg.n} pieds`, mile: `${rg.n} mile${rg.n > 1 ? 's' : ''}`, sight: 'à vue', unlimited: 'illimitée', special: 'particulière' }[rg.kind];
    crown.push(L('crown.range', `Portée : ${rtext}`, { self: 'self', touch: 'touch', ft: 'distance', mile: 'mile', sight: 'eye', unlimited: 'infinite', special: 'special' }[rg.kind]));
    const du = sp.duration;
    let dtext = { instant: 'instantanée', dispelled: 'jusqu’à dissipation', dispelled_trigger: 'jusqu’à dissipation ou déclenchement', special: 'particulière' }[du.kind] || `${du.n} ${plural(du.kind, du.n)}`;
    if (du.concentration) dtext = `concentration, jusqu’à ${dtext}`;
    crown.push(L('crown.duration', `Durée : ${dtext}`, du.concentration ? 'concentration' : { instant: 'instant', dispelled: 'infinite', dispelled_trigger: 'infinite', special: 'special' }[du.kind] || du.kind));
    return {
      sections: [
        { key: 'crown', title: 'Couronne — l’incantation', lines: crown },
        { key: 'prog', title: 'Programme — ce que fait le sort', lines: programLines(sp.program, sp, L) },
      ],
    };
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC.describe;
})(typeof window !== 'undefined' ? window : globalThis);

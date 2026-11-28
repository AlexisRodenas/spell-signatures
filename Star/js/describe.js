/* Star — lecture : arbre du sort → description en français.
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
  const KIND_FR = { creature: ['créature', 'créatures'], humanoid: ['humanoïde', 'humanoïdes'], beast: ['bête', 'bêtes'], undead: ['mort-vivant', 'morts-vivants'], plant: ['plante', 'plantes'], fiend: ['fiélon', 'fiélons'], celestial: ['céleste', 'célestes'], fey: ['fée', 'fées'], elemental: ['élémentaire', 'élémentaires'], construct: ['créature artificielle', 'créatures artificielles'], dragon: ['dragon', 'dragons'], giant: ['géant', 'géants'], corpse: ['créature morte', 'créatures mortes'], object: ['objet', 'objets'], weapon: ['arme', 'armes'], ammo: ['munition', 'munitions'], door: ['porte', 'portes'], point: ['point de l’espace', 'points'], ooze: ['vase', 'vases'], aberration: ['aberration', 'aberrations'], monstrosity: ['monstruosité', 'monstruosités'], spirit: ['esprit', 'esprits'], steed: ['monture', 'montures'] };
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
    if (q.times > 1) parts.push(`${q.times} ×`);
    if (q.op === 'set') parts.push('=');
    if (q.op === 'minus') parts.push('−');
    if (q.op === 'times') parts.push('×');
    if (q.op === 'upto') parts.push('jusqu’à');
    let core = '';
    if (q.dice) core += dice(q.dice);
    if (q.plus) core += ` + ${dice(q.plus)}`;
    if (q.n != null && q.op !== 'half' && q.op !== 'all') core += (core ? ' + ' : '') + q.n;
    if (q.bonus) core += ` + ${q.bonus}`;
    if (q.mod) core += (core ? ' + ' : '') + 'votre modificateur d’incantation';
    if (q.lvl) core += (core ? ' + ' : '') + 'le niveau du sort';
    if (core) parts.push(q.op === 'half' ? 'la moitié de ' + core : core);
    if (q.op === 'half' && !core) parts.push(q.of === 'damage' ? 'la moitié' : 'de moitié');
    if (q.of === 'damage') parts.push('des dégâts infligés');
    if (q.max) parts.push(`(au plus ${q.max.dice ? dice(q.max.dice) : q.max.n})`);
    if (q.frac) parts.push(`× ${q.frac[0]}/${q.frac[1]}`);
    if (q.op === 'all') parts.push('en totalité');
    if (q.range) parts.push(`(valeurs ${q.range[0]} à ${q.range[1]})`);
    if (q.n2) parts.push(`(+ ${q.n2} de lumière faible)`);
    if (q.unit && UNIT_FR[q.unit]) parts.push(plural(q.unit, q.n || 1));
    if (q.unit === 'mile') parts.push('miles');
    return parts.join(' ');
  }

  // ---------- phrase d'une clause ----------
  function clauseSentence(c, sp) {
    const objs = c.objects.map(label);
    const O = join(objs, c.op);
    // un jet « ∞ » : réussi ou raté d'office
    const rollAll = c.qty && c.qty.op === 'all' && c.objects.length && c.objects.every((o) => /^(?:attack|save|check)/.test(o));
    const Q = rollAll ? (c.verb === 'inflict' ? 'raté d’office (∞)' : 'réussi d’office (∞)') : qtyText(c.qty);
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
        if (has('hp') && c.qty && c.qty.of) s = `Rend des points de vie : ${Q}`;
        else if (has('hp')) s = `Rend ${Q ? Q + ' ' : ''}points de vie`;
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
      case 'push':
        // repousser de toute sa vitesse : elle fuit (« must move away from you »)
        if (c.qty && c.qty.op === 'all') s = 'La fait fuir : elle s’éloigne de vous de toute sa vitesse';
        else s = `Repousse ${O || 'la cible'}${Q ? ' de ' + Q + ' pieds' : ''}`;
        break;
      case 'pull': s = `Attire ${O || 'la cible'}${Q ? ' de ' + Q + ' pieds' : ''}`; break;
      case 'teleport':
        // vers un plan : « passe dans le plan Éthéré », « revient dans le plan matériel »
        if (c.objects.length && c.objects.every((o) => (LEX.get(o) || {}).cat === 'plane')) s = `Fait passer dans : ${O}${Q ? `, à ${Q} pieds au plus` : ''}`;
        else s = `Téléporte ${O || 'la cible'}${Q ? ' ' + Q + (c.qty && c.qty.unit === 'mile' ? '' : ' pieds') : ''}`;
        break;
      case 'move':
        if (has('random')) s = `La déplace au hasard${c.qty && c.qty.op === 'all' ? ' de toute sa vitesse' : c.qty && c.qty.n ? ` de ${c.qty.n} pieds` : ''}`;
        else s = `Déplace : ${O || 'la cible'}${Q ? ' ' + Q + ' pieds' : ''}`;
        break;
      case 'reroll': s = `Relance le tirage${c.qty && c.qty.times > 1 ? ' ' + c.qty.times + ' fois' : ''}${c.qty && c.qty.range ? ` (on garde ${c.qty.range[0]} à ${c.qty.range[1]})` : ''}`; break;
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
      case 'create': s = c.qty && c.qty.times > 1 && !c.qty.n ? `Crée : ${c.qty.times} × ${O}` : `Crée : ${O}${Q ? ' (' + Q + ' pieds)' : ''}`; break;
      case 'transform':
        // une valeur de caractéristique fixée : « Intelligence et Charisme = 1 »
        if (c.objects.length && c.objects.every((o) => /^score:/.test(o)) && c.qty && c.qty.n != null) s = `Fixe ${join(c.objects.map((o) => (LEX.abilities[o.slice(6)] || {}).fr || o), 'and')} à ${c.qty.n}`;
        else s = `Transforme (forme : ${O})`;
        break;
      case 'perceive': s = `Fait percevoir : ${O}${Q ? ' (' + Q + ' pieds)' : ''}`; break;
      case 'communicate': s = `Permet de communiquer${O ? ' : ' + O : ''}`; break;
      case 'control':
        if (c.objects.some((o) => /^attack/.test(o))) s = `La force à faire ${label(c.objects.find((o) => /^attack/.test(o)))}${has('random') ? ' contre une créature tirée au hasard' : ''}`;
        else s = O ? `Contrôle ${O}` : 'Obéit à vos ordres';
        break;
      case 'cast': s = `Lance un sort${Q ? ' de niveau ' + Q : ''}`; break;
      default: s = `Effet particulier${O ? ' : ' + O : ''}`;
    }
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
      action: 'par une action à chacun de vos tours', bonus: 'par une action bonus à chacun de vos tours', hit: 'quand l’attaque touche (coup au but)', hitBy: 'quand une créature la touche (son attaquant)', damaged: 'quand elle subit des dégâts', escape: 'par son action, pour se libérer', endSpell: 'quand le sort prend fin',
    }[c.timing];
    if (T) tail.push(T);
    if (c.repeatSave) tail.push('nouveau jet à la fin de chacun de ses tours pour y mettre fin');
    if (c.dur && c.dur.dice) tail.push(`pendant ${dice(c.dur.dice)} ${plural(c.dur.unit, 2)}`);
    else if (c.dur) tail.push(`pendant ${c.dur.n} ${plural(c.dur.unit, c.dur.n)}`);
    const RC = { self: 'pour vous (le lanceur)', against: 'pour qui agit contre la cible', crowd: 'pour toutes les créatures concernées' }[c.recipient];
    if (RC) tail.push(RC);
    return s + (tail.length ? ' — ' + tail.join(' ; ') : '') + '.';
  }
  SC.clauseSentence = clauseSentence;

  // ---------- fiche d'une entité invoquée ----------
  function entityLines(e, ref, sp, L) {
    const out = [];
    const base = sp.level || 1;
    // une ligne par satellite de la fiche
    if (e.ac) out.push(L(ref + '.ent.ac', `CA ${e.ac.n}${e.ac.lvl ? ' + niveau du sort' : ''}`, 'ac'));
    if (e.hp) out.push(L(ref + '.ent.hp', `PV ${e.hp.n}`, 'hp'));
    const sp2 = Object.entries(e.speed || {}).filter(([, v]) => v).map(([k, v]) => `${SPEED_FR[k]} ${v}`);
    const se = [];
    if (e.senses && e.senses.darkvision) se.push(`vision dans le noir ${e.senses.darkvision}`);
    if (e.senses && e.senses.telepathy) se.push(`télépathie ${e.senses.telepathy}`);
    if (sp2.length || se.length) out.push(L(ref + '.ent.speed', `Vitesse : ${sp2.join(', ') || '—'}${se.length ? ' · Sens : ' + se.join(', ') : ''} (pieds)`, 'speed'));
    (e.attacks || []).forEach((a, k) => {
      let t = e.multi === 'half' ? 'Attaques (moitié du niveau du sort) : ' : e.multi > 1 ? `${e.multi} attaques : ` : 'Attaque : ';
      t += a.kind === 'ranged' ? `à distance (${a.range || '?'} pieds)` : 'au corps à corps';
      t += ` — ${a.dice ? dice(a.dice) : ''}${a.bonus ? ' + ' + a.bonus : ''}${a.lvl ? ' + niveau du sort' : ''} ${label(a.type)}`;
      if (a.plus && a.plus.dice) t += ` + ${dice(a.plus.dice)} ${label(a.plus.type)}`;
      out.push(L(ref + '.ent.attack.' + k, t, 'attack:' + a.kind));
    });
    if (e.resist && e.resist.length) out.push(L(ref + '.ent.resist', 'Résistance : ' + e.resist.map(label).join(', '), 'resist'));
    const imm = (e.immune || []).concat(e.condImmune || []);
    if (imm.length) out.push(L(ref + '.ent.immune', 'Immunité : ' + imm.map(label).join(', '), 'immune'));
    (e.traits || []).forEach((t, k) => {
      const tx = clauseSentence(Object.assign(M.blankClause(), { verb: t.verb, objects: t.objects || [], qty: t.qty || null }), Object.assign({}, sp, { resolution: { kind: 'none' } }));
      out.push(L(ref + '.ent.traits.' + k, 'Capacité : ' + tx, t.verb || 'special'));
    });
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
      let at = `${a.count > 1 ? (a.upTo ? 'jusqu’à ' : '') + a.count + ' × ' : ''}${SHAPE_FR[a.shape]} de ${a.size} pieds ${dim}`;
      if (a.size2) at += `, ${a.size2} pieds ${a.shape === 'wall' ? 'd’épaisseur' : 'de large'}`;
      if (a.size3) at += `, ${a.size3} pieds de haut`;
      at += { point: ' centré(e) sur un point choisi', self: ' centré(e) sur vous ou partant de vous', creature: ' centré(e) sur une créature' }[a.origin] || '';
      if (a.mobile) at += ' (elle vous suit)';
      s += ` dans : ${at}`;
    }
    const extra = [];
    if (b.maxSize) extra.push(`taille ${SIZE_FR[b.maxSize].toLowerCase()} au plus`);
    if (b.maxHp) extra.push(`${b.maxHp} points de vie ou moins`);
    if (b.spread) extra.push(`à ${b.spread} pieds au plus les unes des autres`);
    if (b.abil) extra.push(b.abil.neg ? `sauf celles qui ont ${abilText(b.abil)}` : `qui ont ${abilText(b.abil)}`);
    if (b.except && b.except.length) extra.push(`sauf : ${b.except.map((k) => kindFr(k, 2)).join(', ')}`);
    if (extra.length) s += ' — ' + extra.join(' ; ');
    return s;
  }
  // une condition « si … » sur un fait
  function predText(pr) {
    if (!pr) return 'Si…';
    if (pr.kind === 'hp' && pr.op === 'zero') return 'Si ses points de vie tombent à 0';
    if (pr.kind === 'hp' && pr.op === 'missing') return 'S’il lui manque des points de vie';
    if (pr.kind === 'hp') return `Si elle a ${pr.n} points de vie ou moins`;
    if (pr.kind === 'is') return `Si c’est : ${kindFr(pr.who, 1)}`;
    if (pr.kind === 'has') return `Si elle est déjà : ${join((pr.any || [pr.cond]).map(label), 'or')}`;
    if (pr.kind === 'times') return `Au bout de ${pr.n} ${pr.of === 'success' ? 'réussites' : 'échecs'}`;
    if (pr.kind === 'abil') return `Si elle a ${abilText(pr)}`;
    return 'Si…';
  }
  // un seuil de caractéristique : « Intelligence de 4 ou moins »
  function abilText(a) {
    const ab = (LEX.abilities[a.ab] || {}).fr || a.ab;
    return `${a.ab === 'cha' ? 'un' : 'une'} ${ab} de ${a.n} ou ${a.op === 'ge' ? 'plus' : 'moins'}`;
  }
  SC.abilText = abilText;
  // une issue de tirage
  const caseText = (n) => (n.lo === n.hi ? `sur ${n.lo}` : `de ${n.lo} à ${n.hi}`);
  SC.predText = predText;
  function rollText(r) {
    if (r.kind === 'if') return predText(r.pred);
    let s = r.kind === 'save' ? `Jet de sauvegarde${r.ability ? ' ' + (/^[AEIOUÉ]/.test(LEX.abilities[r.ability].fr) ? 'd’' : 'de ') + LEX.abilities[r.ability].fr : ''}`
      : r.kind === 'attack' ? `Jet d’attaque de sort ${r.attack ? LEX.attackKinds[r.attack].fr : ''}`.trim()
        : r.kind === 'check' ? `Test${r.ability ? ' ' + (/^[AEIOUÉ]/.test(LEX.abilities[r.ability].fr) ? 'd’' : 'de ') + LEX.abilities[r.ability].fr : ''} contre votre DD` : 'Jet';
    const mods = [];
    if (r.adv && r.adv.length) mods.push('avantage pour : ' + r.adv.map((k) => kindFr(k, 2)).join(', '));
    if (r.dis && r.dis.length) mods.push('désavantage pour : ' + r.dis.map((k) => kindFr(k, 2)).join(', '));
    return s + (mods.length ? ` (${mods.join(' ; ')})` : '');
  }
  const WHEN_FR = {
    startTurn: 'Au début de son prochain tour', endTurn: 'À la fin de son prochain tour', startEach: 'Au début de chacun de ses tours',
    endEach: 'À la fin de chacun de ses tours', enter: 'Quand une créature entre dans la zone (ou y commence son tour)',
    moves: 'Quand elle se déplace', casts: 'Quand elle lance un sort', trigger: 'Sur déclencheur',
    action: 'Par une action, à chacun de vos tours', bonus: 'Par une action bonus, à chacun de vos tours', hit: 'Quand l’attaque touche (coup au but)', hitBy: 'Quand une créature la touche d’une attaque', damaged: 'Quand elle subit des dégâts', escape: 'Par son action, pour se libérer (test)', endSpell: 'Quand le sort prend fin',
  };
  SC.WHEN_FR = WHEN_FR;
  // un moment et sa précision (« Quand elle se déplace volontairement d'au moins 5 pieds »)
  function whenText(n) {
    let s = WHEN_FR[n.on] || 'Quand…';
    const a = n.arg || {};
    if (a.willing) s += ' volontairement';
    if (a.n) s += ` d’au moins ${a.n} pieds`;
    if (a.per) s += ` (à chaque fois qu’elle parcourt ${a.per} pieds)`;
    return s;
  }
  SC.whenText = whenText;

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
        for (const [key, pre, win] of SC.branchOrder(r)) {
          const lab = r.kind === 'if' ? (win ? 'si oui' : 'sinon') : r.kind === 'attack' ? (win ? 'si l’attaque touche' : 'si l’attaque rate') : win ? 'si la cible échoue' : 'si la cible réussit';
          const kids = n[key] || [];
          out.push(Object.assign(L(path + (win ? '.win' : '.lose'), lab + (kids.length ? ' :' : ' : rien.'), SC.branchGlyph(r, win)), { depth: depth + 1, branch: true }));
          kids.forEach((k, i) => walk(k, path + pre + i, depth + 2));
        }
        return;
      }
      if (n.t === 'pick') {
        // tirage : une ligne par issue, dans l'ordre des valeurs
        const d = n.die || { n: 1, d: 6 };
        out.push(Object.assign(L(path + '.die', `Tirage : on lance ${d.n > 1 ? d.n + 'd' + d.d : 'un d' + d.d} :`, null), { depth, block: true }));
        (n.children || []).forEach((cs, ci) => {
          const kids = cs.children || [];
          out.push(Object.assign(L(path + '.' + ci, caseText(cs) + (kids.length ? ' :' : ' : rien.'), null), { depth: depth + 1, branch: true }));
          kids.forEach((k, j) => walk(k, path + '.' + ci + '.' + j, depth + 2));
        });
        return;
      }
      if (n.t === 'scope') out.push(Object.assign(L(path + '.bind', bindText(n.bind) + ' :', n.bind.kind === 'self' ? 'self' : n.bind.kind === 'summoned' ? 'summon' : n.bind.area ? n.bind.area.shape : n.bind.all ? 'crowd' : n.bind.who), { depth, block: true }));
      else if (n.t === 'when') out.push(Object.assign(L(path + '.on', whenText(n) + ' :', (SC.timingGlyphs[n.on] || ['special'])[0]), { depth, block: true }));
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

  // ---------- sens exact d'un élément de la figure (survol) ----------
  // le rôle d'un jeton, d'après la partie de la figure qui le porte
  const ROLES = [
    [/^crown\.level$/, 'cœur : le niveau'], [/^crown\.casting$/, 'cœur : le temps d’incantation'], [/^crown\.components$/, 'cœur : les composantes'],
    [/^crown\.range$/, 'corps : la portée'], [/^crown\.duration$/, 'corps : la durée'],
    [/\.ent\.ac$/, 'fiche : classe d’armure'], [/\.ent\.hp$/, 'fiche : points de vie'], [/\.ent\.speed$/, 'fiche : déplacements et sens'],
    [/\.ent\.attack\.\d+$/, 'fiche : une attaque'], [/\.ent\.resist$/, 'fiche : résistances'], [/\.ent\.immune$/, 'fiche : immunités'], [/\.ent\.traits\.\d+$/, 'fiche : une capacité'],
    [/\.bind\.area$/, 'portée : la zone'], [/\.bind\.size$/, 'portée : taille maximale des cibles'], [/\.bind\.hp$/, 'portée : points de vie maximum des cibles'],
    [/\.bind\.spread$/, 'portée : écart maximum entre les cibles'], [/\.bind\.abil$/, 'portée : seuil de caractéristique'], [/\.bind\.except$/, 'portée : les exclus (sauf)'], [/\.bind$/, 'portée : qui est visé'],
    [/\.roll$/, 'condition : le jet'], [/\.(win|lose)$/, 'condition : une issue du jet'], [/\.on$/, 'moment : quand'], [/\.arg$/, 'moment : sa précision'],
    [/\.die$/, 'tirage : le dé qu’on lance'],
    [/\.obj$/, 'effet : sur quoi il agit'], [/\.verb$/, 'effet : ce qu’il fait (opérateur)'], [/\.qty$/, 'effet : combien'], [/\.dur$/, 'effet : pendant combien de temps'],
    [/\.entity$/, 'effet : la créature invoquée (nombre, FP, taille)'], [/\.recipient$/, 'effet : pour qui'], [/\.plane$/, 'effet : le plan d’origine'],
  ];
  SC.roleOf = (ref) => {
    for (const [re, fr] of ROLES) if (re.test(ref || '')) return fr;
    return '';
  };
  // { what : ce que veut dire CE jeton, ici ; how : comment le glyphe est construit ; role }
  SC.tokenInfo = function tokenInfo(t) {
    let what = t.say || '';
    let how = '';
    if (t.kind === 'num') what = what || `le nombre ${t.n}`;
    else if (t.kind === 'frac') what = what || `${t.a}/${t.b}`;
    else if (t.kind === 'die') what = what || `dé à ${t.d} faces (d${t.d})`;
    else if (t.kind === 'range') what = what || `de ${t.a} à ${t.b}`;
    else {
      const inv = t.id[0] === '~';
      const it = LEX.get(inv ? t.id.slice(1) : t.id) || {};
      const name = it.latin ? `« ${it.latin} » = ${it.fr}` : it.fr || t.id;
      if (inv) {
        what = `sauf : ${name}`;
        how = 'nom barré : la barre au-dessus = l’inverse';
      } else {
        const parts = [];
        if (it.latin) parts.push('nom écrit en latin (syllabes phonétiques)');
        if (it.invOf) parts.push(`« ${(LEX.get(it.invOf) || {}).fr || it.invOf} » barré : la barre au-dessus = l’inverse`);
        if (it.note) parts.push(it.note);
        // un sens propre à cet endroit : il passe devant, le nom du glyphe dessous
        if (what && what !== it.fr) parts.unshift(`glyphe : ${name}`);
        else what = name;
        how = parts.join(' · ');
      }
    }
    return { what, how, role: SC.roleOf(t.ref) };
  };

  // ---------- description complète ----------
  SC.describe = function describe(sp0) {
    const sp = SC.prog.ensure(sp0);
    const L = (ref, text, glyph) => ({ ref, text, glyph });
    const crown = [];
    crown.push(L('crown.level', sp.level === 0 ? 'Sort mineur (rosace vide)' : `Sort de niveau ${sp.level} (${sp.level === 1 ? 'un ovale' : sp.level + ' pétales'})`));
    const cs = sp.casting;
    let ct = cs.unit === 'special' ? 'temps d’incantation particulier' : `${cs.n} ${plural(cs.unit, cs.n)}`;
    if (cs.unit === 'reaction' && cs.trigger) ct += ` — ${TRIGGER_FR[cs.trigger]}`;
    crown.push(L('crown.casting', `Incantation : ${ct}`, cs.unit === 'special' ? 'special' : cs.unit));
    if (cs.ritual) crown.push(L('crown.ritual', 'Peut être lancé en rituel', 'ritual'));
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
        { key: 'crown', title: 'Cœur et œil — l’incantation', lines: crown },
        { key: 'prog', title: 'Programme — ce que fait le sort', lines: programLines(sp.program, sp, L) },
      ],
    };
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC.describe;
})(typeof window !== 'undefined' ? window : globalThis);

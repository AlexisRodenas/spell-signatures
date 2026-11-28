/* Star — encodeur : fiche de sort (en-tête + texte) → arbre du langage.
 *
 * Aucun sort n'est traité à part : toutes les règles ci-dessous s'appliquent à
 * n'importe quel texte, y compris un sort inventé ou publié plus tard. Ce que
 * l'encodeur ne comprend pas peut ensuite être corrigé dans l'éditeur.
 */
(function (root) {
  'use strict';
  const SC = root.SC;
  const M = SC.model;

  const WORDS = { a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, fifteen: 15, twenty: 20, thirty: 30, forty: 40, fifty: 50, hundred: 100 };
  const num = (s) => {
    if (s == null) return null;
    s = String(s).toLowerCase().replace(/,/g, '').trim();
    if (/^\d+$/.test(s)) return parseInt(s, 10);
    return WORDS[s] != null ? WORDS[s] : null;
  };
  const NUMW = '(?:\\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty)';

  const ENERGIES = ['acid', 'bludgeoning', 'cold', 'fire', 'force', 'lightning', 'necrotic', 'piercing', 'poison', 'psychic', 'radiant', 'slashing', 'thunder'];
  const EN = ENERGIES.join('|');
  const ENLIST = `(?:${EN})(?:(?:,\\s*(?:or\\s+|and\\s+)?|\\s+(?:or|and)\\s+)(?:${EN}))*`;
  const CONDS = ['blinded', 'charmed', 'deafened', 'frightened', 'grappled', 'incapacitated', 'invisible', 'paralyzed', 'petrified', 'poisoned', 'prone', 'restrained', 'stunned', 'unconscious'];
  const CO = CONDS.join('|');
  const COLIST = `(?:${CO})(?:(?:,\\s*(?:or\\s+|and\\s+)?|\\s+(?:or|and)\\s+)(?:${CO}))*`;
  const ABIL = { strength: 'str', dexterity: 'dex', constitution: 'con', intelligence: 'int', wisdom: 'wis', charisma: 'cha', str: 'str', dex: 'dex', con: 'con', int: 'int', wis: 'wis', cha: 'cha' };

  // mots → êtres (cibles, invocations, détections)
  const BEINGS = [
    [/\bhumanoids?\b/, 'humanoid'], [/\bbeasts?\b|\banimals?\b|\b(?:wol(?:f|ves)|bears?|eagles?|hawks?|owls?|ravens?|cats?|dogs?|horses?|spiders?|snakes?|rats?|bats?|boars?|lions?|tigers?|apes?|sharks?|frogs?|toads?)\b/, 'beast'], [/\bundead\b|\bzombies?\b|\bskeletons?\b/, 'undead'],
    [/\bfiends?\b|\bdemons?\b|\bdevils?\b/, 'fiend'], [/\bcelestials?\b|\bangel/, 'celestial'], [/\bfey\b/, 'fey'],
    [/\belementals?\b/, 'elemental'], [/\bconstructs?\b|\bgolems?\b|\bautomatons?\b/, 'construct'], [/\baberrations?\b/, 'aberration'],
    [/\bdragons?\b/, 'dragon'], [/\bgiants?\b/, 'giant'], [/\bmonstrosit/, 'monstrosity'], [/\boozes?\b/, 'ooze'],
    [/\bplants?\b/, 'plant'], [/\bspirits?\b|\bghosts?\b|\bspectral (?:creature|guardian)/, 'spirit'],
    [/\bsteed\b|\bmount\b|\bhorse\b|\bpony\b/, 'steed'], [/\bcorpses?\b|\bdead (?:creature|humanoid)s?\b|\bremains\b|\bbones\b/, 'corpse'],
  ];
  const beingsIn = (s) => BEINGS.filter(([re]) => re.test(s)).map(([, id]) => id);

  // ---------------------------------------------------------------- en-tête
  function parseCasting(rec) {
    const t = (rec.castingTime || '').toLowerCase();
    const m = t.match(/(\d+)\s*(bonus action|action|reaction|minute|hour)/);
    const c = { unit: 'special', n: 1, ritual: !!rec.ritual, trigger: null };
    if (m) {
      c.n = parseInt(m[1], 10);
      c.unit = m[2] === 'bonus action' ? 'bonus' : m[2];
    }
    if (c.unit === 'reaction') {
      const s = ((rec.trigger || '') + ' ' + (rec.description || '').split(/(?<=\.)\s/)[0]).toLowerCase();
      if (/hit by an attack|targeted by|attack roll|makes an attack|attacks? you/.test(s)) c.trigger = 'attacked';
      else if (/take \w+(?:, \w+)*(?:,? or \w+)? damage|damaged you|takes? damage|that damaged/.test(s)) c.trigger = 'damaged';
      else if (/cast(?:ing)? a spell|casting a spell/.test(s)) c.trigger = 'spell';
      else if (/\bfalls?\b/.test(s)) c.trigger = 'fall';
      else if (/\bdies\b|\bdie\b/.test(s)) c.trigger = 'death';
      else c.trigger = 'other';
    }
    return c;
  }

  function parseRange(rec) {
    const t = (rec.range || '').toLowerCase().trim();
    let m;
    if (/^self/.test(t)) return { kind: 'self', n: 0 };
    if (/^touch/.test(t)) return { kind: 'touch', n: 0 };
    if ((m = t.match(/^([\d,]+)\s*mile/))) return { kind: 'mile', n: num(m[1]) };
    if ((m = t.match(/^([\d,]+)\s*(?:ft|feet|foot)/))) return { kind: 'ft', n: num(m[1]) };
    if (/^sight/.test(t)) return { kind: 'sight', n: 0 };
    if (/^unlimited/.test(t)) return { kind: 'unlimited', n: 0 };
    return { kind: 'special', n: 0 };
  }

  function parseDuration(rec) {
    const t = (rec.duration || '').toLowerCase();
    const d = { kind: 'special', n: 1, concentration: !!rec.concentration };
    let m;
    if (/instant/.test(t)) d.kind = 'instant';
    else if (/until dispelled or triggered/.test(t)) d.kind = 'dispelled_trigger';
    else if (/until dispelled|permanent/.test(t)) d.kind = 'dispelled';
    else if ((m = t.match(/(\d+)\s*(round|minute|hour|day|year)/))) {
      d.kind = m[2];
      d.n = parseInt(m[1], 10);
    }
    return d;
  }

  function parseComponents(rec, text) {
    const c = rec.components || {};
    const mat = (rec.material || '').toLowerCase();
    let cost = 0;
    for (const m of mat.matchAll(/([\d,]+)\s*gp/g)) cost = Math.max(cost, num(m[1]) || 0);
    const consumed = !!c.m && (/consume/.test(mat) || /(?:spell|which the spell|the spell) consumes|consumed by the spell|are consumed|is consumed/.test(text.toLowerCase()));
    return { v: !!c.v, s: !!c.s, m: !!c.m, cost, consumed };
  }

  // ---------------------------------------------------------------- zone
  function parseArea(rec, text, range) {
    const t = text.toLowerCase();
    const col = (rec.area || '').toLowerCase();
    let a = null;
    let m;
    if ((m = col.match(/(sphere|cube|cone|line|cylinder|square)\s*([\d,]+)\s*(ft|mile)/)) || (m = col.match(/([\d,]+)\s*ft\s*(line)/))) {
      if (/^\d/.test(m[1])) a = { shape: m[2], size: num(m[1]) };
      else a = { shape: m[1], size: num(m[2]) * (m[3] === 'mile' ? 5280 : 1) };
    }
    const shapeRe = /(\d+)-foot(?:-|\s)(radius(?:,?\s*\d+-foot-(?:high|tall))?|cone|cube|line|square|emanation)?\s*(sphere|cylinder|cone|cube|line|square|radius)?/;
    // (un rayon de lumière, « bright light in a 20-foot radius », n'est pas une zone)
    if (!a) {
      for (const mm of t.matchAll(/\b(\d+)-foot[- ]radius(?:,?\s*(\d+)-foot[- ](?:high|tall))?\s*(sphere|cylinder)?/g)) {
        if (/\blight (?:in|out to|for)\s+(?:a\s+)?$|\blight\s+(?:with|to)\s+(?:a\s+)?$|\b(?:bright|dim) light[^.,]{0,12}$/.test(t.slice(Math.max(0, mm.index - 40), mm.index))) continue;
        a = { shape: mm[3] || (mm[2] ? 'cylinder' : 'sphere'), size: num(mm[1]) };
        if (mm[2]) a.size3 = num(mm[2]);
        break;
      }
    }
    if (!a && (m = t.match(/\b(\d+)-foot[- ](cone|cube|line|square)\b/))) a = { shape: m[2], size: num(m[1]) };
    if (!a && (m = t.match(/\bline (\d+) feet long/))) a = { shape: 'line', size: num(m[1]) };
    // murs : longueur, hauteur, épaisseur
    const wall = t.match(/\bwall\b[^.]*?up to (\d+) feet long,?\s*(\d+) feet (?:high|tall)(?:,? and (\d+)\s*(?:feet|foot|inch(?:es)?) thick)?/);
    if (wall && /\b(?:create|creates|conjure|raise|cause|erect|you make)\b[^.]*\bwall\b|\bwall of\b/.test(t)) {
      a = { shape: 'wall', size: num(wall[1]), size2: null, size3: num(wall[2]) };
    }
    if (a && a.shape === 'line') {
      if ((m = t.match(/(\d+) feet long and (\d+) feet wide/))) { a.size = num(m[1]); a.size2 = num(m[2]); }
    }
    if (a && a.shape === 'cylinder' && !a.size3) {
      if ((m = t.match(/(\d+) feet (?:high|tall)/)) || (m = t.match(/(\d+)-foot-(?:high|tall)/))) a.size3 = num(m[1]);
    }
    // portée "Self (15 ft)" sans zone dans la colonne
    const rm = (rec.range || '').toLowerCase().match(/self\s*\(\s*(\d+)\s*(?:ft|feet)/);
    // (« Self (5 ft) » d'un sort d'attaque : une allonge, pas une zone)
    if (!a && rm && !/^(?:melee|ranged)$/i.test(rec.attack || '') && !/make an? (?:melee|ranged) (?:spell |weapon )?attack/i.test(t)) {
      const sh = (t.match(/\b(cone|cube|line|sphere|radius)\b/) || [])[1];
      a = { shape: sh === 'radius' || !sh ? 'sphere' : sh, size: num(rm[1]) };
    }
    // portée personnelle : "à une distance de 15 pieds autour de vous" = émanation
    if (!a && range.kind === 'self' && (m = t.match(/\bto a distance of (\d+) feet|\b(\d+)-foot(?:-radius)? (?:aura|emanation)/))) {
      a = { shape: 'sphere', size: num(m[1] || m[2]) };
    }
    if (!a && range.kind === 'self') {
      for (const mm of t.matchAll(/\b(?:to a distance of|within|out to|in a|extends? (?:out )?)\s*(\d+)(?:-foot| feet)(?:-radius| radius)?\s*(?:of you|around you|from you|radius|aura|emanation)/g)) {
        const pre = t.slice(Math.max(0, mm.index - 40), mm.index);
        // pas une lumière, pas l'allonge d'un attaquant (« a creature within 5 feet of you hits you »)
        if (/\blight\s*$|\b(?:bright|dim) light[^.,]{0,12}$/.test(pre)) continue;
        // « at a creature within 30 feet of you » : une portée de visée, pas une zone
        if (/\b(?:a|an|one|the|that|another)\s+(?:\w+\s+)?(?:creature|target|object|point|ally)(?:\s+or\s+(?:an?\s+)?\w+)?\s*$/.test(pre)) continue;
        if (/^[^.,]{0,30}\bhits? you\b/.test(t.slice(mm.index + mm[0].length))) continue;
        a = { shape: 'sphere', size: num(mm[1]) };
        break;
      }
    }
    if (!a) return null;
    // plusieurs zones (« at up to four different points you can see »)
    const pc = t.match(new RegExp(`\\b(up to )?(${NUMW}) (?:different )?points\\b`));
    if (pc && num(pc[2]) > 1) { a.count = num(pc[2]); a.upTo = !!pc[1]; }
    if (range.kind === 'self' || a.shape === 'cone' || a.shape === 'line') a.origin = 'self';
    else if (/centered on (?:a|the|that|one) (?:creature|target|willing creature)|centered on (?:it|him|her)\b/.test(t)) a.origin = 'creature';
    else a.origin = 'point';
    a.size2 = a.size2 || null;
    a.size3 = a.size3 || null;
    return a;
  }

  // ---------------------------------------------------------------- jet
  function parseResolution(rec, text) {
    const t = text;
    const at = (rec.attack || '').toLowerCase();
    if (at === 'melee' || at === 'ranged') return { kind: 'attack', ability: null, attack: at };
    const sv = (rec.save || '').toLowerCase();
    let m;
    // la fiche dit « save » mais le texte commence par une attaque (Ice Knife) : l'attaque est le jet du sort
    const atkM = t.match(/make (?:an? |the )?(melee|ranged) (?:spell |weapon )?attack/i);
    const saveAt = t.search(/saving throw/i);
    if (ABIL[sv] && atkM && (saveAt < 0 || atkM.index < saveAt)) return { kind: 'attack', ability: null, attack: atkM[1].toLowerCase() };
    if (ABIL[sv]) return { kind: 'save', ability: ABIL[sv], attack: null };
    if ((m = t.match(/make an? (melee|ranged) spell attack/i))) return { kind: 'attack', ability: null, attack: m[1].toLowerCase() };
    if ((m = t.match(/(?:make|succeed on|fail|must make|must succeed on)\s+(?:a|an|on a)?\s*(strength|dexterity|constitution|intelligence|wisdom|charisma) saving throw/i)))
      return { kind: 'save', ability: ABIL[m[1].toLowerCase()], attack: null };
    if ((m = t.match(/\b(?:make|makes|succeed on)\s+an?\s+(strength|dexterity|constitution|intelligence|wisdom|charisma)\s+(?:\(\w+\)\s+)?check\b[^.]*\b(?:against your spell save dc|spell save dc)/i)))
      return { kind: 'check', ability: ABIL[m[1].toLowerCase()], attack: null };
    return { kind: 'none', ability: null, attack: null };
  }

  // ---------------------------------------------------------------- cibles
  const KIND_WORDS = '(?:creatures?|humanoids?|beasts?|objects?|undead|corpses?|plants?|weapons?|dead creatures?|fiends?|celestials?|elementals?|fey|constructs?|dragons?|giants?)';
  function kindOf(w) {
    w = (w || '').toLowerCase();
    if (/dead creature|corpse/.test(w)) return 'corpse';
    for (const k of ['humanoid', 'beast', 'object', 'undead', 'plant', 'weapon', 'fiend', 'celestial', 'elemental', 'construct', 'dragon', 'giant']) if (w.includes(k)) return k;
    if (w === 'fey') return 'fey';
    return 'creature';
  }
  const ADJ = /(?:(?:willing|single|nonmagical|magical|medium or smaller|large or smaller|huge or smaller|tiny|small|living|dead|other|hostile|friendly)\s+)*/.source;
  function parseTargets(rec, text, range, area, higher) {
    const t = text.toLowerCase();
    const tg = { kind: 'creature', count: 1, upTo: false, all: false, filters: [], scale: 0 };
    const cands = [];
    const push = (re, f) => {
      const m = t.match(re);
      if (m) cands.push({ i: m.index, m, f });
    };
    push(new RegExp(`\\b(?:each|every|all)\\s+(?:other\\s+)?(?:willing\\s+)?(${KIND_WORDS})\\b(?:\\s+of your choice)?`), (m) => { tg.all = true; tg.count = 0; tg.kind = kindOf(m[1]); });
    push(new RegExp(`\\bup to (${NUMW})\\s+${ADJ}(${KIND_WORDS})`), (m) => { tg.count = num(m[1]) || 1; tg.upTo = true; tg.kind = kindOf(m[2]); });
    push(new RegExp(`\\bany number of (?:willing\\s+)?(${KIND_WORDS})`), (m) => { tg.count = 0; tg.upTo = false; tg.all = true; tg.kind = kindOf(m[1]); });
    push(new RegExp(`\\b(?:choose|touch|target|affect|choose up to)?\\s*\\b(one|a|an|two|three|four|five|six|seven|eight|nine|ten)\\s+${ADJ}(creature|humanoid|beast|object|undead|corpse|plant|weapon|dead creature|fiend|celestial|elemental|construct|creatures|humanoids|beasts|objects)\\b`), (m) => {
      tg.count = num(m[1]) || 1;
      tg.upTo = /\bup to\b/.test(m[0]);
      tg.kind = /\bdead\s+$/.test(m[0].slice(0, m[0].lastIndexOf(m[2]))) ? 'corpse' : kindOf(m[2]);
    });
    push(/\ba point (?:you choose|of your choice|within range|that you can see)/, () => { tg.kind = 'point'; tg.count = 1; });
    // vous touchez une chose : munitions (carquois, flèches…), porte, objet
    push(new RegExp(`\\byou touch (?:(${NUMW}) to (${NUMW})|a|an|one|the|up to (${NUMW}))\\s+((?:[a-z-]+,?\\s+){0,3}?)(quivers?|arrows?|bolts?|pieces? of ammunition|ammunition|sling bullets?|doors?|windows?|gates?|chests?|pebbles?|stones?|objects?|items?|ropes?|weapons?|containers?|books?|gems?)\\b`), (m) => {
      const w = m[5];
      tg.kind = /quiver|arrow|bolt|ammunition|bullet/.test(w) ? 'ammo' : /door|window|gate/.test(w) ? 'door' : /weapon/.test(w) ? 'weapon' : 'object';
      tg.count = num(m[2] || m[3]) || 1;
      tg.upTo = !!(m[2] || m[3]);
    });
    cands.sort((a, b) => a.i - b.i);
    const selfOnly = range.kind === 'self' && !area;
    if (selfOnly) {
      // portée personnelle, mais une attaque lancée sur une créature (« at a creature within 30 feet of you »)
      if ((/\b(?:at|against|toward|towards)\s+(?:a|an|one)\s+(?:\w+\s+)?(?:creature|target|celestial|elemental|fey|fiend|undead|humanoid|beast)\b/.test(t) && (rec.attack || /\b(?:melee|ranged) (?:spell |weapon )?attack\b/.test(t))) || /\b(?:the next time|the first time|whenever|when) you (?:hit (?:a|an|one) (?:creature|target)|make an? (?:melee|ranged) (?:weapon |spell )?attack)\b/.test(t)) tg.kind = 'creature';
      else tg.kind = 'self';
    } else if (area && !cands.some((c) => /each|every|all|any number|up to/.test(c.m[0]))) {
      tg.all = true;
      tg.count = 0;
      tg.kind = 'creature';
    } else if (cands.length) {
      // dans une zone, la règle « chaque créature » prime
      const pick = area ? cands.find((c) => /each|every|all|any number/.test(c.m[0])) || cands.find((c) => /up to/.test(c.m[0])) || cands[0] : cands[0];
      pick.f(pick.m);
      const sentence = sentenceAround(t, pick.i);
      if (/\byou can see\b/.test(sentence)) tg.filters.push('eye');
      if (/\bwilling\b/.test(sentence)) tg.filters.push('willing');
      if (/(?:creatures?|targets?|humanoids?|beasts?|objects?) of your choice|creatures? (?:that )?you (?:choose|designate)|you designate|any number of creatures you/.test(sentence) && (tg.all || tg.upTo || tg.count > 1)) tg.filters.push('chosen');
    } else if (range.kind === 'self') {
      tg.kind = 'self';
    }
    if (tg.kind === 'point' && area) { tg.all = true; tg.count = 0; tg.kind = 'creature'; }
    // la cible, puis d'autres qui en partent (« then leaps to up to three other creatures within 30 feet of the first »)
    const om = t.match(new RegExp(`\\b(?:up to |as many as )?(${NUMW}) other (?:creatures|targets)\\b[^.]*?\\bwithin \\d+ feet of (?:the first|it|that (?:creature|target)|the (?:original|first|initial) target)`));
    if (om && !tg.all && num(om[1]) > 0) { tg.count = (tg.count || 1) + num(om[1]); tg.upTo = true; }
    // des munitions : leur nombre (« twelve pieces of ammunition »)
    if (tg.kind === 'ammo') {
      const n = Math.max(0, ...[...t.matchAll(new RegExp(`\\b(${NUMW})\\s+pieces? of ammunition`, 'g'))].map((x) => num(x[1]) || 0));
      if (n > 1) { tg.count = n; tg.upTo = false; }
    }
    if (higher && /(?:target|choose|affect|ward|bless)\s+(?:one|an)\s+additional\s+(?:creature|humanoid|beast|target|object|undead|willing creature|creature of your choice)|one additional (?:creature|target|humanoid|beast|undead)/.test(higher.toLowerCase())) tg.scale = 1;
    tg.filters = [...new Set(tg.filters)];
    return tg;
  }
  function sentenceAround(t, i) {
    const a = t.lastIndexOf('.', i);
    const b = t.indexOf('.', i);
    return t.slice(a + 1, b < 0 ? undefined : b);
  }

  // ---------------------------------------------------------------- objets
  function rollObjects(phrase) {
    const ph = phrase.toLowerCase();
    const out = [];
    let m;
    if (/\binitiative\b/.test(ph)) out.push('initiative');
    if (/\battack rolls?\b/.test(ph)) out.push(/\bmelee\b/.test(ph) && !/\branged\b/.test(ph) ? 'attack:melee' : /\branged\b/.test(ph) && !/\bmelee\b/.test(ph) ? 'attack:ranged' : 'attack');
    const saveRe = /(?:(strength|dexterity|constitution|intelligence|wisdom|charisma)\s+)?(?:saving throws?|saves?)\b/g;
    while ((m = saveRe.exec(ph))) out.push(m[1] ? 'save:' + ABIL[m[1]] : 'save');
    const checkRe = /(?:(strength|dexterity|constitution|intelligence|wisdom|charisma)\s+)?(?:\([\w\s]+\)\s+)?(?:ability\s+)?checks?\b/g;
    while ((m = checkRe.exec(ph))) out.push(m[1] ? 'check:' + ABIL[m[1]] : 'check');
    if (/\bdamage rolls?\b/.test(ph)) out.push('damage');
    if (/\b(?:ac|armor class)\b/.test(ph)) out.push('ac');
    const conds = ph.match(new RegExp(`against (?:being |effects that would )?(?:${CO})|against (?:${CO})`, 'g'));
    if (conds) for (const c of conds) for (const k of CONDS) if (c.includes(k)) out.push(k);
    return [...new Set(out)];
  }
  function splitList(s, vocab) {
    return vocab.filter((v) => new RegExp(`\\b${v}\\b`).test(s));
  }

  // ------------------------------------------------------------ quantités
  const DICE_RE = '(\\d+)d(\\d+)(?:\\s*\\+\\s*(\\d+|your spellcasting ability modifier))?';
  function qtyDice(m, base = 1) {
    const q = { dice: { n: parseInt(m[base], 10), d: parseInt(m[base + 1], 10) } };
    if (m[base + 2]) {
      if (/modifier/.test(m[base + 2])) q.mod = true;
      else q.bonus = parseInt(m[base + 2], 10);
    }
    return q;
  }

  // ------------------------------------------------------------ règles
  // Chaque règle : expression régulière (globale) + fabrique de clause(s).
  const R = [];
  const rule = (re, make, opt = {}) => R.push(Object.assign({ re, make }, opt));

  // Deux dés différents : « 2d8 + 1d6 damage » (le type peut venir d'un tirage : Chaos Bolt)
  rule(new RegExp(`\\b(\\d+)d(\\d+)\\s*\\+\\s*(\\d+)d(\\d+)\\s+(?:(${ENLIST})\\s+)?damage`, 'gi'), (m, ctx) => {
    const types = m[5] ? splitList(m[5].toLowerCase(), ENERGIES) : ctx.chosenTypes;
    return { verb: 'inflict', objects: types.length ? types : ['damage'], op: types.length > 1 ? 'or' : 'and', qty: { dice: { n: +m[1], d: +m[2] }, plus: { n: +m[3], d: +m[4] } }, sum: true };
  }, { kind: 'damage' });
  // Dégâts typés
  rule(new RegExp(`${DICE_RE}\\s+(?:extra\\s+|additional\\s+)?(?:nonmagical\\s+|magical\\s+)?(${ENLIST})\\s+damage`, 'gi'), (m) => ({
    verb: 'inflict', objects: splitList(m[4].toLowerCase(), ENERGIES), op: /\bor\b/.test(m[4].toLowerCase()) ? 'or' : 'and', qty: qtyDice(m),
  }), { kind: 'damage' });
  // Dégâts d'un type choisi / déclencheur
  rule(new RegExp(`${DICE_RE}\\s+(?:extra\\s+|additional\\s+)?damage(?: of the (?:type you chose|chosen type|triggering type|same type|type)| of that type)?`, 'gi'), (m, ctx) => {
    const types = ctx.chosenTypes;
    return { verb: 'inflict', objects: types.length ? types : ['damage'], op: types.length > 1 ? 'or' : 'and', qty: qtyDice(m) };
  }, { kind: 'damage' });
  // « bludgeoning damage equal to 1d6 + your spellcasting ability modifier »
  rule(new RegExp(`(${ENLIST})\\s+damage equal to ${DICE_RE}`, 'gi'), (m) => ({
    verb: 'inflict', objects: splitList(m[1].toLowerCase(), ENERGIES), op: /\bor\b/.test(m[1].toLowerCase()) ? 'or' : 'and', qty: qtyDice(m, 2),
  }), { kind: 'damage' });
  // Dégâts fixes
  rule(new RegExp(`\\b(?:takes?|deals?|dealing|taking)\\s+(\\d+)\\s+(${ENLIST})\\s+damage`, 'gi'), (m) => ({
    verb: 'inflict', objects: splitList(m[2].toLowerCase(), ENERGIES), op: /\bor\b/.test(m[2]) ? 'or' : 'and', qty: { n: parseInt(m[1], 10) },
  }), { kind: 'damage' });

  // Soins
  rule(new RegExp(`regains?\\s+(?:a number of\\s+)?hit points equal to ${DICE_RE}`, 'gi'), (m) => ({ verb: 'boost', objects: ['hp'], qty: qtyDice(m) }), { selfable: true });
  rule(new RegExp(`regains?\\s+${DICE_RE}\\s+hit points`, 'gi'), (m) => ({ verb: 'boost', objects: ['hp'], qty: qtyDice(m) }), { selfable: true });
  rule(new RegExp(`\\brestores?\\s+${DICE_RE}\\s+hit points`, 'gi'), (m) => ({ verb: 'boost', objects: ['hp'], qty: qtyDice(m) }));
  rule(/regains?\s+(\d+)\s+hit points/gi, (m) => ({ verb: 'boost', objects: ['hp'], qty: { n: parseInt(m[1], 10) } }), { selfable: true });
  rule(/regains?\s+(?:all\s+(?:of\s+)?(?:its|their|your)\s+hit points|hit points equal to (?:its|their) hit point maximum)/gi, () => ({ verb: 'boost', objects: ['hp'], qty: { op: 'all' } }), { selfable: true });
  rule(/regains?\s+hit points equal to half(?![^.]*\bdamage\b)/gi, () => ({ verb: 'boost', objects: ['hp'], qty: { op: 'half' } }), { selfable: true });
  // un renvoi au résultat : « regain hit points equal to half the necrotic damage dealt »
  rule(/regains?\s+(?:a number of\s+)?hit points equal to (half |twice )?(?:of )?(?:the )?(?:amount of )?(?:\w+ )?damage (?:dealt|taken|inflicted|done|it deals|you take|the target takes)/gi, (m) => ({
    verb: 'boost', objects: ['hp'], qty: Object.assign({ of: 'damage' }, m[1] && /half/i.test(m[1]) ? { op: 'half' } : m[1] ? { op: 'times', n: 2 } : {}),
  }), { selfable: true });
  // « fire damage equal to your spellcasting ability modifier »
  rule(new RegExp(`(${ENLIST})\\s+damage equal to your spellcasting ability modifier`, 'gi'), (m) => ({ verb: 'inflict', objects: splitList(m[1].toLowerCase(), ENERGIES), qty: { mod: true } }), { kind: 'damage' });
  rule(new RegExp(`${DICE_RE}\\s+temporary hit points|(\\d+)\\s+temporary hit points|temporary hit points equal to ${DICE_RE}`, 'gi'), (m) => {
    let q;
    if (m[1]) q = qtyDice(m, 1);
    else if (m[4]) q = { n: parseInt(m[4], 10) };
    else if (m[5]) q = qtyDice(m, 5);
    return { verb: 'boost', objects: ['temphp'], qty: q };
  }, { selfable: true });
  rule(/temporary hit points equal to your spellcasting ability modifier/gi, () => ({ verb: 'boost', objects: ['temphp'], qty: { mod: true } }), { selfable: true });
  rule(/hit point maximum (?:also )?(?:increases|is increased|rises) by (\d+)(?!d)|increase(?:s)? (?:its|their|the target's) hit point maximum by (\d+)(?!d)/gi, (m) => ({ verb: 'boost', objects: ['hpmax'], qty: { n: parseInt(m[1] || m[2], 10) } }), { selfable: true });
  rule(new RegExp(`hit point maximum (?:also )?(?:increases|is increased|rises) by ${DICE_RE}`, 'gi'), (m) => ({ verb: 'boost', objects: ['hpmax'], qty: qtyDice(m) }), { selfable: true });
  rule(/hit point maximum (?:is reduced|decreases)|reduc\w+ (?:its|the target's|their) hit point maximum/gi, () => ({ verb: 'inflict', objects: ['hpmax'] }));

  // États imposés
  rule(new RegExp(`\\b(?:is|be|are|becomes?|becoming|being|falls?|fall|knocked|knocks?|knock|turns?|remains?|is left|been|left)\\s+(?:\\w+\\s+){0,2}?(${COLIST})\\b`, 'gi'), (m, ctx) => {
    // la proposition qui porte l'état : depuis la dernière virgule (« While there, the target is incapacitated »)
    // (« can't see or hear anything beyond it and is restrained » : la négation porte sur l'autre verbe)
    const before = ctx.sentence.slice(Math.max(0, m.index - 42), m.index).toLowerCase().split(/^(?:is|are|becomes?|falls?)\b/i.test(m[0]) ? /[,;:]|\band\s*$/ : /[,;:]/).pop();
    if (/(immune|immunity|can't|cannot|isn't|aren't|against|already|while|unless|\bif\b|\bend|remove|cure|no longer|not\s*$|whether|condition|benefit|impossible|as if|appears? to)/.test(before)) return null;
    if (/\b(?:no longer|not|never|already)\b|n't\b/.test(m[0].toLowerCase())) return null;
    // le sujet est une chose (« the portal is invisible ») : ce n'est pas un état imposé
    if (/^\s*(?:the|a|an|its|this|that)?\s*(?:\w+\s+)?(?:portal|door|doorway|entrance|object|sensor|eye|image|illusion|duplicate|double|hand|weapon|sphere|wall|cloud|structure|chest|servant|trap|glyph|rune|symbol|circle|rope)\s*$/.test(before)) return null;
    // « you are blinded » : la règle suivante (pour vous)
    if (/\byou\s*$/.test(before)) return null;
    return { verb: 'impose', objects: splitList(m[1].toLowerCase(), CONDS), op: /\bor\b/.test(m[1]) ? 'or' : 'and' };
  });
  // « you are blinded and deafened », « you become invisible » : un état pour vous
  rule(new RegExp(`\\byou (?:are|become|fall|remain)\\s+(?:\\w+\\s+){0,2}?(${COLIST})\\b`, 'gi'), (m, ctx) => {
    const before = ctx.sentence.slice(Math.max(0, m.index - 42), m.index).toLowerCase().split(/[,;:]/).pop();
    if (/(immune|immunity|can't|cannot|against|already|while|unless|\bif\b|\bend|remove|cure|no longer|whether|condition|benefit|impossible|as if)/.test(before)) return null;
    if (/\b(?:no longer|not|never)\b|n't\b/.test(m[0].toLowerCase())) return null;
    return { verb: 'impose', objects: splitList(m[1].toLowerCase(), CONDS), op: /\bor\b/.test(m[1]) ? 'or' : 'and', recipient: 'self', gate: 'always' };
  });
  // se libérer : « can use its action to make a Strength check against your spell save DC, freeing itself on a success »
  rule(/\b(?:can|may) use (?:its|their|an) action to (?:try to (?:escape|break free)[^.]*?|make an? )(strength|dexterity|constitution|intelligence|wisdom|charisma)? ?(?:\((?:athletics|acrobatics)\) )?(?:check|saving throw)?[^.]*?(?:spell save dc|escape|free|break)/gi, (m, ctx) => {
    const s = ctx.sentence.toLowerCase();
    if (!/\bfree|\bescape|\bbreak|\bends?\b|\bno longer\b/.test(s + ' ' + (ctx.next || '').toLowerCase())) return null;
    return { verb: 'end', objects: splitList(s, CONDS), escape: { kind: 'check', ability: m[1] ? ABIL[m[1].toLowerCase()] : 'str' } };
  });
  rule(/\b(?:has|have|gains?|suffers?|subjected to)\s+the\s+(\w+)\s+condition/gi, (m) => (CONDS.includes(m[1].toLowerCase()) ? { verb: 'impose', objects: [m[1].toLowerCase()] } : null));
  rule(/\b(?:(\w+) levels? of exhaustion|suffers? (?:one|a) level of exhaustion)/gi, (m) => ({ verb: 'impose', objects: ['exhaustion'], qty: num(m[1]) > 1 ? { n: num(m[1]) } : null }));

  rule(new RegExp(`roll ${DICE_RE};? the total is how many hit points`, 'gi'), (m, ctx) => { ctx.pool = qtyDice(m); return null; });

  // Immunités / résistances / vulnérabilités
  rule(/immun(?:e|ity) to ([^.;]{1,140})/gi, (m, ctx) => {
    const before = ctx.sentence.slice(Math.max(0, m.index - 30), m.index).toLowerCase();
    if (/(?:creatures?|undead|that (?:are|is)|who (?:are|is)|which (?:are|is))\s*$/.test(before)) return null;
    // « Creatures that … are immune to poison automatically succeed » : une condition, pas un effet
    if (/\b(?:that|who|which)\b/.test(ctx.sentence.slice(0, m.index).split(/[,;]/).pop())) return null;
    // la phrase d'immunité s'arrête à la proposition suivante (« …, and creatures are deafened »)
    const ph = m[1].toLowerCase().split(/,?\s+(?:and|but|while|until|as long as)\s+(?=(?:creatures?|it|they|the|you|any|each|a|an)\b(?! (?:charmed|frightened|poisoned|condition)))|\s+(?:while|until|for the duration)\b/)[0].replace(new RegExp(`(?:${ENLIST}) damage`, 'g'), ' ');
    const objs = splitList(ph, CONDS);
    if (/\bpoison\b(?! damage)/.test(ph) && !objs.includes('poisoned')) objs.push('poisoned');
    if (/\bdisease/.test(ph)) objs.push('disease');
    return objs.length ? { verb: 'immune', objects: [...new Set(objs)] } : null;
  }, { selfable: true });
  rule(new RegExp(`can't be (${COLIST})`, 'gi'), (m, ctx) => {
    const before = ctx.sentence.slice(Math.max(0, m.index - 30), m.index).toLowerCase();
    if (/(?:creatures?|undead|that|who|which)\s*$/.test(before)) return null;
    return { verb: 'immune', objects: splitList(m[1].toLowerCase(), CONDS) };
  }, { selfable: true });
  rule(new RegExp(`immun(?:e|ity) to (${ENLIST}) damage`, 'gi'), (m) => ({ verb: 'immune', objects: splitList(m[1].toLowerCase(), ENERGIES) }), { selfable: true });
  rule(new RegExp(`resistance (?:to|against) (${ENLIST}) damage`, 'gi'), (m) => ({ verb: 'resist', objects: splitList(m[1].toLowerCase(), ENERGIES) }), { selfable: true });
  rule(/resistance to (?:all damage|the triggering damage type|damage of the chosen type|that damage type|(?:non)?magical damage|the chosen damage type)/gi, (m, ctx) => ({
    verb: 'resist', objects: /chosen|triggering|that damage/.test(m[0].toLowerCase()) && ctx.chosenTypes.length ? ctx.chosenTypes : ['damage'], op: ctx.chosenTypes.length > 1 ? 'or' : 'and',
  }), { selfable: true });
  rule(new RegExp(`vulnerab\\w+ to (${ENLIST}) damage`, 'gi'), (m) => ({ verb: 'vulnerable', objects: splitList(m[1].toLowerCase(), ENERGIES) }));

  // Fin d'effets
  rule(new RegExp(`(?<=\\b(?:if|while) (?:the|a|that) (?:creature|target) is )(${COLIST})(?=,? (?:the|that) condition ends)`, 'gi'), (m) => ({ verb: 'end', objects: splitList(m[1].toLowerCase(), CONDS), op: 'and' }));
  rule(new RegExp(`\\b(?:end|ends|remove|removes|cure|cures|cured of|neutralize|neutralizes|lift|lifts|suppress|suppresses|free)\\b\\s+(?:either\\s+)?(?:one|any|all|every|each|a|the)?\\s*(?:\\w+\\s+){0,3}?(diseases?|conditions?|curses?|poisons?|spells?|magical effects?|(?:${CO})|exhaustion|charm|petrification|blindness|deafness|paralysis)\\b`, 'gi'), (m, ctx) => {
    const after = ctx.sentence.slice(m.index, m.index + m[0].length + 140).toLowerCase();
    if (/^\s*(?:cast|spell)\b/i.test(ctx.sentence.slice(m.index + m[0].length))) return null;
    if (/\b(?:end|ends)\s+(?:the|this)\s+spell|end the effect|ends? (?:the )?(?:spell|effect) (?:on|early)/.test(m[0].toLowerCase())) return null;
    const objs = [];
    // le complément peut énumérer plusieurs choses : "one disease or one condition"
    const w = (m[1] + ' ' + (after.split('.')[0].match(/^[^,;]*?\b(?:or|and)\b[^,;]*/) || [''])[0]).toLowerCase();
    if (/disease/.test(w)) objs.push('disease');
    if (/\bpoison/.test(w)) objs.push('poisoned');
    if (/curse/.test(w)) objs.push('curse');
    if (/spell|magical effect/.test(w)) objs.push('magic');
    if (/charm/.test(w)) objs.push('charmed');
    if (/petrif/.test(w)) objs.push('petrified');
    if (/exhaustion/.test(w)) objs.push('exhaustion');
    // le nom de l'état : « ends the blindness », « ends blindness, deafness, and any diseases »
    const wl = after.split('.')[0];
    if (/\bblindness\b/.test(wl)) objs.push('blinded');
    if (/\bdeafness\b/.test(wl)) objs.push('deafened');
    if (/\bparalysis\b/.test(wl)) objs.push('paralyzed');
    if (/\b(?:blindness|deafness|paralysis)\b/.test(wl) && /\bdiseases?\b/.test(wl)) objs.push('disease');
    for (const k of CONDS) if (new RegExp(`\\b${k}\\b`).test(w)) objs.push(k);
    if (/condition/.test(w)) {
      const lst = splitList(after + ' ' + (ctx.next || '').toLowerCase(), CONDS);
      objs.push(...(lst.length ? lst : ['incapacitated']));
    }
    if (!objs.length) return null;
    return { verb: 'end', objects: [...new Set(objs)], op: !/\ball\b/.test(m[0].toLowerCase()) && (/\beither\b|\bone\b/.test(m[0].toLowerCase()) || /\bor\b/.test(after)) ? 'or' : 'and' };
  });
  rule(/\b(?:any|each|every)\s+(?:spell|magical effect)[^.]*?\bends\b|\bdispel(?:s|led)?\b(?! magic\b)|\bdispels? magic\b/gi, () => ({ verb: 'end', objects: ['magic'] }));
  rule(/spell fails and has no effect|interrupt a creature in the process of casting/gi, () => ({ verb: 'prevent', objects: ['magic'] }));

  // Avantage / désavantage
  rule(/\b(?:has|have|gains?|gain|with|makes? [^.]{0,40}?with)\s+(advantage|disadvantage)\s+on\s+([^.;]+)/gi, (m) => {
    const phrase = m[2].split(/\b(?:until|for the duration|while|when|that|if|as long|before)\b/)[0];
    const objs = rollObjects(phrase);
    if (!objs.length) return null;
    // « on saving throws against effects that cause any of the following conditions: blinded, charmed… »
    if (/\bagainst\b/.test(m[2]) && objs.some((o) => /^save/.test(o))) {
      for (const k of CONDS) if (new RegExp(`\\b${k}\\b`).test(m[2].toLowerCase()) && !objs.includes(k)) objs.push(k);
    }
    return { verb: m[1].toLowerCase(), objects: objs };
  }, { selfable: true });
  rule(/\bmakes? (?:all |every )?((?:strength|dexterity|constitution|intelligence|wisdom|charisma|ability|attack) (?:saving throws|checks|rolls)) with (advantage|disadvantage)/gi, (m) => {
    const objs = rollObjects(m[1]);
    return objs.length ? { verb: m[2].toLowerCase(), objects: objs } : null;
  }, { selfable: true });
  rule(/\b(attack rolls?|melee attack rolls?|ranged attack rolls?) (?:made )?against (?:it|you|them|(?:the|that|an|any|each) [\w\s]{1,40}?)\s+(?:have|has)\s+(advantage|disadvantage)/gi, (m) => ({
    verb: m[2].toLowerCase(), objects: rollObjects(m[1]), recipient: 'against',
  }));

  // Bonus / malus chiffrés
  rule(/\+(\d+) bonus to ([^.;,]+)/gi, (m) => {
    const objs = rollObjects(m[2].split(/\b(?:until|for the duration|while|when|if)\b/)[0]);
    return objs.length ? { verb: 'boost', objects: objs, qty: { n: parseInt(m[1], 10) } } : null;
  }, { selfable: true });
  rule(/[−–-](\d+) penalty to ([^.;,]+)/gi, (m) => {
    const objs = rollObjects(m[2].split(/\b(?:until|for the duration|while|when|if)\b/)[0]);
    return objs.length ? { verb: 'inflict', objects: objs, qty: { n: parseInt(m[1], 10) } } : null;
  });
  rule(/\b(?:base )?AC (?:can't be less than|becomes|of|equal to|is) (\d+)/g, (m) => ({ verb: 'boost', objects: ['ac'], qty: { op: 'set', n: parseInt(m[1], 10) } }), { selfable: true });
  rule(/roll(?:s)? (?:a |the )?d(\d+) and add the number rolled to ([^.;]+)/gi, (m) => {
    const objs = rollObjects(m[2]);
    return objs.length ? { verb: 'boost', objects: objs, qty: { dice: { n: 1, d: parseInt(m[1], 10) } } } : null;
  }, { selfable: true });
  // « can add 1d8 to its initiative rolls », « subtract 1d4 from the next saving throw it makes »
  rule(/\badds? (\d+)d(\d+) to (?:its|their|your|the|one|any) ([^.;]+)/gi, (m) => {
    const objs = rollObjects(m[3].split(/\b(?:until|for the duration|while|when|if|before)\b/)[0] + (/initiative/i.test(m[3]) ? ' initiative' : ''));
    return objs.length ? { verb: 'boost', objects: objs, qty: { dice: { n: +m[1], d: +m[2] } } } : null;
  }, { selfable: true });
  rule(/\bsubtracts? (\d+)d(\d+) from (?:the next |its |their |your |the |one )?([^.;]+)/gi, (m) => {
    const objs = rollObjects(m[3].split(/\b(?:until|for the duration|while|when|if|before)\b/)[0]);
    return objs.length ? { verb: 'inflict', objects: objs, qty: { dice: { n: +m[1], d: +m[2] } } } : null;
  });
  rule(/roll(?:s)? (?:a |the )?d(\d+) and subtract the number rolled from ([^.;]+)/gi, (m) => {
    const objs = rollObjects(m[2]);
    return objs.length ? { verb: 'inflict', objects: objs, qty: { dice: { n: 1, d: parseInt(m[1], 10) } } } : null;
  });

  rule(/\b(?:gains?|take|takes) (?:an |one )?additional (bonus action|action|reaction)\b/gi, (m) => ({ verb: 'boost', objects: [m[1].toLowerCase() === 'bonus action' ? 'bonus' : m[1].toLowerCase()] }), { selfable: true });

  // Vitesse et déplacements
  rule(/speed (?:is |becomes )?(?:reduced|decreases?) by (\d+) feet/gi, (m) => ({ verb: 'inflict', objects: ['speed'], qty: { n: parseInt(m[1], 10) } }));
  rule(/speed is halved|halves? (?:its|the creature's|the target's|their) speed|speed (?:is )?reduced by half/gi, () => ({ verb: 'inflict', objects: ['speed'], qty: { op: 'half' } }));
  // le déplacement coûte plus cher : « must spend 4 feet of movement for every 1 foot it moves »,
  // « Each foot that a creature moves through the mud costs 4 feet of movement » = vitesse · ¼
  rule(/\bspends? (\d+|two|three|four) feet of movement for (?:every|each) (?:1 |one )?foot\b|\beach foot (?:that )?(?:a creature|it) moves[^.]*?\bcosts? (\d+|two|three|four) feet of movement\b|\bspend (1|one) extra foot of movement for each foot\b/gi, (m) => {
    const k = m[3] ? 2 : num(m[1] || m[2]) || +(m[1] || m[2]);
    // (une propriété du terrain : elle ne dépend pas du jet)
    return k > 1 ? { verb: 'inflict', objects: ['speed'], qty: { frac: [1, k] }, gate: 'always' } : null;
  });
  // fuir : « must take the Dash action and move away from you », « use its reaction … to move as far as its speed allows away from you »
  rule(/\bmust (?:take the dash action and )?move away from you\b|\bmust (?:immediately )?use its reaction[^.]*?\bto move as far as its speed allows away from you\b/gi, () => ({ verb: 'push', objects: [], qty: { op: 'all' }, flee: true }));
  // une valeur de caractéristique fixée : « the creature's Intelligence and Charisma scores become 1 »,
  // « its Intelligence becomes 6 », « The target gains an Intelligence of 10 », « your Strength drops to 3 »
  rule(/\b(strength|dexterity|constitution|intelligence|wisdom|charisma)(?: and (strength|dexterity|constitution|intelligence|wisdom|charisma))?(?: scores?)? (?:becomes?|drops? to|is reduced to) (\d+)\b|\bgains? an? (strength|dexterity|constitution|intelligence|wisdom|charisma)(?: score)? of (\d+)\b/gi, (m) => {
    const abs = [m[1], m[2], m[4]].filter(Boolean).map((a) => 'score:' + ABIL[a.toLowerCase()]);
    return { verb: 'transform', objects: abs, qty: { n: +(m[3] || m[5]) } };
  }, { selfable: true });
  // « it acts in whatever manner it chooses for 3d6 minutes » : vous n'avez plus le contrôle
  rule(/\bacts in whatever manner it chooses\b/gi, () => ({ verb: 'end', objects: ['control'] }));
  // « doesn't provoke opportunity attacks »
  rule(/\b(?:doesn't|does not|don't|do not|without) provok(?:e|ing) opportunity attacks\b/gi, () => ({ verb: 'prevent', objects: ['opportunity'] }), { selfable: true });
  rule(/speed (?:becomes|is reduced to|drops to|is) 0\b|speed of 0/gi, () => ({ verb: 'inflict', objects: ['speed'], qty: { op: 'set', n: 0 } }));
  rule(/\b(?:walking )?speed (?:becomes|changes to) ([1-9]\d*) feet/gi, (m) => ({ verb: 'boost', objects: ['speed'], qty: { op: 'set', n: parseInt(m[1], 10) } }), { selfable: true });
  // réussite ou échec d'office : « your spell attacks … automatically hit », « automatically fails Dexterity saving throws »
  rule(/\b((?:spell |weapon |melee |ranged )?attacks?(?: rolls?)?)\b[^.;]{0,60}?\bautomatically (hit|miss)\b/gi, (m) => ({ verb: m[2].toLowerCase() === 'hit' ? 'boost' : 'inflict', objects: rollObjects(m[1]).length ? rollObjects(m[1]) : ['attack'], qty: { op: 'all' } }), { selfable: true });
  rule(/\bautomatically (succeeds?|fails?) (?:on )?((?:\w+ ){0,3}(?:saving throws?|checks?))/gi, (m, ctx) => {
    // « Creatures that don't need to breathe … automatically succeed » : une exception, pas un effet
    if (/\b(?:that|who|which)\b/.test(ctx.sentence.slice(0, m.index).split(/[,;]/).pop())) return null;
    const objs = rollObjects(m[2]);
    return objs.length ? { verb: /succeed/i.test(m[1]) ? 'boost' : 'inflict', objects: objs, qty: { op: 'all' } } : null;
  }, { selfable: true });
  // les dégâts grossissent pendant le sort (« each time you do, the damage of the beam increases by 2d10 »)
  rule(new RegExp(`\\bdamage(?: of (?:the |your |this )?\\w+)? increases by ${DICE_RE}`, 'gi'), (m, ctx) => (/when you reach|certain levels|\b\d+(?:st|nd|rd|th) level|spell slot/i.test(ctx.sentence) ? null : { verb: 'boost', objects: ['damage'], qty: qtyDice(m) }));
  // un état donné par un verbe (« It deafens you and other creatures in its area »)
  const COND_VERB = { deafens: 'deafened', blinds: 'blinded', frightens: 'frightened', charms: 'charmed', stuns: 'stunned', paralyzes: 'paralyzed', restrains: 'restrained', petrifies: 'petrified', incapacitates: 'incapacitated', poisons: 'poisoned', grapples: 'grappled' };
  rule(new RegExp(`\\b(?:it|that|this|the (?:\\w+ )?(?:cloud|light|sound|wind|noise|flash|spell|area))\\s+(${Object.keys(COND_VERB).join('|')})\\b`, 'gi'), (m) => ({ verb: 'impose', objects: [COND_VERB[m[1].toLowerCase()]] }));
  // vieillir (« age 10 years », « grows younger by 5 years »)
  rule(new RegExp(`\\b(?:ages?|aged) (?:by )?(${NUMW}|\\d+) years\\b|\\bgrows? (older|younger) by (${NUMW}|\\d+) years\\b`, 'gi'), (m) => ({ verb: m[2] && /younger/i.test(m[2]) ? 'inflict' : 'boost', objects: ['age'], qty: { n: num(m[1] || m[3]), unit: 'year' } }), { selfable: true });
  // partager les dégâts (« it takes only half of that damage, and you take the other half »)
  rule(/\btakes? (?:only )?half (?:of )?(?:that|the|this|the triggering) damage\b/gi, () => ({ verb: 'resist', objects: ['damage'] }), { selfable: true });
  rule(/\byou take (?:the other half|the rest(?: of (?:the|that) damage)?|the same amount of damage|that damage instead)\b/gi, (m) => ({ verb: 'inflict', objects: ['damage'], qty: /half|rest/.test(m[0].toLowerCase()) ? { op: 'half' } : null, recipient: 'self', gate: 'always' }));
  // portails liés : ce qui entre par l'un sort par l'autre
  rule(/\b(?:enters?|passes? through|steps? into) (?:one|either|a|the first) (?:portal|doorway|gate|door|circle)\b[^.]*\b(?:exits?|emerges?|appears?|steps? out)\b[^.]*\bthe other\b/gi, () => ({ verb: 'teleport', objects: [] }));
  // « The area is difficult terrain »
  rule(/\b(?:is|are|becomes?|counts? as)\s+difficult terrain\b/gi, () => ({ verb: 'create', objects: ['terrain'] }));
  rule(/speed increases by (\d+) feet|increase (?:its|your|their) speed by (\d+)/gi, (m) => ({ verb: 'boost', objects: ['speed'], qty: { n: parseInt(m[1] || m[2], 10) } }), { selfable: true });
  rule(/speed (?:is )?doubled|doubles? (?:its|your|their) speed/gi, () => ({ verb: 'boost', objects: ['speed'], qty: { op: 'times', n: 2 } }), { selfable: true });
  rule(/(flying|swimming|climbing|burrowing) speed (?:of (\d+) feet|equal to)/gi, (m) => ({
    verb: 'boost', objects: [{ flying: 'fly', swimming: 'swim', climbing: 'climb', burrowing: 'burrow' }[m[1].toLowerCase()]], qty: m[2] ? { n: parseInt(m[2], 10) } : null,
  }), { selfable: true });
  rule(/jump distance is (doubled|tripled)/gi, (m) => ({ verb: 'boost', objects: ['jump'], qty: { op: 'times', n: m[1] === 'doubled' ? 2 : 3 } }), { selfable: true });
  rule(/\bteleport\w*\b(?:[^.]*?(?:up to|within)\s+(\d[\d,]*)\s+(feet|miles?))?/gi, (m, ctx) => {
    const objs = /\bplane\b|plane of existence/.test(ctx.sentence.toLowerCase()) ? ['plane'] : [];
    return { verb: 'teleport', objects: objs, qty: m[1] ? { op: 'upto', n: num(m[1]), unit: /mile/.test(m[2]) ? 'mile' : '' } : null };
  }, { selfable: true });
  rule(/\b(?:push(?:ed|es)?|flung|hurled|knocked back)\b(?:\s+\w+){0,4}?\s+(?:up to\s+)?(\d+)\s+feet/gi, (m) => ({ verb: 'push', qty: { n: parseInt(m[1], 10) } }));
  rule(/\bpull(?:ed|s)?\b(?:\s+\w+){0,4}?\s+(?:up to\s+)?(\d+)\s+feet/gi, (m) => ({ verb: 'pull', qty: { n: parseInt(m[1], 10) } }));
  rule(/\b(?:you can )?move (?:the|it|that|a|an|one)\s+(?:target|creature|object|item)[^.]*?(?:up to )?(\d+) feet|rises? vertically,? up to (\d+) feet/gi, (m) => ({ verb: 'move', qty: { op: 'upto', n: parseInt(m[1] || m[2], 10) } }));
  // une zone ou une créature magique que l'on déplace (« you can move the sphere up to 30 feet »)
  const MOVABLE = { sphere: 'sphere', cloud: 'cloud', fog: 'cloud', wall: 'wall', hand: 'hand', weapon: 'weapon', flames: 'fire', fire: 'fire', light: 'light', lights: 'light', cube: 'cube', cylinder: 'cylinder', storm: 'cloud', eye: 'sensor', sensor: 'sensor', disk: 'object', globe: 'sphere', blade: 'weapon', beam: 'zone', area: 'zone', emanation: 'zone', aura: 'zone' };
  const MOV = Object.keys(MOVABLE).join('|');
  rule(new RegExp(`\\byou can (?:use a bonus action to |use your action to |as a bonus action, |as an action, )?move (?:the|it|that|this|your) ?(${MOV})?\\b[^.]*?(?:up to )?(\\d+) feet`, 'gi'), (m, ctx) => {
    const target = m[1] ? MOVABLE[m[1].toLowerCase()] : null;
    // « move it up to 60 feet » : la chose du sort citée dans la phrase, sinon sa zone
    const named = (ctx.sentence.toLowerCase().match(new RegExp(`\\b(${MOV})\\b`)) || [])[1];
    const id = target || (named ? MOVABLE[named] : 'zone');
    return { verb: 'move', objects: [id], qty: { op: 'upto', n: parseInt(m[2], 10) } };
  });
  // options d'invocation : « Two beasts of challenge rating 1 or lower »
  rule(SC.entities.OPTION_RE, (m) => {
    const e = SC.entities.optionEntity(m);
    return { verb: 'summon', objects: [e.kind], entity: { count: e.count, cr: e.cr } };
  });

  // Sens
  rule(/darkvision (?:out )?to a range of (\d+) feet/gi, (m) => ({ verb: 'perceive', objects: ['darkness'], qty: { n: parseInt(m[1], 10) } }), { selfable: true });
  rule(/truesight (?:out )?to a range of (\d+) feet/gi, (m) => ({ verb: 'perceive', objects: ['truesight'], qty: { n: parseInt(m[1], 10) } }), { selfable: true });
  rule(/\bsee invisible creatures|\bsee (?:creatures and objects that are )?invisible|see into the ethereal plane/gi, () => ({ verb: 'perceive', objects: ['invisible'] }), { selfable: true });
  rule(/\b(?:sense|senses|detect|detects|learn|learns|know|discern|discerns|locate|locates|aware of|determine|identify|reveals?|you see)\b([^.]{0,90})/gi, (m, ctx) => {
    if (/\bimmune to (?:any )?effects? that would\s*$/.test(ctx.sentence.slice(Math.max(0, m.index - 40), m.index).toLowerCase())) return null;
    // « roll a d8 to determine the direction » : c'est un tirage, pas une perception
    if (/^determine/i.test(m[0]) && /\brolls? (?:a |an )?\d*d\d+|\bdie face\b/i.test(ctx.sentence)) return null;
    const s = m[1].toLowerCase();
    const objs = [];
    if (/\bmagic(?:al)?\b|\bspells?\b|enchant/.test(s)) objs.push('magic');
    objs.push(...beingsIn(s).filter((b) => !['plant', 'corpse', 'spirit', 'steed'].includes(b)));
    if (/\binvisible\b/.test(s)) objs.push('invisible');
    if (/\bthoughts?\b|\bmind\b/.test(s)) objs.push('thoughts');
    if (/\blocation\b|\bdirection\b|\bwhere\b|\bdistance\b/.test(s)) objs.push('location');
    if (/\btraps?\b/.test(s)) objs.push('trap');
    if (/\bpoisons?\b|\bdiseases?\b/.test(s)) objs.push('disease');
    if (/\blies\b|\blie\b|\btruth/.test(s)) objs.push('lie');
    if (/\bfuture\b|\bomen\b|\bweal\b|\bwoe\b|\bevents?\b|\boutcome/.test(s)) objs.push('future');
    if (/\blanguages?\b/.test(s)) objs.push('language');
    if (/\bmemor/.test(s)) objs.push('memory');
    if (/\bobjects?\b/.test(s) && !objs.length) objs.push('object');
    if (!objs.length) return null;
    const wm = m[0].match(/within (\d+) feet|(\d+) feet of you/);
    return { verb: 'perceive', objects: [...new Set(objs)].slice(0, 4), qty: wm ? { n: parseInt(wm[1] || wm[2], 10) } : null };
  }, { selfable: true });
  rule(/\bsee through (?:its|their|the [\w']+) eyes|\bhear what (?:it|they) hears?|\bthrough (?:its|their|the [\w']+) senses\b|\buse (?:its|their) senses\b/gi, (m) => ({
    verb: 'perceive', objects: /hear/i.test(m[0]) ? ['sound'] : ['eye'],
  }));
  rule(/\binvisible sensor\b|\bmagical sensor\b|\bmagical eye\b|\binvisible, magical eye\b/gi, () => ({ verb: 'create', objects: ['sensor'] }));

  // Communication
  rule(/\btelepathic\w*|\btelepathy\b|\bcommunicate\b|\bspeak (?:with|to)\b|\bconverse\b|\bsend (?:a )?(?:short )?message|\bwhisper\w*|\bunderstand (?:the literal meaning|any spoken language)|\bask (?:the|it|up to)\b[^.]*questions?/gi, (m, ctx) => {
    const s = ctx.sentence.toLowerCase();
    const objs = [];
    if (/\bbeasts?\b|\banimals?\b/.test(s)) objs.push('beast');
    if (/\bplants?\b/.test(s)) objs.push('plant');
    if (/\bcorpse\b|\bdead\b/.test(s)) objs.push('corpse');
    if (/\bdeity\b|\bdivine\b|\bgod\b|\bextraplanar\b|\bplane\b|\bdemigod\b/.test(s)) objs.push('plane');
    if (/\blanguages?\b|\bliteral meaning/.test(s)) objs.push('language');
    if (/\btelepath/.test(s)) objs.push('thoughts');
    return { verb: 'communicate', objects: objs.length ? objs : [] };
  }, { selfable: true });

  // Contrôle
  rule(/\bobeys?\b|\byou control\b|\bunder your control\b|\bfollows? your (?:commands|orders|instructions)\b|\byour (?:telepathic )?commands\b|\bdominat\w+|\bmust (?:use its action to|move|follow)\b|\bfollows? the (?:course of action|command)\b|\bpursues? the course of action\b|\bspeak a one-word command\b/gi, (m, ctx) => ({ verb: 'control', objects: [] }));

  // Transformation
  rule(/\btransforms?\b|\bpolymorph\w*|\b(?:new|another|its true|a different) form\b|\bassumes? (?:the|a) (?:form|shape)|\bchange (?:your|its|their) appearance|\breshape|\bturns? into\b|\bshape of\b|\bnew shape\b/gi, (m, ctx) => {
    const s = ctx.sentence.toLowerCase();
    const objs = [];
    if (beingsIn(s).includes('beast')) objs.push('beast');
    if (/appearance|look|disguise/.test(s)) objs.push('illusory');
    if (/\bstone\b|\bearth\b|\brock\b/.test(s)) objs.push('earth');
    if (/\bwater\b/.test(s)) objs.push('water');
    if (/\bmist\b|\bcloud\b|\bgas/.test(s)) objs.push('cloud');
    if (/\bplant|\btree/.test(s)) objs.push('plant');
    if (/\bobject\b/.test(s)) objs.push('object');
    if (/\bdragon\b/.test(s)) objs.push('dragon');
    // c'est la munition ou l'arme qui se transforme (« the weapon's ammunition … transforms into a bolt of lightning »)
    const before = s.slice(0, s.indexOf(m[0].toLowerCase()));
    if (/\b(?:ammunition|arrows?|bolts?)\b/.test(before)) return { verb: 'transform', objects: ['ammo'] };
    if (/\bweapon\b/.test(before) && !objs.length) return { verb: 'transform', objects: ['weapon'] };
    return { verb: 'transform', objects: objs.length ? objs.slice(0, 3) : ['creature'] };
  }, { selfable: true });
  rule(/\bsize (?:doubles|is doubled)|\bgrows? larger\b|\benlarge/gi, () => ({ verb: 'boost', objects: ['size'], qty: { op: 'times', n: 2 } }), { selfable: true });
  rule(/\bsize (?:is halved|halves)|\bshrinks?\b/gi, () => ({ verb: 'inflict', objects: ['size'], qty: { op: 'half' } }));

  // Invocation, bannissement, résurrection, mort
  rule(/\b(?:summon|summons|conjure|conjures|call forth|calls forth|you call|bring forth|animate|animates|create(?:s)? (?:a|an|one|\w+) (?:\w+ )?(?:undead|servant|spirit|steed|guardian|hound|construct))\b[^.]*/gi, (m) => {
    const s = m[0].toLowerCase();
    let objs = beingsIn(s).filter((b) => b !== 'corpse' || /undead/.test(s) === false);
    if (/\bhands?\b/.test(s)) objs.unshift('hand');
    if (/\bweapon\b/.test(s)) objs.unshift('weapon');
    if (/\bservant\b|\bhound\b|\bguardian\b|\bcreatures?\b/.test(s) && !objs.length) objs.push('creature');
    if (/\b(?:animate|animates)\b/.test(s) && /\bobjects?\b/.test(s)) objs = ['object'];
    if (!objs.length) return null;
    const c = s.match(new RegExp(`\\b(${NUMW})\\s+(?:\\w+\\s+)?(?:beasts?|creatures?|elementals?|fey|spirits?|celestials?|fiends?|undead|zombies?|skeletons?)`));
    return { verb: 'summon', objects: [...new Set(objs)].slice(0, 3), qty: c && num(c[1]) > 1 ? { n: num(c[1]) } : null };
  });
  rule(/\b(?:spectral|floating|large|magical|ghostly|invisible|disembodied)\s+(?:\w+\s+)?(hand|weapon)\s+(?:appears|of force)|\bcreate a (?:large |medium |spectral |floating )*(hand|weapon)\b/gi, (m) => ({ verb: 'summon', objects: [(m[1] || m[2]).toLowerCase()] }));
  // passer dans un autre plan : « you vanish from your current plane of existence and appear in the Ethereal Plane »
  rule(/\b(?:vanish|disappear)s? from (?:your|its|their) current plane[^.]*?\b(?:appears?|reappears?) (?:in|on) the (ethereal|astral) plane\b/gi, (m) => ({ verb: 'teleport', objects: [m[1].toLowerCase()] }), { selfable: true });
  // revenir : « you return to an unoccupied space of your choice … within 10 feet of the space you vanished from »
  rule(/\b(?:you|it|the target|the creature) (?:return|returns|reappear|reappears) (?:to|in) an unoccupied space[^.]*?\bwithin (\d+) feet of the space (?:you|it|the target|the creature) (?:vanished|left|disappeared) from\b/gi, (m) => ({ verb: 'teleport', objects: ['material'], qty: { n: +m[1] } }), { selfable: true });
  rule(/\bbanish\w*|\bto (?:another|a harmless|its home|the ethereal) (?:plane|demiplane)\b|\bshunted\b|\binto a demiplane\b/gi, () => ({ verb: 'banish', objects: [] }));
  rule(/\breturns? (?:it |the creature |that creature |them )?to life\b|\brestores? (?:it |the creature |the target )?to life|\bbrought back to life|\bcomes? back to life|\braise (?:a|the) dead/gi, () => ({ verb: 'boost', objects: ['life'] }));
  rule(/\bdies instantly\b|\bdie instantly\b|\binstantly die\b|\bdrops? to 0 hit points\b(?! instead)/gi, (m, ctx) => (/\bif\b|\bwhen\b|\bwould\b|\buntil\b|\bor\b/.test(ctx.sentence.slice(0, m.index).toLowerCase().slice(-40)) ? null : (/\bplants?\b|\btrees?\b|\bobjects?\b/i.test(ctx.sentence) ? null : { verb: 'inflict', objects: ['life'] })));
  // une condition « si … » qui tue : « If the creature you choose has 100 hit points or fewer, it dies », « The target is disintegrated if… »
  rule(/\b(?:it|the target|the creature|that creature) (?:dies|is killed|is disintegrated|is reduced to (?:a pile of )?(?:fine gray )?dust|turns to dust|crumbles to dust)\b/gi, (m, ctx) => (condOf(ctx.sentence) ? { verb: 'inflict', objects: ['life'] } : null));

  // Empêchements
  const CANT = [
    [/take reactions?|use reactions?/, 'reaction'], [/regain hit points|be healed/, 'hp'], [/teleport/, 'teleport'], [/cast spells?/, 'magic'],
    [/speak/, 'V'], [/\bmove\b/, 'speed'], [/\bhear\b/, 'sound'], [/\bsee\b/, 'eye'], [/\battack\b/, 'attack'], [/be (?:detected|scried|targeted by divination)/, 'sensor'],
    [/take (?:an )?actions?/, 'action'], [/take bonus actions?/, 'bonus'], [/enter|pass through/, 'enter'], [/\bleave\b|\bexit\b/, 'leave'], [/become diseased|contract (?:a )?disease/, 'disease'],
  ];
  // (la proposition s'arrête à « and must … » : « can't take reactions and must roll a d10 at the start of each of its turns »)
  rule(/\bcan't ((?:take|use|regain|teleport|cast|speak|move|hear|see|attack|be detected|be scried|be targeted|enter|pass through|leave|become diseased|contract)(?:(?! and (?:must|then|can|is)\b)[^.,;])*)/gi, (m) => {
    const s = m[1].toLowerCase();
    const objs = CANT.filter(([re]) => re.test(s)).map(([, id]) => id);
    return objs.length ? { verb: 'prevent', objects: [...new Set(objs)].slice(0, 3) } : null;
  });
  // « The creature doesn't move or take actions this turn », « doesn't take an action this turn »
  rule(/\b(?:doesn't|does not) ((?:move|take (?:an )?actions?|take reactions?)(?:,? (?:or|and) (?:move|take (?:an )?actions?|take reactions?))*) this turn\b/gi, (m) => {
    const s = m[1].toLowerCase();
    const objs = CANT.filter(([re]) => re.test(s)).map(([, id]) => id);
    return objs.length ? { verb: 'prevent', objects: [...new Set(objs)] } : null;
  });
  // au hasard : « uses all its movement to move in a random direction », « moves 5 feet in a random direction »
  rule(/\b(?:uses all (?:of )?its movement to )?moves? (?:(\d+) feet )?in a random direction\b/gi, (m) => ({ verb: 'move', objects: ['random'], qty: m[1] ? { n: +m[1] } : /uses all/i.test(m[0]) ? { op: 'all' } : null }));
  // « uses its action to make a melee attack against a randomly determined creature » : on la fait attaquer au hasard
  rule(/\buses? (?:its|their) action to make an? (melee|ranged)? ?(?:weapon )?attack against a randomly (?:determined|chosen) creature\b/gi, (m) => ({ verb: 'control', objects: [m[1] ? 'attack:' + m[1].toLowerCase() : 'attack', 'random'] }));
  // « the spell doesn't take effect until the creature's next turn » (Slow) : son sort est retardé
  rule(/\b(?:the|its) spell (?:doesn't|does not|fails to) take effect\b/gi, () => ({ verb: 'prevent', objects: ['magic'], dur: { n: 1, unit: 'round' } }));
  rule(/\bno sound can\b|\bcompletely silent\b/gi, () => ({ verb: 'prevent', objects: ['sound'] }));
  rule(/\bspells can't be cast\b|\bmagic(?:al effects?)? (?:is|are) suppressed\b|\bsuppress(?:es)? (?:any )?magic/gi, () => ({ verb: 'prevent', objects: ['magic'] }));
  rule(/\bspells? of (\d+)\w* level or lower\b/gi, (m, ctx) => {
    const t = ctx.sentence.toLowerCase();
    const q = { op: 'upto', n: parseInt(m[1], 10) };
    if (/can't|cannot|fails|no effect|can't affect|is unaffected/.test(t)) return { verb: 'prevent', objects: ['magic'], qty: q };
    if (/\bends\b|\bdispel|\bended\b/.test(t)) return { verb: 'end', objects: ['magic'], qty: q };
    if (/\bcast|\bduplicate|\bstore|\bcontingent|\btakes effect/.test(t)) return { verb: 'cast', objects: ['magic'], qty: q };
    return null;
  });
  rule(/\bcontingent spell\b/gi, () => ({ verb: 'cast', objects: ['magic'], timing: 'trigger' }));
  rule(/\btakes? no falling damage\b|\brate of descent slows\b/gi, () => ({ verb: 'prevent', objects: ['fall'] }), { selfable: true });
  rule(/\bunlocks?\b|\bunbarred\b|\bunstuck\b/gi, () => ({ verb: 'end', objects: ['door'] }));
  rule(/\bmagically locked\b|\bbecomes? locked\b|\bholds? (?:it )?shut\b/gi, () => ({ verb: 'prevent', objects: ['door'] }));
  rule(/\brepairs?\b|\bmends?\b/gi, () => ({ verb: 'boost', objects: ['object'] }));
  rule(/\b(?:inert |illusory |exact |perfect )?(?:duplicate|clone|simulacrum|copy) of (?:a|an|the|yourself|you|itself|a living|any)\b/gi, () => ({ verb: 'create', objects: ['double'] }));
  rule(/\bextradimensional space\b/gi, () => ({ verb: 'create', objects: ['structure', 'plane'] }));

  // Création
  const CREATED = [
    [/\b(?:bright|dim) light\b|\bsheds? light\b|\billuminat/, 'light'], [/\bdarkness\b/, 'darkness'],
    [/\bfog\b|\bmist\b|\bcloud\b|\bsmoke\b|\bvapou?rs?\b|\bgas\b/, 'cloud'], [/\bdifficult terrain\b/, 'terrain'], [/\bwall\b/, 'wall'],
    [/\billusion\b|\billusory\b|\bimage\b|\bphantasm/, 'illusory'], [/\bsound\b|\bnoise\b|\bmusic\b|\bvoice\b/, 'sound'],
    [/\bfood\b|\bnourish/, 'food'], [/\bwater\b/, 'water'], [/\bbonfire\b|\bflames?\b|\bfire\b/, 'fire'], [/\bice\b|\bsnow\b|\bsleet\b/, 'cold'],
    [/\bstone\b|\bearth\b|\brock\b|\bsand\b|\bmud\b/, 'earth'], [/\bvines?\b|\bthorns?\b|\bweeds\b|\bgrass\b|\btrees?\b|\bplants?\b|\bbrambles?\b/, 'plant'],
    [/\bwebs?\b/, 'web'], [/\bhut\b|\bdome\b|\bmansion\b|\bdwelling\b|\bshelter\b|\bfortress\b|\btower\b|\bcottage\b|\bchest\b|\bkeep\b/, 'structure'],
    [/\bbarrier\b|\bsphere of (?:shimmering )?force\b|\bwall of force\b|\bfield of force\b/, 'barrier'], [/\bwind\b|\bgust\b/, 'wind'],
    [/\bportals?\b|\bdoorways?\b|\bgateways?\b/, 'door'],
  ];
  rule(/\b(?:you create|creates?|conjures?|you conjure|fills?|appears?|spring(?:s)? up|sprouts?|forms?|sheds?|produces?|you cause|causes|fill|erupts?|spreads?|springs? into existence|materializes?|comes? into being)\b[^.]*/gi, (m, ctx) => {
    const s = ctx.sentence.toLowerCase();
    if (SC.entities.planeChoiceOf(s)) return null;
    const objs = CREATED.filter(([re]) => re.test(s)).map(([, id]) => id);
    if (!objs.length) return null;
    const c = { verb: 'create', objects: [...new Set(objs)].slice(0, 2) };
    // combien (« two linked portals », « three pillars »)
    const cm = s.match(new RegExp(`\\b(two|three|four|five|six|seven|eight|nine|ten)\\s+(?:[a-z-]+\\s+){0,2}?(?:portals?|doorways?|gateways?|walls?|pillars?|spheres?|globes?|images?|duplicates?)\\b`));
    if (cm) c.qty = { times: num(cm[1]) };
    const lm = s.match(/bright light in a (\d+)-foot radius/);
    if (lm && c.objects[0] === 'light') {
      c.qty = { n: parseInt(lm[1], 10) };
      const dm = s.match(/dim light for an additional (\d+) feet/);
      if (dm) c.qty.n2 = parseInt(dm[1], 10);
    }
    return c;
  });

  rule(/\b(?:you )?creates? (?:a|an|one|any) (?:\w+ ){0,2}?(?:object|item)s?\b/gi, () => ({ verb: 'create', objects: ['object'] }));

  // un jet de sauvegarde que l'on fait (pas l'objet d'un avantage : « advantage on Wisdom saving throws »)
  const SAVE_RE = /\b(?:make|makes|making|succeed on|succeeds on|must make|fails?|repeat|attempt) (?:a |an |another |the )?(?:dc \d+ )?(strength|dexterity|constitution|intelligence|wisdom|charisma) saving throw/i;

  // ------------------------------------------------------------ conditions « si … »
  // Une condition sur un FAIT (pas un jet) : elle devient un cercle de condition
  // dont les issues sont vrai (⊤) / faux (⊤ barré).
  const BEING_IS = { undead: 'undead', fiend: 'fiend', celestial: 'celestial', fey: 'fey', elemental: 'elemental', construct: 'construct', beast: 'beast', plant: 'plant', humanoid: 'humanoid', dragon: 'dragon', giant: 'giant', ooze: 'ooze', aberration: 'aberration', monstrosity: 'monstrosity' };
  function condOf(s) {
    const t = s.toLowerCase();
    let m;
    if ((m = t.match(/\bif (?:the|a|that|this) (?:target|creature)(?: you choose)? (?:has|have) (\d+) hit points or (?:fewer|less)/))) return { kind: 'hp', op: 'le', n: +m[1] };
    if ((m = t.match(/\bif (?:this|the) (?:damage|attack|spell)(?: damage)? (?:reduces|leaves) (?:the target|it|a creature|the creature|that creature) (?:to|with) (?:(0) hit points|(\d+) hit points or fewer)/))) return m[1] ? { kind: 'hp', op: 'zero' } : { kind: 'hp', op: 'le', n: +m[2] };
    if ((m = t.match(/\bif (?:the target|it|the creature|that creature) is missing any of its hit points/))) return { kind: 'hp', op: 'missing' };
    if ((m = t.match(new RegExp(`\\bif (?:the target|it|the creature|that creature|a creature) is (?:already )?(${COLIST})\\b`)))) {
      const list = splitList(m[1], CONDS);
      return Object.assign({ kind: 'has', cond: list[0] }, list.length > 1 ? { any: list } : {});
    }
    if ((m = t.match(/\bif (?:the target|it|the creature|that creature) is (?:an? )?(undead|fiend|celestial|fey|elemental|construct|beast|plant|humanoid|dragon|giant|ooze|aberration|monstrosity)\b/))) return { kind: 'is', who: BEING_IS[m[1]] };
    // un seuil de caractéristique : « if your steed has an Intelligence of 5 or less »
    if ((m = t.match(/\bif (?:the target|it|the creature|that creature|your \w+|the \w+) has an? (strength|dexterity|constitution|intelligence|wisdom|charisma)(?: score)? of (\d+) or (lower|less|fewer|higher|more|greater)\b/))) {
      // « … or doesn't speak any language, the creature is unaffected » : c'est une exclusion (voir parseDetails)
      if (!/\bunaffected\b|\bisn't affected\b|\bcan't be affected\b/.test(t)) return { kind: 'abil', ab: ABIL[m[1]], op: /higher|more|greater/.test(m[3]) ? 'ge' : 'le', n: +m[2] };
    }
    if ((m = t.match(/\bif (?:it|the target|the creature) (fails|successfully saves|succeeds)[^.]*?\b(two|three|four|five|\d+) times\b|\bafter (two|three|four|five|\d+) (failed|successful) saves\b/))) {
      return { kind: 'times', n: num(m[2] || m[3]), of: /fail/.test(m[1] || m[4]) ? 'fail' : 'success' };
    }
    return null;
  }
  // « The second creature … », « each creature within 10 feet of the target » : autour de la cible
  // (« a creature within 30 feet of it » peut parler d'autre chose que la cible : on ne garde que « chaque » et « une autre »)
  const SPLASH_RE = /\b(each|every|another|a different|a second|one other)(?: other)? creatures? (?:of your choice )?(?:that you can see )?within (\d+) feet of (?:it|the target|that creature|the first target|the original target)\b/i;

  // ------------------------------------------------------------ contexte
  function timingOf(s) {
    const t = s.toLowerCase();
    if (/\b(?:enters?|moves? into)\s+(?:the|that|its|this|a|an)\s+(?:spell's\s+)?(?:area|space|aura|cloud|wall|sphere|cube|cylinder|fog|zone|emanation)|\bfor the first time on a turn\b/.test(t)) return 'enter';
    // se déplacer : « if the target willingly moves 5 feet or more », « for every 5 feet it travels »
    // (une obligation de bouger, « must move at least 30 feet away », n'est pas un déclencheur)
    // (ni une distance : « moves more than 60 feet from », « moves within 60 feet of » ; ni une chose qui bouge : « when it moves » = le mur)
    if (/\b(?:if|when|whenever|each time)\s+(?:(?:the target|the creature|a creature|that creature|an affected creature)\s+(?:willingly |voluntarily )?|it (?:willingly|voluntarily) )moves?\b(?! (?:more than|within|away|toward|closer))|\bfor every \d+ feet (?:it|the creature|that creature|a creature) (?:moves|travels)\b|\bmoves? into or within\b/.test(t)) return 'moves';
    // lancer un sort : « If the creature attempts to cast a spell… »
    if (/\b(?:if|when|whenever|each time) (?:the|a|an|that|this) (?:affected )?(?:creature|target) (?:attempts to cast|casts|tries to cast) a spell\b/.test(t)) return 'casts';
    if (/(?<!until )(?<!until the )\bstart of (?:each of )?(?:its|their|the target's|the creature's) turns?\b|\bstarts? (?:its|their) turn\b/.test(t)) return /\bnext turn\b/.test(t) ? 'startTurn' : 'startEach';
    if (/^\s*at the start of your next turn\b|\bsaving throw at the start of your next turn\b/.test(t)) return 'startTurn';
    if (/(?<!until )(?<!until the )\bend of (?:each of )?(?:its|their|the target's|the creature's) turns\b|\bends? (?:its|their) turn\b/.test(t)) return 'endEach';
    if (/(?<!until )(?<!until the )\bend of (?:its|the target's|the creature's) next turn\b/.test(t)) return 'endTurn';
    // une créature touche le protégé (vous, la cible) : « whenever a creature within 5 feet of you hits you »
    if (/\b(?:whenever|when|if|each time)\s+(?:a|an|any|the|that|another)\s+(?!target\b)[^.,]{0,50}?\bhits? (?:you|it|him|her|them|an affected creature|the target|the warded creature|a creature affected)\b|\byou are hit by\b|\b(?:an|the) (?:affected|warded|chosen) creature (?:is|are) hit\b|\bthe target is hit\b/.test(t)) return 'hitBy';
    if (/\bwhenever you hit\b|\bthe (?:first|next) time you hit\b|\bthe next time you hit\b|\bwhen you hit\b|\bthe first time you hit\b|\bhits? with an? (?:melee |ranged )?(?:weapon |spell )?attack\b|\b(?:is|are) hit (?:by|with) an? (?:melee |ranged )?(?:weapon |spell )?attack\b|\bwhen (?:it|the weapon|they) hits?\b(?! points)|\bif (?:this|the) attack reduces\b/.test(t)) return 'hit';
    // « whenever the target takes damage » (pas la sauvegarde répétée « each time it takes damage, … saving throw »)
    if (/\b(?:whenever|each time|every time) (?:the target|it|the creature|a creature|an affected creature|the warded creature|the bonded creature|you) takes? damage\b/.test(t) && !/saving throw/.test(t)) return 'damaged';
    if (/\bwhen the spell ends\b/.test(t)) return 'endSpell';
    if (/\bas a bonus action\b|\buse a bonus action\b/.test(t)) return 'bonus';
    if (/\b(?:you can )?use your action\b|\bas an action\b|\bon each of your turns\b/.test(t)) return 'action';
    return 'cast';
  }

  // la précision d'un déplacement : volontairement, d'au moins N pieds, tous les N pieds
  function moveArg(s) {
    const t = s.toLowerCase();
    const a = {};
    let m;
    if (/\b(?:willingly|voluntarily)\b/.test(t)) a.willing = true;
    if ((m = t.match(/\bmoves? (\d+) feet or more\b|\bmoves? at least (\d+) feet\b/))) a.n = +(m[1] || m[2]);
    if ((m = t.match(/\bfor every (\d+) feet\b/))) a.per = +m[1];
    return Object.keys(a).length ? a : null;
  }

  // le sujet de la phrase est-il « vous » ?
  function subjectIsYou(sentence, idx) {
    let before = sentence.slice(0, idx).toLowerCase().replace(/\(including you(?:rself)?\)/g, ' ')
      // « creatures of your choice », « against your spells » : « your » n'est pas le sujet
      .replace(/\bof your choice\b|\byour spell(?:s| save dc| attacks?)?\b|\byour (?:choice|turn|next turn)\b/g, ' ');
    before = before.replace(/\b(?:that |whom |which )?you (?:touch|can see|choose|designate|summon|target|create|hit|specify|name|cast|chose|conjure|are)\b/g, ' ');
    const m = [...before.matchAll(/\b(you|your|target|creature|it|they|each|ally|allies|willing|object|humanoid|beast|undead|plant|he|she|them)\b/g)];
    if (!m.length) return false;
    return /^(you|your)$/.test(m[m.length - 1][1]);
  }

  function chosenTypesOf(text) {
    const t = text.toLowerCase();
    const m = t.match(new RegExp(`(?:choose|choice|chosen|one of the following|type)[^.]*?(${ENLIST})`)) || t.match(new RegExp(`(${ENLIST})[^.]*?(?:of your choice|you choose|you chose)`));
    if (m) {
      const lst = splitList(m[1], ENERGIES);
      if (lst.length > 1) return lst;
    }
    const tr = t.match(new RegExp(`when you take (${ENLIST}) damage`));
    if (tr) return splitList(tr[1], ENERGIES);
    return [];
  }

  // ------------------------------------------------------------ montée en niveau
  function applyScaling(clauses, targets, higher, cantripText, spell) {
    const h = (higher || '').toLowerCase();
    let used = false;
    const scaleDice = (re, kind) => {
      for (const m of (kind === 'char' ? cantripText : h).matchAll(re)) {
        const d = parseInt(m[2], 10);
        const n = parseInt(m[1], 10);
        let hit = clauses.filter((c) => c.qty && c.qty.dice && c.qty.dice.d === d);
        if (!hit.length) continue;
        for (const c of hit) c.qty.scale = { dice: { n, d }, kind };
        used = true;
      }
    };
    scaleDice(/increases? by (\d+)d(\d+)\b(?! when)/g, 'slot');
    scaleDice(/(\d+)d(\d+) for each (?:slot )?level above/g, 'slot');
    scaleDice(/increases? by (\d+)d(\d+) when you reach 5th level/g, 'char');
    // nombre de projectiles
    const proj = '(?:darts?|rays?|beams?|bolts?|motes?|meteors?|missiles?|orbs?|globes?|arrows?|blades?|needles?|shards?|projectiles?|spheres?)';
    if (new RegExp(`(?:one|an) (?:more|additional) ${proj}`).test(h)) {
      const c = clauses.find((x) => x.qty && x.qty.times);
      if (c) { c.qty.scale = Object.assign({}, c.qty.scale || {}, { times: 1, kind: 'slot' }); used = true; }
    }
    if (new RegExp(`more than one ${proj}|two ${proj} at 5th level`).test(cantripText)) {
      const c = clauses.find((x) => x.qty && x.qty.dice);
      if (c) { c.qty.times = c.qty.times || 1; c.qty.scale = Object.assign({}, c.qty.scale || {}, { times: 1, kind: 'char' }); used = true; }
    }
    if (targets.scale) used = true;
    let m;
    if (spell.area && (m = h.match(/(?:radius|size|length|area|sphere|cube|cone|line)[^.]*?increases? by (\d+) feet/))) {
      spell.area.scale = parseInt(m[1], 10);
      used = true;
    }
    if ((m = h.match(/(?:temporary hit points|hit points?)[^.]*?increases? by (\d+) for each slot level/))) {
      const c = clauses.find((x) => x.verb === 'boost' && x.qty && x.qty.n && /hp/.test(x.objects.join()));
      if (c) { c.qty.scale = { n: parseInt(m[1], 10), kind: 'slot' }; used = true; }
    }
    if (h.trim() && !used) spell.upcast = 'special';
  }

  // ------------------------------------------------------------ catégorie de repli
  const FALLBACK = {
    control: { verb: 'control', objects: [] }, buff: { verb: 'boost', objects: [] }, debuff: { verb: 'inflict', objects: [] },
    summoning: { verb: 'summon', objects: ['creature'] }, utility: { verb: 'other', objects: [] }, detection: { verb: 'perceive', objects: ['magic'] },
    communication: { verb: 'communicate', objects: [] }, creation: { verb: 'create', objects: ['object'] }, movement: { verb: 'move', objects: [] },
    teleportation: { verb: 'teleport', objects: [] }, warding: { verb: 'resist', objects: ['damage'] }, deception: { verb: 'create', objects: ['illusory'] },
    foreknowledge: { verb: 'perceive', objects: ['future'] }, shapechanging: { verb: 'transform', objects: ['creature'] }, banishment: { verb: 'banish', objects: [] },
    healing: { verb: 'boost', objects: ['hp'] }, social: { verb: 'control', objects: [] },
  };

  // ============================================================ DÉTAILS
  const SIZE_WORD = { tiny: 'T', small: 'S', medium: 'M', large: 'L', huge: 'H', gargantuan: 'G' };
  function parseDetails(sp, text) {
    const t = text.toLowerCase();
    let m;
    // êtres exclus : « has no effect on undead or constructs », « Constructs and undead aren't affected »
    const ex = [];
    for (const re of [/(?:has no effect on|doesn't affect|can't affect|no effect on)\s+([^.;]+)/g, /([^.;,]{0,60})\s+(?:aren't|are not|isn't|is not) affected/g, /([^.;,]{0,50})\s+are immune to (?:this spell|it|its effects)\b/g]) {
      for (const mm of t.matchAll(re)) ex.push(...beingsIn(mm[1]));
    }
    sp.targets.except = [...new Set(ex)].filter((k) => k !== sp.targets.kind && !['spirit', 'steed', 'corpse'].includes(k)).slice(0, 4);
    if ((m = t.match(/\b(tiny|small|medium|large|huge)\s+or\s+smaller\b/))) sp.targets.maxSize = SIZE_WORD[m[1]];
    // (un filtre de cible : « creatures with 30 hit points or fewer » ; « If the target has 100 hit points or fewer » est une condition)
    if ((m = t.match(/\b(?:creatures?|targets?|humanoids?|beasts?|undead|one|each)(?: \w+)? (?:with|that ha(?:s|ve)|having) (\d+)\s+hit points or (?:fewer|less)\b/))) sp.targets.maxHp = +m[1];
    // seuil de caractéristique des cibles : « A creature with an Intelligence score of 4 or less isn't
    // affected » (exclusion : « sauf ») ; « The target must have … an Intelligence of 3 or less » (filtre)
    {
      const AB = '(strength|dexterity|constitution|intelligence|wisdom|charisma)';
      const OP = '(\\d+) or (lower|less|fewer|higher|more|greater)';
      const ex1 = t.match(new RegExp(`\\b(?:a |any |each )?(?:creatures?|targets?|the creature you choose)(?: that ha(?:s|ve)| with| has| have)? (?:an? )?${AB}(?: scores?)? of ${OP}[^.]*?\\b(?:isn't|aren't|is not|are not|can't be|cannot be) affected|\\b(?:creatures?|targets?) (?:that ha(?:s|ve)|with) (?:an? )?${AB}(?: scores?)? of ${OP} (?:are|is) unaffected|\\bhas an? ${AB}(?: score)? of ${OP}\\b[^.]*?\\b(?:is|are) unaffected`));
      const pos = !ex1 && t.match(new RegExp(`\\b(?:the )?target must have (?:either )?(?:no ${AB} score or )?an? ${AB}(?: score)? of ${OP}`));
      if (ex1) {
        const g = ex1.slice(1).filter((x) => x !== undefined);
        sp.targets.abil = { ab: ABIL[g[0]], op: /higher|more|greater/.test(g[2]) ? 'ge' : 'le', n: +g[1], neg: true };
      } else if (pos) sp.targets.abil = { ab: ABIL[pos[2]], op: /higher|more|greater/.test(pos[4]) ? 'ge' : 'le', n: +pos[3] };
    }
    if ((m = t.match(/within (\d+) feet of each other/))) sp.targets.spread = +m[1];
    else if ((m = t.match(/other (?:creatures|targets)\b[^.]*?\bwithin (\d+) feet of (?:the first|it|that (?:creature|target)|the (?:original|first|initial) target)/))) sp.targets.spread = +m[1];
    if (sp.area && /\bmoves? with you\b|\bmoving with you\b|\bemanat\w+ (?:from|outward from) you\b|\bflit around you\b/.test(t)) sp.area.mobile = true;
    // avantage / désavantage au jet selon le type d'être
    const adv = [];
    const dis = [];
    for (const mm of t.matchAll(/([^.;,]{0,60}?)\s+(?:make|makes|has|have)\s+(?:this|the|that|its)\s+saving throw with (advantage|disadvantage)/g)) {
      (mm[2] === 'advantage' ? adv : dis).push(...beingsIn(mm[1]));
    }
    for (const mm of t.matchAll(/(advantage|disadvantage) on (?:this|the|its) saving throw if (?:it|the target) is (?:an? )?([^.;,]{0,40})/g)) {
      (mm[1] === 'advantage' ? adv : dis).push(...beingsIn(mm[2]));
    }
    sp.resolution.adv = [...new Set(adv)].slice(0, 3);
    sp.resolution.dis = [...new Set(dis)].slice(0, 3);
  }

  // ============================================================ ENCODE
  // Arbre de base : peut encore contenir des choix (options, objets « ou »,
  // formes d'entité). SC.encodeAll en tire une version par choix.
  SC.encodeBase = function encodeBase(rec) {
    // nettoyage générique des coquilles fréquentes ("ld4" pour "1d4", "1 st")
    const raw = (rec.description || '')
      .replace(/\r/g, '')
      .replace(/\b([l\d])\s+d\s+(\d)(?:\s+(\d))?\b/g, (x, a, b, c) => (a === 'l' ? '1' : a) + 'd' + b + (c || ''))
      .replace(/\bl(d\d+)\b/g, '1$1')
      // « 6 d l 2 » (OCR) → « 6d12 »
      .replace(/\b(\d+)\s*d\s*l\s*(\d)\b/g, '$1d1$2')
      .replace(/\b(\d+)d\s+(\d+)\b/g, '$1d$2')
      .replace(/\?(\d+) (penalty|bonus)/g, '-$1 $2')
      .replace(/(\d)\s+(st|nd|rd|th)\b/g, '$1$2')
      .replace(/[‘’]/g, "'")
      // « 4d6 cold or 4d6 thunder damage » → « 4d6 cold or thunder damage »
      .replace(new RegExp(`(\\d+d\\d+)\\s+(${EN})\\s+(or|and)\\s+\\1\\s+(${EN})\\s+damage`, 'gi'), '$1 $2 $3 $4 damage');
    const hi = raw.search(/At Higher Levels\.?/i);
    let base = hi >= 0 ? raw.slice(0, hi) : raw;
    const higher = hi >= 0 ? raw.slice(hi) : '';
    // amélioration des sorts mineurs (niveau du personnage)
    let cantripText = '';
    base = base.replace(/[^.\n]*(?:when you reach 5th level|at 5th level|reach 5th level)[^.\n]*\.?/gi, (s) => { cantripText += ' ' + s.toLowerCase(); return ' '; });

    const sp = {
      name: rec.name || '',
      level: rec.level | 0,
      school: (rec.school || 'evocation').toLowerCase(),
      upcast: null,
    };
    sp.casting = parseCasting(rec);
    sp.range = parseRange(rec);
    sp.duration = parseDuration(rec);
    sp.components = parseComponents(rec, raw);
    sp.area = parseArea(rec, base, sp.range);
    // la zone de la fiche est celle d'une éclaboussure autour de la cible (Ice Knife) : la cible reste une créature
    if (sp.area && sp.area.origin !== 'self') {
      const sm = base.match(SPLASH_RE);
      if (sm && +sm[2] === sp.area.size) sp.area = null;
    }
    sp.resolution = parseResolution(rec, base);
    // pas de jet au lancement : la première sauvegarde du texte vient plus tard (« At the start of each of its
    // turns, the target must make a Constitution saving throw », « The stunned target must make … at the end of each of its turns »)
    if (sp.resolution.kind === 'save') {
      const firstSave = base.split(/(?<=[.!?])\s+/).find((x) => /saving throw/i.test(x));
      if (firstSave && timingOf(firstSave) !== 'cast') sp.resolution.initial = false;
    }
    sp.targets = parseTargets(rec, base, sp.range, sp.area, higher);
    parseDetails(sp, base);

    // phrases, en repérant les listes d'options (« choose one of the following »)
    const MARK = /\b(?:one of the following|the following (?:effects?|options?) of your choice|choose (?:one|which) of|from the (?:following )?options|choose one of|following options|typical commands|choose the nature)\b/i;
    const isOptionPara = (rawPara, p) => /^\s{2,}\S|^\s*[•*-]\s/.test(rawPara) || /^[A-Z][\w'’ -]{1,30}\.\s+\S/.test(p) || (p.length < 140 && !/[.!?]\s*$/.test(p));
    const paragraphs = base.split(/\n+/).filter((x) => x.trim());
    const sentences = [];
    const groupVerb = {};
    let group = 0;
    let inOpts = false;
    let optIdx = 0;
    // Tirages au dé : un paragraphe annonce le dé (« roll a d8 to determine… », « the number rolled
    // determines… »), puis viennent ses lignes « 1. … », « 2-6 … » ; une liste de mots sans numéros
    // (« Acid », « Cold »…) se numérote dans l'ordre. Un seuil en ligne (« Roll a d20… On a roll of 11
    // or higher, … ») marque la suite du paragraphe. Les clauses de chaque ligne portent { pick }.
    let table = null;
    let tableN = 0;
    // la clé d'une ligne de tirage (deux clauses de lignes différentes ne fusionnent pas)
    const pkey = (p) => (p ? p.g + ':' + p.lo + '-' + p.hi : '');
    const bareRows = [];
    const atOf = (s) => {
      const t = timingOf(s);
      if (t !== 'cast') return t;
      if (/\bend of each of your turns\b/i.test(s)) return 'endEach';
      if (/\bstart of each of your turns\b/i.test(s)) return 'startEach';
      return 'cast';
    };
    const ROLL_ANN = /\brolls? (?:a |an |one )?(\d+)?d(\d+)\b(?! and (?:add|subtract))|\bone of the d(\d+)s\b/i;
    const vocabWord = (w) => { const x = w.trim().toLowerCase(); return ENERGIES.includes(x) || CONDS.includes(x) ? x : null; };
    paragraphs.forEach((rawPara, pi) => {
      let para = rawPara.trim();
      let opt = 0;
      let title = '';
      let pick = null;
      if (table) {
        let m;
        if ((m = para.match(/^(\d+)\s*(?:[-–—]|to)\s*(\d+)\b\.?\s*([\s\S]*)$/)) && +m[1] >= 1 && +m[1] <= +m[2] && +m[2] <= table.d) { pick = { lo: +m[1], hi: +m[2] }; para = m[3].trim(); }
        else if ((m = para.match(/^(\d+)\b[.,:]?\s+([\s\S]*)$/)) && +m[1] >= 1 && +m[1] <= table.d) { pick = { lo: +m[1], hi: +m[1] }; para = m[2].trim(); }
        else if (vocabWord(para) && table.k < table.d) { table.k += 1; pick = { lo: table.k, hi: table.k }; bareRows.push({ g: table.g, lo: table.k, word: vocabWord(para) }); }
        else if (!table.rows && (/^d\d+\b/i.test(para) || /^[A-Z][A-Za-z' \t-]{0,30}$/.test(para))) return; // en-tête du tableau (« d10 Behavior », « Damage Type »)
        else table = null;
        if (pick) {
          table.rows += 1;
          if (pick.hi > table.k) table.k = pick.hi;
          Object.assign(pick, { g: table.g, n: table.n, d: table.d, at: table.at }, table.afterWin ? { afterWin: true } : {});
          // le titre de la ligne (« Red. », « Vision of the Far Realm. ») n'est pas un effet
          const tm = para.match(/^([A-Z][\w'’ -]{1,40})\.\s+(?=[A-Z])/);
          if (tm && tm[1].split(/\s+/).length <= 6) para = para.slice(tm[0].length);
        }
      }
      if (!pick && inOpts && isOptionPara(rawPara, para)) {
        optIdx += 1;
        opt = optIdx;
        const tm = para.match(/^([A-Z][\w'’ -]{1,30})\.\s/);
        title = tm ? tm[1] : para.replace(/[.:;]\s*$/, '');
        if (title.length > 48) title = title.slice(0, 46) + '…';
      } else if (!pick && inOpts) inOpts = false;
      const parts = para.split(/(?<=[.!?])\s+(?=[A-Z])/);
      // seuil en ligne : « Roll a d20 … On a roll of 11 or higher, … » (la suite du paragraphe en dépend)
      let inline = null;
      let rollSent = null;
      parts.forEach((s) => {
        const rm = !pick && s.match(ROLL_ANN);
        if (rm) rollSent = { s, n: +(rm[1] || 1), d: +(rm[2] || rm[3]) };
        const om = !pick && rollSent && s.match(/^\s*on (?:a roll of |an? )(\d+) or (higher|more|lower|less)\b/i);
        if (om) {
          const v = +om[1];
          const hi = /higher|more/i.test(om[2]);
          inline = { g: ++tableN, n: rollSent.n, d: rollSent.d, lo: hi ? v : 1, hi: hi ? rollSent.d : v, at: atOf(rollSent.s) };
        }
        sentences.push({ text: s, choice: opt ? group : 0, opt, title, pick: pick || inline });
      });
      if (MARK.test(para) && !pick) {
        inOpts = true; group += 1; optIdx = 0;
        groupVerb[group] = /\b(?:end|ends|remove|removes|cure|cures)\b[^.]*\b(?:one of the following|following)\b/i.test(para) ? 'end' : '';
      }
      // l'annonce d'un tableau de tirage : le paragraphe suivant en est l'en-tête ou la première ligne
      const am = !pick && para.match(ROLL_ANN);
      const next = (paragraphs[pi + 1] || '').trim();
      if (am && !inline && (/\bto determine\b|\bdetermines?\b|\bas shown\b|\bconsult|\bfollowing table\b/i.test(para) || /^(?:d\d+\b|\d+\s*(?:[-–]\s*\d+)?[.\s])/i.test(next))) {
        const ann = parts.find((s) => ROLL_ANN.test(s)) || para;
        // un tableau de types (« The number rolled … determines the attack's damage type ») suit le jet du sort
        // de même un tirage annoncé après l'issue du jet (« On a failed save, roll a d6 to determine… »)
        table = { g: ++tableN, n: +(am[1] || 1), d: +(am[2] || am[3]), at: atOf(ann), rows: 0, k: 0, afterWin: /\bdamage type\b|\bdetermines the (?:attack'?s? |spell'?s? )?(?:damage )?type\b/i.test(para) || /^\s*(?:on a failed save|on a hit|if the (?:target|creature) fails|if the attack hits)\b/i.test(ann) };
      }
    });

    const ctx = { chosenTypes: chosenTypesOf((rec.trigger || '') + '. ' + base), sentence: '', next: '', carry: null };
    let clauses = [];
    let lastDamageSentence = -1;
    sentences.forEach((so, si) => {
      const s = so.text;
      ctx.sentence = s;
      ctx.next = sentences[si + 1] ? sentences[si + 1].text : '';
      // une nouvelle ligne de tirage ne reprend ni le moment ni le jet annoncés avant elle
      if (si && so.pick !== sentences[si - 1].pick) { ctx.carry = null; ctx.pendingSave = null; ctx.pendingNest = false; ctx.splash = null; }
      const local = [];
      for (const r of R) {
        r.re.lastIndex = 0;
        let m;
        while ((m = r.re.exec(s))) {
          if (m[0] === '') { r.re.lastIndex++; continue; }
          let made = r.make(m, ctx);
          if (!made) continue;
          made = Array.isArray(made) ? made : [made];
          for (const c of made) {
            c.at = si * 10000 + m.index;
            c.idx = m.index;
            c.len = Math.min(m[0].length, 60);
            c.kind = r.kind || '';
            c.choice = so.choice;
            c.opt = so.opt;
            c.optTitle = so.title;
            if (so.pick) c.pick = so.pick;
            if (r.selfable && sp.targets.kind !== 'self' && subjectIsYou(s, m.index)) c.recipient = 'self';
            local.push(c);
          }
          if (!r.re.global) break;
        }
      }
      // Moment et durée propre de chaque clause : on lit la portion de phrase qui
      // l'entoure, puis le début de la phrase, puis le moment hérité.
      local.sort((a, b) => a.idx - b.idx);
      // une somme de dés (« 2d8 + 1d6 damage ») contient les dés lus par les autres règles
      for (const sc of local.filter((c) => c.sum)) for (const o of local) if (o !== sc && o.kind === 'damage' && o.idx >= sc.idx && o.idx < sc.idx + sc.len) o.drop = true;
      // relancer le tirage : « Roll twice more, rerolling any 8 » (les valeurs gardées : 1 à 7)
      const rr = so.pick && s.match(/\broll (twice|two times|three times|(\w+) more times?|again)\b(?: more)?(?:[^.]*?\brerolling any (\d+))?/i);
      if (rr) {
        const times = /twice|two/i.test(rr[1]) ? 2 : /three/i.test(rr[1]) ? 3 : num(rr[2]) || 1;
        const skip = rr[3] ? +rr[3] : null;
        local.push({ verb: 'reroll', objects: [], qty: Object.assign({ times }, skip ? { range: skip === so.pick.d ? [1, skip - 1] : [skip + 1, so.pick.d] } : {}), at: si * 10000 + rr.index, idx: rr.index, len: rr[0].length, kind: '', choice: so.choice, opt: so.opt, optTitle: so.title, pick: so.pick, timing: 'cast', gate: 'always' });
      }
      local.forEach((c, k) => {
        const nextIdx = local.slice(k + 1).find((o) => o.idx > c.idx);
        const tail = s.slice(c.idx + c.len);
        // (« can't take reactions and must roll a d10 at the start of each of its turns » : le moment est celui du tirage)
        const pm = tail.search(/[,;.]|\band (?:must|then) roll\b/);
        const end = Math.min(nextIdx ? nextIdx.idx : s.length, pm >= 0 ? c.idx + c.len + pm : s.length);
        const start = Math.max(s.lastIndexOf(',', c.idx), s.lastIndexOf(';', c.idx)) + 1;
        const win = s.slice(start, Math.max(end, c.idx + c.len));
        const dm = win.match(/\bfor (\d+|one|a|an|ten) (round|minute|hour|day)s?\b/i);
        // une durée tirée aux dés : « for 3d6 minutes », « for 2d4 days »
        // (au-delà de sa proposition seulement si aucune autre clause ne suit : « your Strength drops to 3, if …, for 2d4 days »)
        const ddm = win.match(/\bfor (\d+)d(\d+) (round|minute|hour|day)s?\b/i) || (!nextIdx && s.slice(c.idx).match(/^[^.]*?\bfor (\d+)d(\d+) (round|minute|hour|day)s?\b/i));
        if (ddm) c.dur = { dice: { n: +ddm[1], d: +ddm[2] }, unit: ddm[3].toLowerCase() };
        else if (dm) {
          const n = num(dm[1]) || 1;
          const u = dm[2].toLowerCase();
          if (!(sp.duration.kind === u && sp.duration.n === n)) c.dur = { n, unit: u };
        } else if (/\buntil the (?:end|start) of (?:its|their|the target's|the creature's|your) next turn\b/i.test(win) && !(sp.duration.kind === 'round' && sp.duration.n === 1)) {
          c.dur = { n: 1, unit: 'round' };
        }
        // « reflected back at its caster, who takes 4d6 force damage » : celui qui agit contre la cible
        if (!c.recipient && /\b(?:its caster|the caster|the attacker|the triggering creature)\b,?(?: who)?(?: takes?| suffers?| is| must)?\s*$/i.test(s.slice(Math.max(0, c.idx - 45), c.idx))) c.recipient = 'against';
        // « must succeed on a Constitution saving throw or age 10 years » : l'effet après « or » suit l'échec
        if ((c.gate || 'default') === 'default' && /\bmust succeed on an? (?:\w+ )?saving throw,? or\b/i.test(s.slice(0, c.idx)) && !/\.\s/.test(s.slice(s.search(/saving throw,? or/i), c.idx))) c.gate = 'fail';
        // un plafond : « increases by 2d10, to a maximum of 12d10 »
        const mx = s.slice(c.idx + c.len).match(/^[^.;]*?\bto a maximum of (\d+)d(\d+)\b|^[^.;]*?\(maximum (\d+)\)/i);
        if (mx && c.qty) c.qty.max = mx[1] ? { dice: { n: +mx[1], d: +mx[2] } } : { n: +mx[3] };
        // « A successful save ends the blindness » : la fin de l'état suit la réussite du jet annoncé
        if ((c.gate || 'default') === 'default' && c.verb === 'end' && /^\s*a successful save\b/i.test(s)) c.gate = 'success';
        // son propre jet : une sauvegarde d'une autre caractéristique que celle du sort
        // (« A creature that fails the save must succeed on a Strength saving throw or become restrained »)
        // (le jet commande ce qui le SUIT : « takes 2d8 poison damage and must make a Constitution saving throw » ne le soumet pas au jet)
        const sm = s.match(SAVE_RE);
        const ab = sm && sm.index < c.idx ? ABIL[sm[1].toLowerCase()] : !sm ? ctx.pendingSave : null;
        if (ab && c.recipient !== 'self' && (M.HOSTILE.includes(c.verb) || (c.gate && c.gate !== 'default')) && !(sp.resolution.kind === 'save' && sp.resolution.ability === ab)) {
          c.roll = { kind: 'save', ability: ab };
          c.ownSave = true;
          if (/\b(?:that|who) fails? (?:the|this|its|that) (?:saving throw|save)\b|\bon a failed save,? (?:it|the target|the creature|a creature|that creature) (?:must|also)\b|^\s*on a hit\b/i.test(s) || (!sm && ctx.pendingNest)) c.nestWin = true;
        }
        if (c.timing) return;
        let t = timingOf(win);
        let tsrc = win;
        if (t === 'cast') {
          const lead = timingOf(s.slice(0, c.idx));
          if (['hit', 'hitBy', 'damaged', 'action', 'bonus', 'enter', 'moves', 'casts', 'startEach', 'endEach', 'endSpell'].includes(lead) || (lead === 'startTurn' && /^\s*at the start of your next turn\b/i.test(s))) { t = lead; tsrc = s.slice(0, c.idx); }
        }
        // se déplacer : « If the target willingly moves 5 feet or more », « for every 5 feet it travels »
        if (t === 'moves') c.whenArg = moveArg(tsrc + ' ' + s.slice(c.idx));
        if (t === 'cast' && ctx.carry && ['inflict', 'impose', 'push', 'pull', 'prevent', 'disadvantage'].includes(c.verb)) { t = ctx.carry; c.ownSave = true; ctx.usedCarry = true; }
        // l'effet a-t-il son propre jet (nouvelle sauvegarde à ce moment-là) ?
        if (/saving throw|must succeed|must make a/i.test(s)) c.ownSave = true;
        c.timing = t;
        if (t === 'hitBy' && ['inflict', 'impose', 'push', 'pull', 'prevent', 'disadvantage'].includes(c.verb) && !c.recipient) c.recipient = 'against';
        // « On a hit, the target takes 4d8…, and you regain… » : ce qui vous revient suit la réussite du sort
        if (c.recipient === 'self' && /^\s*(?:on a hit|if the attack hits|on a failed save|if the target fails)\b/i.test(s)) c.afterWin = true;
      });
      const sentTiming = timingOf(s);
      const prevCarry = ctx.carry;
      const HOST = ['inflict', 'impose', 'push', 'pull', 'prevent', 'disadvantage'];
      ctx.carry = sentTiming !== 'cast' && (((/saving throw/i.test(s) || !local.length) && !local.some((c) => c.timing === sentTiming)) || (['hit', 'hitBy'].includes(sentTiming) && !local.some((c) => HOST.includes(c.verb)) && /^\s*(?:the attacker|that (?:creature|attacker|target)|the (?:creature|target)|it)\b/i.test(ctx.next))) ? sentTiming : null;
      // une phrase qui ne fait qu'annoncer le jet (« Each creature in the line must make a Dexterity saving throw ») garde le moment
      if (!ctx.carry && prevCarry && sentTiming === 'cast' && !local.length && /saving throw|must make|spell attack|attack roll/i.test(s)) ctx.carry = prevCarry;
      // la suite du même jet (« A creature that fails the save is also pushed… ») garde le moment
      else if (!ctx.carry && prevCarry && ctx.usedCarry && sentTiming === 'cast' && /^\s*(?:a|the|each|that) (?:creature|target)s? (?:that|who) (?:fails?|succeeds?)\b|^\s*on a (?:failed|successful) save\b/i.test(ctx.next)) ctx.carry = prevCarry;
      ctx.usedCarry = false;
      // une phrase qui annonce seulement un jet (« … must make a Constitution saving throw. ») le passe à la suivante
      // (aussi quand le jet vient APRÈS les effets de la phrase : « On a hit, the target takes 2d8 … and must make a Constitution saving throw »)
      const psm = s.match(SAVE_RE);
      // (le même jet reste annoncé pour la phrase suivante qui en parle : « A successful save… », « If it fails that save… »)
      const keepSave = !psm && ctx.pendingSave && /^\s*(?:a successful save|if (?:it|the target|the creature) (?:fails|succeeds on) (?:that|this|the) save)\b/i.test(ctx.next || '');
      const keepNest = keepSave && ctx.pendingNest;
      ctx.pendingSave = psm && local.every((c) => c.idx < psm.index) ? ABIL[psm[1].toLowerCase()] : keepSave ? ctx.pendingSave : null;
      // « On a failed save, … must make », « It must then make … » : ce jet suit l'échec du précédent
      ctx.pendingNest = keepNest || (!!ctx.pendingSave && /^\s*on a hit\b|^\s*on a failed save\b|^\s*it must then\b/i.test(s));
      // les règles de dégâts typés et « de type choisi » se recouvrent : on garde la plus précise
      const dmg = local.filter((c) => c.kind === 'damage');
      for (const c of dmg) {
        if (c.objects.length === 1 && c.objects[0] === 'damage' && dmg.some((o) => o !== c && o.qty && c.qty && SC.stable(o.qty) === SC.stable(c.qty) && o.objects[0] !== 'damage')) c.drop = true;
      }
      // projectiles multiples : "three darts ... 1d4 + 1"
      const pmm = s.match(/\b(two|three|four|five|six|seven|eight|nine|ten|\d+)\s+(?:\w+\s+){0,2}?(darts?|rays?|beams?|bolts?|motes?|meteors?|missiles?|orbs?|globes?|arrows?|blades?|needles?|shards?|projectiles?)\b/i);
      if (pmm) { ctx.pendingTimes = num(pmm[1]); ctx.pendingAt = si; }
      if (ctx.pendingTimes && si - ctx.pendingAt > 3) ctx.pendingTimes = 0;
      if (ctx.pendingTimes) {
        const d = local.find((c) => c.kind === 'damage' && !c.drop);
        if (d) { d.qty = d.qty || {}; d.qty.times = ctx.pendingTimes; ctx.pendingTimes = 0; }
      }
      // fusion des dégâts de même dé dans une même phrase ("3d8 radiant ... or 3d8 necrotic")
      const kept = local.filter((c) => !c.drop);
      for (let i = 0; i < kept.length; i++) {
        const a = kept[i];
        if (a.kind !== 'damage' || a.merged) continue;
        for (let j = i + 1; j < kept.length; j++) {
          const b = kept[j];
          if (b.kind === 'damage' && !b.merged && a.timing === b.timing && a.qty && b.qty && SC.stable(a.qty) === SC.stable(b.qty)) {
            const between = s.slice(a.at % 10000, b.at % 10000).toLowerCase();
            a.objects = [...new Set(a.objects.concat(b.objects))];
            if (/\bor\b/.test(between)) a.op = 'or';
            b.merged = true;
          }
        }
      }
      const final = kept.filter((c) => !c.merged);
      // une option d'une liste « end one of the following » : elle met fin à ce qu'elle nomme
      if (so.opt && groupVerb[so.choice] === 'end') {
        for (const c of final) if (['inflict', 'impose'].includes(c.verb)) { c.verb = 'end'; c.qty = null; }
        if (!final.length) {
          const ls = s.toLowerCase();
          const objs = splitList(ls, CONDS);
          if (/\bcurse/.test(ls)) objs.push('curse');
          if (/\bdisease/.test(ls)) objs.push('disease');
          if (/\bpoison/.test(ls) && !objs.includes('poisoned')) objs.push('poisoned');
          if (/\bexhaustion/.test(ls)) objs.push('exhaustion');
          if (/\bability scores?\b/.test(ls)) objs.push('score');
          if (/\bhit point maximum\b/.test(ls)) objs.push('hpmax');
          if (objs.length) final.push({ verb: 'end', objects: [...new Set(objs)], op: /\bor\b/.test(ls) ? 'or' : 'and', at: si * 10000, idx: 0, len: 0, kind: '', choice: so.choice, opt: so.opt, optTitle: so.title, pick: so.pick || null, timing: 'cast' });
        }
      }
      // moitié des dégâts en cas de sauvegarde réussie
      if (/half as much (?:of the \w+ )?damage|half the damage|half damage/i.test(s)) {
        const here = final.filter((c) => c.kind === 'damage');
        let targetsHalf = here.length ? here : clauses.filter((c) => c.kind === 'damage' && Math.floor(c.at / 10000) >= lastDamageSentence && lastDamageSentence >= si - 2);
        if (/\binitial\b/i.test(s)) targetsHalf = targetsHalf.slice(0, 1);
        for (const c of targetsHalf) c.gate = 'half';
      } else if (/^on a successful save|^if the (?:target|creature) succeeds|^on a success,/i.test(s.trim())) {
        for (const c of final) if (c.verb !== 'end') c.gate = 'success';
      } else if (/^on a miss|^if the attack misses/i.test(s.trim())) {
        for (const c of final) c.gate = 'miss';
      }
      // ---- conditions « si … » sur un fait, listes de seuils, « sinon », « à la place » ----
      const mk = (o) => Object.assign({ op: 'and', at: si * 10000 + 9999, idx: s.length, len: 0, kind: '', choice: so.choice, opt: so.opt, optTitle: so.title, pick: so.pick || null, timing: ctx.carry || 'cast' }, o);
      const lineHp = s.match(/^\s*(\d+) hit points or (?:fewer|less)\s*:\s*(.*)$/i);
      let cond = null;
      if (lineHp) {
        // une ligne d'une liste de seuils (« 40 hit points or fewer: deafened and blinded for 10 minutes ») :
        // les lignes voisines forment une cascade « si … sinon si … »
        if (!ctx.chain || ctx.chain.si !== si - 1) ctx.chain = { id: (ctx.chainId = (ctx.chainId || 0) + 1), si };
        ctx.chain.si = si;
        cond = { kind: 'hp', op: 'le', n: +lineHp[1], chain: ctx.chain.id };
        const rest = lineHp[2].toLowerCase();
        if (!final.some((c) => c.verb === 'impose')) {
          const objs = splitList(rest, CONDS);
          const dm = rest.match(/\bfor (\d+|one|a|an|ten|twenty) (round|minute|hour|day)s?\b/);
          if (objs.length) final.push(mk({ verb: 'impose', objects: objs, dur: dm ? { n: num(dm[1]) || 1, unit: dm[2] } : null }));
        }
        if (/\bkilled\b|\bdies\b/.test(rest) && !final.some((c) => c.verb === 'inflict' && c.objects.includes('life'))) final.push(mk({ verb: 'inflict', objects: ['life'] }));
      } else if (/^\s*otherwise\b/i.test(s) && ctx.lastCond) {
        cond = Object.assign({}, ctx.lastCond, { neg: true });
      } else cond = condOf(s);
      if (cond) {
        // « If it successfully saves three times, the spell ends »
        if (cond.kind === 'times' && /\bthe spell ends\b/i.test(s) && !final.length) final.push(mk({ verb: 'end', objects: ['magic'] }));
        for (const c of final) {
          c.cond = Object.assign({}, cond);
          if (/\binstead\b/i.test(s)) c.instead = true;
        }
        if (!cond.neg) ctx.lastCond = cond;
      } else if (!/^\s*otherwise\b/i.test(s)) ctx.lastCond = ctx.lastCond && ctx.lastCond.chain ? ctx.lastCond : null;
      // ---- un effet qui dépend d'un état imposé par le sort (« While restrained by this spell, the target takes 1d6… ») ----
      const dep = s.match(new RegExp(`\\bwhile (?:it is |the target is |the creature is )?(${CO}) (?:by|in) (?:this spell|the|it)|\\b(?:a|the|any) (?:creature|target) (?:that is |who is )?(?:already )?(${CO}) (?:by|in) (?:this spell|the|it)\\b|\\bthe (${CO}) (?:creature|target)\\b|\\b(?:is|are) already (${CO})\\b`, 'i'));
      if (dep) {
        const k = (dep[1] || dep[2] || dep[3] || dep[4]).toLowerCase();
        for (const c of final) if (!(c.verb === 'impose' && c.objects.includes(k)) && !c.escape) c.dependsOn = k;
      }
      // ---- autour de la cible : « each creature within 10 feet of the target », « the second creature » ----
      const spm = s.match(SPLASH_RE);
      let spl = null;
      if (spm) spl = { all: /each|every|any/i.test(spm[1]), size: +spm[2], always: /\b(?:hit or miss|whether you hit or miss)\b/i.test(s), save: /saving throw/i.test(s.slice(spm.index)) };
      else if (ctx.splash && /^\s*(?:the second|that|the other|each such|those|each|a|each of (?:these|those|them)) creatures?\b/i.test(s)) spl = ctx.splash;
      if (spl) for (const c of final) if (c.recipient !== 'self' && (!spm || c.idx >= spm.index)) c.splash = spl;
      ctx.splash = spm ? spl : null;
      if (final.some((c) => c.kind === 'damage')) lastDamageSentence = si;
      clauses = clauses.concat(final);
    });

    // un tableau de types sans numéros (Chaos Bolt : « Acid, Cold, Fire… ») : pour chaque ligne,
    // les dégâts annoncés d'un type variable prennent le type de cette ligne
    for (const g of [...new Set(bareRows.map((b) => b.g))]) {
      const rows = bareRows.filter((b) => b.g === g && ENERGIES.includes(b.word));
      const so = sentences.find((x) => x.pick && x.pick.g === g);
      const src = clauses.filter((c) => !c.pick && c.kind === 'damage' && c.objects.length === 1 && c.objects[0] === 'damage');
      if (!so || !rows.length || !src.length) continue;
      for (const c of src) {
        for (const r of rows) clauses.push(Object.assign(SC.clone(c), { objects: [r.word], pick: Object.assign({}, so.pick, { lo: r.lo, hi: r.lo }) }));
        c.dead = true;
      }
      clauses = clauses.filter((c) => !c.dead);
    }
    // réserve de points de vie ("Roll 5d8; the total is how many hit points…")
    if (ctx.pool) {
      const c = clauses.find((x) => x.verb === 'impose') || clauses[0];
      if (c && !c.qty) c.qty = ctx.pool;
    }
    // clauses sœurs sans quantité (même verbe, même moment, même issue) : fusion
    const MERGE = ['transform', 'perceive', 'impose', 'immune', 'resist', 'prevent', 'summon', 'communicate', 'end'];
    for (let i = 0; i < clauses.length; i++) {
      const a = clauses[i];
      if (a.dead || a.qty || a.entity || !MERGE.includes(a.verb) || (a.op || 'and') !== 'and' || a.choice) continue;
      for (let j = i + 1; j < clauses.length; j++) {
        const b = clauses[j];
        if (b.dead || b.qty || b.entity || b.verb !== a.verb || (b.op || 'and') !== 'and' || b.choice) continue;
        if ((a.timing || '') !== (b.timing || '') || pkey(a.pick) !== pkey(b.pick) || SC.stable(a.whenArg || null) !== SC.stable(b.whenArg || null) || (a.gate || '') !== (b.gate || '') || (a.recipient || '') !== (b.recipient || '') || SC.stable(a.dur || null) !== SC.stable(b.dur || null) || SC.stable(a.cond || null) !== SC.stable(b.cond || null) || SC.stable(a.splash || null) !== SC.stable(b.splash || null) || SC.stable(a.roll || null) !== SC.stable(b.roll || null)) continue;
        a.objects = [...new Set(a.objects.concat(b.objects))];
        b.dead = true;
      }
      if (a.objects.length > 1) a.objects = a.objects.filter((o) => o !== 'creature');
      a.objects = a.objects.slice(0, 4);
    }
    clauses = clauses.filter((c) => !c.dead);

    // « If the target is missing any of its hit points, it instead takes 1d12 » : l'effet de base
    // (même verbe, sans condition, plus tôt dans le texte) devient la branche « sinon »
    for (const c of clauses) {
      if (!c.instead || !c.cond) continue;
      const base0 = clauses.filter((p) => p !== c && p.at < c.at && p.verb === c.verb && !p.cond && (p.timing || 'cast') === (c.timing || 'cast')).pop();
      if (base0) base0.cond = Object.assign({}, c.cond, { neg: true });
    }
    // « If the creature is charmed, frightened…, the condition ends » : mettre fin à un état s'il est là = y mettre fin
    for (const c of clauses) if (c.cond && c.cond.kind === 'has' && c.verb === 'end' && (c.cond.any || [c.cond.cond]).every((k) => c.objects.includes(k))) c.cond = null;
    // « compel one creature to die instantly. If the creature has 100 hit points or fewer, it dies » :
    // l'effet annoncé sans condition est le même que l'effet sous condition → on garde la condition
    {
      const condKeys = new Set(clauses.filter((c) => c.cond && !c.cond.neg).map((c) => SC.stable([c.verb, c.objects.slice().sort()])));
      clauses = clauses.filter((p) => p.cond || p.qty || p.pick || !condKeys.has(SC.stable([p.verb, (p.objects || []).slice().sort()])));
    }
    // nouveau jet de sauvegarde à chaque tour
    // (il vaut pour la ligne de tirage où il est écrit, ou pour ce qui est hors des tirages ; sa
    // caractéristique est la sienne quand le texte la donne : « It must then make a Constitution saving throw »)
    const REP_RE = /(?:at the end of each of (?:its|the target's|their) turns|each time (?:it|the target) takes damage|at the end of each of its turns)[^.]*(?:repeat the saving throw|another \w* ?saving throw|make (?:a|another) \w* ?saving throw|can repeat)|(?:another|repeat the|make an?) \w* ?saving throw at the end of each of (?:its|their) turns/i;
    const repSents = sentences.filter((so) => REP_RE.test(so.text));
    if (repSents.length) {
      const laterPick = clauses.some((c) => c.pick && c.pick.at && c.pick.at !== 'cast');
      const repOf = (c) => {
        const so = repSents.find((x) => pkey(x.pick) === pkey(c.pick));
        const am = so && so.text.match(/\b(strength|dexterity|constitution|intelligence|wisdom|charisma) saving throw/i);
        const ab = am && ABIL[am[1].toLowerCase()];
        return so ? { so, roll: ab && !(sp.resolution.kind === 'save' && sp.resolution.ability === ab) ? { kind: 'save', ability: ab } : null } : null;
      };
      for (const c of clauses) {
        const r0 = repOf(c);
        if (!r0) continue;
        if (c.cond && c.cond.kind === 'times') { if (r0.roll) c.repRoll = r0.roll; continue; }
        if (!['impose', 'control', 'disadvantage', 'prevent', 'inflict'].includes(c.verb) || c.kind === 'damage' || c.roll || c.dependsOn) continue;
        c.repeatSave = true;
        if (r0.roll) c.repRoll = r0.roll;
        // « this effect ends » quand l'effet est un tirage à chaque tour (Confusion) : c'est le sort qui prend fin
        if (laterPick && !c.pick) c.endsSpell = true;
      }
    }

    // dédoublonnage (même verbe, mêmes objets, même quantité, même moment, même option)
    const optKey = (c) => (c.choice || 0) + ':' + (c.opt || 0);
    const looseKey = (c) => SC.stable([c.verb, (c.objects || []).filter(Boolean).slice().sort(), c.recipient || '', optKey(c), c.cond || null, c.splash || null, pkey(c.pick)]);
    const withQty = new Set(clauses.filter((c) => c.qty || c.entity).map(looseKey));
    clauses = clauses.filter((c) => c.qty || c.entity || !withQty.has(looseKey(c)));
    const seen = new Set();
    const out = [];
    for (const c of clauses) {
      c.objects = (c.objects || []).filter(Boolean);
      const key = SC.stable([c.verb, c.objects.slice().sort(), c.qty || null, c.entity || null, c.recipient || '', c.timing === 'cast' ? '' : c.timing, optKey(c), c.cond || null, c.splash || null, c.roll || null, pkey(c.pick), c.whenArg || null]);
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(c);
    }
    // les verbes sans objet reçoivent la cible du sort
    const tk = sp.targets.kind === 'self' ? 'self' : sp.targets.kind === 'point' ? 'creature' : sp.targets.kind;
    for (const c of out) {
      if (!c.objects.length && ['control', 'banish', 'teleport', 'push', 'pull', 'move', 'communicate', 'boost', 'inflict'].includes(c.verb)) c.objects = [c.recipient === 'self' ? 'self' : tk];
      // « la zone » qu'on déplace : la forme de la zone du sort
      // (pas un cône ni une ligne, qui ne durent pas : « move it » parle alors de la chose créée)
      c.objects = c.objects.map((o) => (o !== 'zone' ? o : sp.area && !['cone', 'line'].includes(sp.area.shape) ? sp.area.shape : /\billusion|\billusory|\bimage\b/i.test(base) ? 'illusory' : 'object'));
    }
    if (!out.length) {
      const fb = FALLBACK[(rec.category || '').toLowerCase()];
      const en = (rec.category || '').toLowerCase();
      if (ENERGIES.includes(en)) out.push({ verb: 'inflict', objects: [en] });
      else if (CONDS.includes(en)) out.push({ verb: 'impose', objects: [en] });
      else if (fb) out.push(Object.assign(SC.clone(fb), { objects: fb.objects.length ? fb.objects.slice() : [tk] }));
      else out.push({ verb: 'other', objects: [] });
    }
    sp.clauses = out.map((c) => ({
      verb: c.verb,
      objects: c.objects,
      op: c.op || 'and',
      qty: c.qty || null,
      gate: c.gate || 'default',
      timing: c.timing || 'cast',
      repeatSave: !!c.repeatSave,
      ownSave: !!c.ownSave,
      escape: c.escape || null,
      afterWin: !!c.afterWin,
      roll: c.roll || null,
      nestWin: !!c.nestWin,
      cond: c.cond || null,
      dependsOn: c.dependsOn || null,
      splash: c.splash || null,
      pick: c.pick || null,
      repRoll: c.repRoll || null,
      endsSpell: !!c.endsSpell,
      whenArg: c.whenArg || null,
      recipient: c.recipient || 'target',
      dur: c.dur || null,
      entity: c.entity || null,
      choice: c.choice || 0,
      opt: c.opt || 0,
      optTitle: c.optTitle || '',
    }));
    // se libérer : met fin aux états que le sort impose (s'ils ne sont pas nommés dans la phrase)
    const imposed = [...new Set(sp.clauses.filter((c) => c.verb === 'impose').flatMap((c) => c.objects))];
    sp.clauses = sp.clauses.filter((c) => !c.escape || c.objects.length || imposed.length);
    for (const c of sp.clauses) {
      if (!c.escape) continue;
      // on se libère des états que le sort impose (pas d'un mot de la phrase, « the trap is nearly invisible »)
      const own = c.objects.filter((o) => imposed.includes(o));
      c.objects = own.length ? own : imposed.slice(0, 3);
    }
    // « crée du feu » n'ajoute rien à un sort qui inflige déjà des dégâts de feu
    const inflicted = new Set(sp.clauses.filter((c) => c.verb === 'inflict').flatMap((c) => c.objects));
    sp.clauses = sp.clauses.filter((c) => !(c.verb === 'create' && c.objects.length && c.objects.every((o) => inflicted.has(o))));
    for (const c of sp.clauses) if (c.verb === 'create') c.objects = c.objects.filter((o) => !inflicted.has(o) || c.objects.length === 1);
    const uniq = new Set();
    sp.clauses = sp.clauses.filter((c) => { const k = SC.stable(Object.assign({}, c, { ownSave: undefined })); if (uniq.has(k)) return false; uniq.add(k); return true; });

    // ---- entités invoquées ----
    const ENT = SC.entities;
    const blockRef = ENT.blockFor(raw);
    const statText = blockRef ? null : ENT.parseStatText(raw);
    const kindChoice = ENT.kindChoiceOf(raw);
    const planeChoice = ENT.planeChoiceOf(raw);
    // les options « N créatures de FP X » remplacent la phrase générale d'invocation
    if (sp.clauses.some((c) => c.verb === 'summon' && c.entity && c.choice)) sp.clauses = sp.clauses.filter((c) => !(c.verb === 'summon' && !c.entity && !c.choice));
    let blockUsed = false;
    for (const c of sp.clauses) {
      if (c.verb !== 'summon') continue;
      const block = blockRef ? blockRef.block : statText;
      if (block && !c.entity && !blockUsed) {
        blockUsed = true;
        c.entityBlock = block;
        c.entityForms = Object.keys(block.forms || {});
        c.entity = ENT.fromBlock(block, c.entityForms[0] || null);
        c.objects = [block.type || c.objects[0] || 'creature'];
      }
      if (c.objects.length > 1) c.objects = c.objects.filter((o) => o !== 'spirit' && o !== 'creature');
      if (!c.entity) c.entity = {};
      if (c.qty && c.qty.n && !c.entity.count) c.entity.count = c.qty.n;
      c.qty = null;
      if (!c.entity.cr && !ENT.hasStats(c.entity)) c.entity.cr = ENT.crOf(raw);
      if (!c.entity.plane) c.entity.plane = ENT.planeOf(raw, c.objects);
      if (kindChoice) c.entity.kindChoice = kindChoice;
      if (planeChoice && !c.entityForms) c.entity.planeChoice = planeChoice;
    }
    // la fiche de la créature invoquée n'est pas un effet sur une cible : ses attaques et
    // ses immunités ne se répètent pas comme dégâts infligés ou immunités données
    const card = sp.clauses.find((c) => c.verb === 'summon' && c.entity && ENT.hasStats(c.entity));
    if (card) {
      const e = card.entity;
      const atk = (e.attacks || []).map((a) => SC.stable(Array.isArray(a.dice) ? a.dice : a.dice ? [a.dice.n, a.dice.d] : null));
      sp.clauses = sp.clauses.filter((c) => {
        if (c === card || c.recipient === 'self') return true;
        if (c.verb === 'inflict' && c.qty && c.qty.dice && atk.includes(SC.stable([c.qty.dice.n, c.qty.dice.d]))) return false;
        if (['immune', 'resist'].includes(c.verb) && c.objects.every((o) => (e.immune || []).concat(e.resist || [], e.condImmune || []).includes(o))) return false;
        return true;
      });
    }

    // un groupe d'options qui n'a qu'une option n'est pas un choix
    const optsByGroup = {};
    for (const c of sp.clauses) if (c.choice) (optsByGroup[c.choice] = optsByGroup[c.choice] || new Set()).add(c.opt);
    for (const c of sp.clauses) if (c.choice && optsByGroup[c.choice].size < 2) { c.choice = 0; c.opt = 0; }

    applyScaling(sp.clauses, sp.targets, higher, cantripText, sp);
    sp.meta = { id: rec.id || null, source: rec.source || 'custom' };
    return sp;
  };

  // Toutes les versions du sort (une par choix), chacune normalisée.
  SC.encodeAll = function encodeAll(rec) {
    const base = SC.encodeBase(rec);
    // chaque version devient un programme (blocs imbriqués)
    const versions = SC.expandVersions(base).map((v) => {
      v.ast.meta = base.meta;
      v.ast.name = base.name;
      return { label: v.label, ast: SC.prog.fromFlat(v.ast) };
    });
    return { versions };
  };
  // Première version (compatibilité avec les outils)
  SC.encode = function encode(rec) {
    return SC.encodeAll(rec).versions[0].ast;
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = SC.encode;
})(typeof window !== 'undefined' ? window : globalThis);

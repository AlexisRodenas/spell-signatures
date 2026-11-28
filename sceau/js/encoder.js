/* Sceau — encodeur : fiche de sort (en-tête + texte) → arbre du langage.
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
    [/\bhumanoids?\b/, 'humanoid'], [/\bbeasts?\b|\banimals?\b/, 'beast'], [/\bundead\b|\bzombies?\b|\bskeletons?\b/, 'undead'],
    [/\bfiends?\b|\bdemons?\b|\bdevils?\b/, 'fiend'], [/\bcelestials?\b|\bangel/, 'celestial'], [/\bfey\b/, 'fey'],
    [/\belementals?\b/, 'elemental'], [/\bconstructs?\b/, 'construct'], [/\baberrations?\b/, 'aberration'],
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
    if (!a && (m = t.match(/\b(\d+)-foot[- ]radius(?:,?\s*(\d+)-foot[- ](?:high|tall))?\s*(sphere|cylinder)?/))) {
      a = { shape: m[3] || (m[2] ? 'cylinder' : 'sphere'), size: num(m[1]) };
      if (m[2]) a.size3 = num(m[2]);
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
    if (!a && rm) {
      const sh = (t.match(/\b(cone|cube|line|sphere|radius)\b/) || [])[1];
      a = { shape: sh === 'radius' || !sh ? 'sphere' : sh, size: num(rm[1]) };
    }
    // portée personnelle : "à une distance de 15 pieds autour de vous" = émanation
    if (!a && range.kind === 'self' && (m = t.match(/\bto a distance of (\d+) feet|\b(\d+)-foot(?:-radius)? (?:aura|emanation)/))) {
      a = { shape: 'sphere', size: num(m[1] || m[2]) };
    }
    if (!a && range.kind === 'self' && (m = t.match(/\b(?:to a distance of|within|out to|in a|extends? (?:out )?)\s*(\d+)(?:-foot| feet)(?:-radius| radius)?\s*(?:of you|around you|from you|radius|aura|emanation)/))) {
      a = { shape: 'sphere', size: num(m[1]) };
    }
    if (!a) return null;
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
    if (ABIL[sv]) return { kind: 'save', ability: ABIL[sv], attack: null };
    let m;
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
    cands.sort((a, b) => a.i - b.i);
    const selfOnly = range.kind === 'self' && !area;
    if (selfOnly) {
      tg.kind = 'self';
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

  // Dégâts typés
  rule(new RegExp(`${DICE_RE}\\s+(${ENLIST})\\s+damage`, 'gi'), (m) => ({
    verb: 'inflict', objects: splitList(m[4].toLowerCase(), ENERGIES), op: /\bor\b/.test(m[4].toLowerCase()) ? 'or' : 'and', qty: qtyDice(m),
  }), { kind: 'damage' });
  // Dégâts d'un type choisi / déclencheur
  rule(new RegExp(`${DICE_RE}\\s+(?:extra\\s+|additional\\s+)?damage(?: of the (?:type you chose|chosen type|triggering type|same type|type)| of that type)?`, 'gi'), (m, ctx) => {
    const types = ctx.chosenTypes;
    return { verb: 'inflict', objects: types.length ? types : ['damage'], op: types.length > 1 ? 'or' : 'and', qty: qtyDice(m) };
  }, { kind: 'damage' });
  // Dégâts fixes
  rule(new RegExp(`\\b(?:takes?|deals?|dealing|taking)\\s+(\\d+)\\s+(${ENLIST})\\s+damage`, 'gi'), (m) => ({
    verb: 'inflict', objects: splitList(m[2].toLowerCase(), ENERGIES), op: /\bor\b/.test(m[2]) ? 'or' : 'and', qty: { n: parseInt(m[1], 10) },
  }), { kind: 'damage' });

  // Soins
  rule(new RegExp(`regains?\\s+(?:a number of\\s+)?hit points equal to ${DICE_RE}`, 'gi'), (m) => ({ verb: 'boost', objects: ['hp'], qty: qtyDice(m) }), { selfable: true });
  rule(new RegExp(`regains?\\s+${DICE_RE}\\s+hit points`, 'gi'), (m) => ({ verb: 'boost', objects: ['hp'], qty: qtyDice(m) }), { selfable: true });
  rule(/regains?\s+(\d+)\s+hit points/gi, (m) => ({ verb: 'boost', objects: ['hp'], qty: { n: parseInt(m[1], 10) } }), { selfable: true });
  rule(/regains?\s+(?:all\s+(?:of\s+)?(?:its|their|your)\s+hit points|hit points equal to (?:its|their) hit point maximum)/gi, () => ({ verb: 'boost', objects: ['hp'], qty: { op: 'all' } }), { selfable: true });
  rule(/regains?\s+hit points equal to half/gi, () => ({ verb: 'boost', objects: ['hp'], qty: { op: 'half' } }), { selfable: true });
  rule(new RegExp(`${DICE_RE}\\s+temporary hit points|(\\d+)\\s+temporary hit points|temporary hit points equal to ${DICE_RE}`, 'gi'), (m) => {
    let q;
    if (m[1]) q = qtyDice(m, 1);
    else if (m[4]) q = { n: parseInt(m[4], 10) };
    else if (m[5]) q = qtyDice(m, 5);
    return { verb: 'boost', objects: ['temphp'], qty: q };
  }, { selfable: true });
  rule(/temporary hit points equal to your spellcasting ability modifier/gi, () => ({ verb: 'boost', objects: ['temphp'], qty: { mod: true } }), { selfable: true });
  rule(/hit point maximum (?:increases|is increased|rises) by (\d+)|increase(?:s)? (?:its|their|the target's) hit point maximum by (\d+)/gi, (m) => ({ verb: 'boost', objects: ['hpmax'], qty: { n: parseInt(m[1] || m[2], 10) } }), { selfable: true });
  rule(/hit point maximum (?:is reduced|decreases)|reduc\w+ (?:its|the target's|their) hit point maximum/gi, () => ({ verb: 'inflict', objects: ['hpmax'] }));

  // États imposés
  rule(new RegExp(`\\b(?:is|be|are|becomes?|falls?|fall|knocked|knocks?|knock|turns?|remains?|is left|been|left)\\s+(?:\\w+\\s+){0,2}?(${COLIST})\\b`, 'gi'), (m, ctx) => {
    const before = ctx.sentence.slice(Math.max(0, m.index - 42), m.index).toLowerCase();
    if (/(immune|immunity|can't|cannot|isn't|aren't|against|already|while|unless|\bif\b|\bend|remove|cure|no longer|not\s*$|whether|condition)/.test(before)) return null;
    return { verb: 'impose', objects: splitList(m[1].toLowerCase(), CONDS), op: /\bor\b/.test(m[1]) ? 'or' : 'and' };
  });
  rule(/\b(?:has|have|gains?|suffers?)\s+the\s+(\w+)\s+condition/gi, (m) => (CONDS.includes(m[1].toLowerCase()) ? { verb: 'impose', objects: [m[1].toLowerCase()] } : null));
  rule(/\b(?:(\w+) levels? of exhaustion|suffers? (?:one|a) level of exhaustion)/gi, (m) => ({ verb: 'impose', objects: ['exhaustion'], qty: num(m[1]) > 1 ? { n: num(m[1]) } : null }));

  rule(new RegExp(`roll ${DICE_RE};? the total is how many hit points`, 'gi'), (m, ctx) => { ctx.pool = qtyDice(m); return null; });

  // Immunités / résistances / vulnérabilités
  rule(new RegExp(`immun(?:e|ity) to (?:being\\s+|the\\s+)?(${COLIST})`, 'gi'), (m, ctx) => {
    const before = ctx.sentence.slice(Math.max(0, m.index - 30), m.index).toLowerCase();
    if (/(?:creatures?|undead|that (?:are|is)|who (?:are|is)|which (?:are|is))\s*$/.test(before)) return null;
    return { verb: 'immune', objects: splitList(m[1].toLowerCase(), CONDS) };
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
  rule(new RegExp(`\\b(?:end|ends|remove|removes|cure|cures|neutralize|neutralizes|lift|lifts|suppress|suppresses|free)\\b\\s+(?:either\\s+)?(?:one|any|all|every|each|a|the)?\\s*(?:\\w+\\s+){0,3}?(diseases?|conditions?|curses?|poisons?|spells?|magical effects?|(?:${CO})|exhaustion|charm|petrification)\\b`, 'gi'), (m, ctx) => {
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
    for (const k of CONDS) if (new RegExp(`\\b${k}\\b`).test(w)) objs.push(k);
    if (/condition/.test(w)) {
      const lst = splitList(after + ' ' + (ctx.next || '').toLowerCase(), CONDS);
      objs.push(...(lst.length ? lst : ['incapacitated']));
    }
    if (!objs.length) return null;
    return { verb: 'end', objects: [...new Set(objs)], op: /\beither\b|\bone\b/.test(m[0].toLowerCase()) || /\bor\b/.test(after) ? 'or' : 'and' };
  });
  rule(/\b(?:any|each|every)\s+(?:spell|magical effect)[^.]*?\bends\b|\bdispel(?:s|led)?\b(?! magic\b)|\bdispels? magic\b/gi, () => ({ verb: 'end', objects: ['magic'] }));
  rule(/spell fails and has no effect|interrupt a creature in the process of casting/gi, () => ({ verb: 'prevent', objects: ['magic'] }));

  // Avantage / désavantage
  rule(/\b(?:has|have|gains?|gain|with|makes? [^.]{0,40}?with)\s+(advantage|disadvantage)\s+on\s+([^.;]+)/gi, (m) => {
    const phrase = m[2].split(/\b(?:until|for the duration|while|when|that|if|as long|before)\b/)[0];
    const objs = rollObjects(phrase);
    if (!objs.length) return null;
    return { verb: m[1].toLowerCase(), objects: objs };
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
  rule(/roll(?:s)? (?:a |the )?d(\d+) and subtract the number rolled from ([^.;]+)/gi, (m) => {
    const objs = rollObjects(m[2]);
    return objs.length ? { verb: 'inflict', objects: objs, qty: { dice: { n: 1, d: parseInt(m[1], 10) } } } : null;
  });

  rule(/\b(?:gains?|take|takes) (?:an |one )?additional (bonus action|action|reaction)\b/gi, (m) => ({ verb: 'boost', objects: [m[1].toLowerCase() === 'bonus action' ? 'bonus' : m[1].toLowerCase()] }), { selfable: true });

  // Vitesse et déplacements
  rule(/speed (?:is |becomes )?(?:reduced|decreases?) by (\d+) feet/gi, (m) => ({ verb: 'inflict', objects: ['speed'], qty: { n: parseInt(m[1], 10) } }));
  rule(/speed is halved|halves? (?:its|the creature's|the target's|their) speed|speed (?:is )?reduced by half/gi, () => ({ verb: 'inflict', objects: ['speed'], qty: { op: 'half' } }));
  rule(/speed (?:becomes|is reduced to|drops to|is) 0\b|speed of 0/gi, () => ({ verb: 'inflict', objects: ['speed'], qty: { op: 'set', n: 0 } }));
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
  const MOVABLE = { sphere: 'sphere', cloud: 'cloud', fog: 'cloud', wall: 'wall', hand: 'hand', weapon: 'weapon', flames: 'fire', fire: 'fire', light: 'light', cube: 'cube', cylinder: 'cylinder', storm: 'cloud', eye: 'sensor', sensor: 'sensor', disk: 'object', globe: 'sphere' };
  rule(/\byou can (?:use a bonus action to |use your action to |as a bonus action, |as an action, )?move (?:the|it|that|this|your) ?(sphere|cloud|fog|wall|hand|weapon|flames|fire|light|cube|cylinder|storm|eye|sensor|disk|globe)?\b[^.]*?(?:up to )?(\d+) feet/gi, (m, ctx) => {
    const target = m[1] ? MOVABLE[m[1].toLowerCase()] : null;
    if (!target && !/\b(?:sphere|cloud|fog|wall|hand|weapon|flames|light|storm|eye|sensor|disk|globe)\b/i.test(ctx.sentence)) return null;
    const id = target || MOVABLE[(ctx.sentence.toLowerCase().match(/\b(sphere|cloud|fog|wall|hand|weapon|flames|light|storm|eye|sensor|disk|globe)\b/) || [])[1]];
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
  rule(/\b(?:sense|senses|detect|detects|learn|learns|know|discern|discerns|locate|locates|aware of|determine|identify|reveals?|you see)\b([^.]{0,90})/gi, (m) => {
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
    return { verb: 'perceive', objects: [...new Set(objs)].slice(0, 4) };
  }, { selfable: true });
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
    if (/\bbeasts?\b/.test(s)) objs.push('beast');
    if (/appearance|look|disguise/.test(s)) objs.push('illusory');
    if (/\bstone\b|\bearth\b|\brock\b/.test(s)) objs.push('earth');
    if (/\bwater\b/.test(s)) objs.push('water');
    if (/\bmist\b|\bcloud\b|\bgas/.test(s)) objs.push('cloud');
    if (/\bplant|\btree/.test(s)) objs.push('plant');
    if (/\bobject\b/.test(s)) objs.push('object');
    if (/\bdragon\b/.test(s)) objs.push('dragon');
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
  rule(/\bbanish\w*|\bto (?:another|a harmless|its home|the ethereal) (?:plane|demiplane)\b|\bshunted\b|\binto a demiplane\b/gi, () => ({ verb: 'banish', objects: [] }));
  rule(/\breturns? (?:it |the creature |that creature |them )?to life\b|\brestores? (?:it |the creature |the target )?to life|\bbrought back to life|\bcomes? back to life|\braise (?:a|the) dead/gi, () => ({ verb: 'boost', objects: ['life'] }));
  rule(/\bdies instantly\b|\bdie instantly\b|\binstantly die\b|\bdrops? to 0 hit points\b(?! instead)/gi, (m, ctx) => (/\bif\b|\bwhen\b|\bwould\b|\buntil\b|\bor\b/.test(ctx.sentence.slice(0, m.index).toLowerCase().slice(-40)) ? null : (/\bplants?\b|\btrees?\b|\bobjects?\b/i.test(ctx.sentence) ? null : { verb: 'inflict', objects: ['life'] })));

  // Empêchements
  const CANT = [
    [/take reactions?|use reactions?/, 'reaction'], [/regain hit points|be healed/, 'hp'], [/teleport/, 'teleport'], [/cast spells?/, 'magic'],
    [/speak/, 'V'], [/\bmove\b/, 'speed'], [/\bhear\b/, 'sound'], [/\bsee\b/, 'eye'], [/\battack\b/, 'attack'], [/be (?:detected|scried|targeted by divination)/, 'sensor'],
    [/take actions?/, 'action'], [/take bonus actions?/, 'bonus'], [/enter|pass through|leave/, 'enter'],
  ];
  rule(/\bcan't ((?:take|use|regain|teleport|cast|speak|move|hear|see|attack|be detected|be scried|be targeted|enter|pass through|leave)[^.,;]*)/gi, (m) => {
    const s = m[1].toLowerCase();
    const objs = CANT.filter(([re]) => re.test(s)).map(([, id]) => id);
    return objs.length ? { verb: 'prevent', objects: [...new Set(objs)].slice(0, 3) } : null;
  });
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
  ];
  rule(/\b(?:you create|creates?|conjures?|you conjure|fills?|appears?|spring(?:s)? up|sprouts?|forms?|sheds?|produces?|you cause|causes|fill|erupts?|spreads?|springs? into existence|materializes?|comes? into being)\b[^.]*/gi, (m, ctx) => {
    const s = ctx.sentence.toLowerCase();
    if (SC.entities.planeChoiceOf(s)) return null;
    const objs = CREATED.filter(([re]) => re.test(s)).map(([, id]) => id);
    if (!objs.length) return null;
    const c = { verb: 'create', objects: [...new Set(objs)].slice(0, 2) };
    const lm = s.match(/bright light in a (\d+)-foot radius/);
    if (lm && c.objects[0] === 'light') {
      c.qty = { n: parseInt(lm[1], 10) };
      const dm = s.match(/dim light for an additional (\d+) feet/);
      if (dm) c.qty.n2 = parseInt(dm[1], 10);
    }
    return c;
  });

  rule(/\b(?:you )?creates? (?:a|an|one|any) (?:\w+ ){0,2}?(?:object|item)s?\b/gi, () => ({ verb: 'create', objects: ['object'] }));

  // ------------------------------------------------------------ contexte
  function timingOf(s) {
    const t = s.toLowerCase();
    if (/\b(?:enters?|moves? into)\s+(?:the|that|its|this|a|an)\s+(?:spell's\s+)?(?:area|space|aura|cloud|wall|sphere|cube|cylinder|fog|zone|emanation)|\bfor the first time on a turn\b/.test(t)) return 'enter';
    if (/(?<!until )(?<!until the )\bstart of (?:each of )?(?:its|their|the target's|the creature's) turns?\b|\bstarts? (?:its|their) turn\b/.test(t)) return /\bnext turn\b/.test(t) ? 'startTurn' : 'startEach';
    if (/(?<!until )(?<!until the )\bend of (?:each of )?(?:its|their|the target's|the creature's) turns\b|\bends? (?:its|their) turn\b/.test(t)) return 'endEach';
    if (/(?<!until )(?<!until the )\bend of (?:its|the target's|the creature's) next turn\b/.test(t)) return 'endTurn';
    if (/\bwhenever you hit\b|\bthe (?:first|next) time you hit\b|\bthe next time you hit\b|\bwhen you hit\b|\bthe first time you hit\b|\bhit with a (?:melee )?weapon attack\b/.test(t)) return 'hit';
    if (/\bwhen the spell ends\b/.test(t)) return 'endSpell';
    if (/\bas a bonus action\b|\buse a bonus action\b/.test(t)) return 'bonus';
    if (/\b(?:you can )?use your action\b|\bas an action\b|\bon each of your turns\b/.test(t)) return 'action';
    return 'cast';
  }

  // le sujet de la phrase est-il « vous » ?
  function subjectIsYou(sentence, idx) {
    let before = sentence.slice(0, idx).toLowerCase();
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
    if ((m = t.match(/\b(\d+)\s+hit points or (?:fewer|less)\b/))) sp.targets.maxHp = +m[1];
    if ((m = t.match(/within (\d+) feet of each other/))) sp.targets.spread = +m[1];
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
    sp.resolution = parseResolution(rec, base);
    sp.targets = parseTargets(rec, base, sp.range, sp.area, higher);
    parseDetails(sp, base);

    // phrases, en repérant les listes d'options (« choose one of the following »)
    const MARK = /\b(?:one of the following|the following (?:effects?|options?) of your choice|choose (?:one|which) of|from the (?:following )?options|choose one of|following options|typical commands|choose the nature)\b/i;
    const isOptionPara = (rawPara, p) => /^\s{2,}\S|^\s*[•*-]\s/.test(rawPara) || /^[A-Z][\w'’ -]{1,30}\.\s+\S/.test(p) || (p.length < 140 && !/[.!?]\s*$/.test(p));
    const paragraphs = base.split(/\n+/).filter((x) => x.trim());
    const sentences = [];
    let group = 0;
    let inOpts = false;
    let optIdx = 0;
    paragraphs.forEach((rawPara) => {
      const para = rawPara.trim();
      let opt = 0;
      let title = '';
      if (inOpts && isOptionPara(rawPara, para)) {
        optIdx += 1;
        opt = optIdx;
        const tm = para.match(/^([A-Z][\w'’ -]{1,30})\.\s/);
        title = tm ? tm[1] : para.replace(/[.:;]\s*$/, '');
        if (title.length > 48) title = title.slice(0, 46) + '…';
      } else if (inOpts) inOpts = false;
      para.split(/(?<=[.!?])\s+(?=[A-Z])/).forEach((s) => sentences.push({ text: s, choice: opt ? group : 0, opt, title }));
      if (MARK.test(para)) { inOpts = true; group += 1; optIdx = 0; }
    });

    const ctx = { chosenTypes: chosenTypesOf((rec.trigger || '') + '. ' + base), sentence: '', next: '', carry: null };
    let clauses = [];
    let lastDamageSentence = -1;
    sentences.forEach((so, si) => {
      const s = so.text;
      ctx.sentence = s;
      ctx.next = sentences[si + 1] ? sentences[si + 1].text : '';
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
            if (r.selfable && sp.targets.kind !== 'self' && subjectIsYou(s, m.index)) c.recipient = 'self';
            local.push(c);
          }
          if (!r.re.global) break;
        }
      }
      // Moment et durée propre de chaque clause : on lit la portion de phrase qui
      // l'entoure, puis le début de la phrase, puis le moment hérité.
      local.sort((a, b) => a.idx - b.idx);
      local.forEach((c, k) => {
        const nextIdx = local.slice(k + 1).find((o) => o.idx > c.idx);
        const tail = s.slice(c.idx + c.len);
        const pm = tail.search(/[,;.]/);
        const end = Math.min(nextIdx ? nextIdx.idx : s.length, pm >= 0 ? c.idx + c.len + pm : s.length);
        const start = Math.max(s.lastIndexOf(',', c.idx), s.lastIndexOf(';', c.idx)) + 1;
        const win = s.slice(start, Math.max(end, c.idx + c.len));
        const dm = win.match(/\bfor (\d+|one|a|an|ten) (round|minute|hour|day)s?\b/i);
        if (dm) {
          const n = num(dm[1]) || 1;
          const u = dm[2].toLowerCase();
          if (!(sp.duration.kind === u && sp.duration.n === n)) c.dur = { n, unit: u };
        }
        if (c.timing) return;
        let t = timingOf(win);
        if (t === 'cast') {
          const lead = timingOf(s.slice(0, c.idx));
          if (['hit', 'action', 'bonus', 'enter', 'startEach', 'endEach', 'endSpell'].includes(lead)) t = lead;
        }
        if (t === 'cast' && ctx.carry && ['inflict', 'impose', 'push', 'pull', 'prevent', 'disadvantage'].includes(c.verb)) { t = ctx.carry; c.ownSave = true; }
        // l'effet a-t-il son propre jet (nouvelle sauvegarde à ce moment-là) ?
        if (/saving throw|must succeed|must make a/i.test(s)) c.ownSave = true;
        c.timing = t;
      });
      const sentTiming = timingOf(s);
      ctx.carry = sentTiming !== 'cast' && (/saving throw/i.test(s) || !local.length) && !local.some((c) => c.timing === sentTiming) ? sentTiming : null;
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
      if (final.some((c) => c.kind === 'damage')) lastDamageSentence = si;
      clauses = clauses.concat(final);
    });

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
        if ((a.timing || '') !== (b.timing || '') || (a.gate || '') !== (b.gate || '') || (a.recipient || '') !== (b.recipient || '') || SC.stable(a.dur || null) !== SC.stable(b.dur || null)) continue;
        a.objects = [...new Set(a.objects.concat(b.objects))];
        b.dead = true;
      }
      if (a.objects.length > 1) a.objects = a.objects.filter((o) => o !== 'creature');
      a.objects = a.objects.slice(0, 4);
    }
    clauses = clauses.filter((c) => !c.dead);

    // nouveau jet de sauvegarde à chaque tour
    if (/(?:at the end of each of (?:its|the target's|their) turns|each time (?:it|the target) takes damage|at the end of each of its turns)[^.]*(?:repeat the saving throw|another \w* ?saving throw|make (?:a|another) \w* ?saving throw|can repeat)/i.test(base)) {
      for (const c of clauses) if (['impose', 'control', 'disadvantage', 'prevent', 'inflict'].includes(c.verb) && c.kind !== 'damage') c.repeatSave = true;
    }

    // dédoublonnage (même verbe, mêmes objets, même quantité, même moment, même option)
    const optKey = (c) => (c.choice || 0) + ':' + (c.opt || 0);
    const looseKey = (c) => SC.stable([c.verb, (c.objects || []).filter(Boolean).slice().sort(), c.recipient || '', optKey(c)]);
    const withQty = new Set(clauses.filter((c) => c.qty || c.entity).map(looseKey));
    clauses = clauses.filter((c) => c.qty || c.entity || !withQty.has(looseKey(c)));
    const seen = new Set();
    const out = [];
    for (const c of clauses) {
      c.objects = (c.objects || []).filter(Boolean);
      const key = SC.stable([c.verb, c.objects.slice().sort(), c.qty || null, c.entity || null, c.recipient || '', c.timing === 'cast' ? '' : c.timing, optKey(c)]);
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(c);
    }
    // les verbes sans objet reçoivent la cible du sort
    const tk = sp.targets.kind === 'self' ? 'self' : sp.targets.kind === 'point' ? 'creature' : sp.targets.kind;
    for (const c of out) {
      if (!c.objects.length && ['control', 'banish', 'teleport', 'push', 'pull', 'move', 'communicate', 'boost', 'inflict'].includes(c.verb)) c.objects = [c.recipient === 'self' ? 'self' : tk];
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
      recipient: c.recipient || 'target',
      dur: c.dur || null,
      entity: c.entity || null,
      choice: c.choice || 0,
      opt: c.opt || 0,
      optTitle: c.optTitle || '',
    }));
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

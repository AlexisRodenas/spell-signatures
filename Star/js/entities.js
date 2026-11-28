/* Star — entités invoquées : fiche (sorts « summon »), nom + FP + plan
 * d'origine (sorts « conjure »). Règles génériques, appliquées à tout sort
 * qui fait apparaître une créature. */
(function (root) {
  'use strict';
  const SC = root.SC;
  const E = (SC.entities = {});

  const WORDS = { a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, twelve: 12, twenty: 20 };
  const num = (s) => (s == null ? null : /^\d+$/.test(s) ? +s : WORDS[String(s).toLowerCase()] || null);

  // ---------- plan d'origine ----------
  const ELEMENT_PLANE = { air: 'planeAir', earth: 'planeEarth', fire: 'planeFire', water: 'planeWater' };
  const KIND_PLANE = { fey: 'feywild', celestial: 'upper', fiend: 'lower' };
  E.KIND_PLANE = KIND_PLANE;
  E.planeOf = function planeOf(text, kinds) {
    const t = (text || '').toLowerCase();
    let m;
    if ((m = t.match(/elemental plane of (air|earth|fire|water)/))) return ELEMENT_PLANE[m[1]];
    if ((m = t.match(/\b(air|earth|fire|water) elementals?\b/))) return ELEMENT_PLANE[m[1]];
    if (/\bfeywild\b|\bfey spirits?\b/.test(t)) return 'feywild';
    if (/\bshadowfell\b|\bshadowy spirit|\bshadow spirit/.test(t)) return 'shadowfell';
    if (/\babyss\b|\bnine hells\b|\blower planes?\b|\bdemons?\b|\bdevils?\b/.test(t)) return 'lower';
    if (/\bupper planes?\b|\bcelestial realms?\b/.test(t)) return 'upper';
    if (/\bethereal plane\b/.test(t)) return 'ethereal';
    if (/\bastral plane\b/.test(t)) return 'astral';
    if (/\bfar realm\b/.test(t)) return 'farRealm';
    for (const k of kinds || []) if (KIND_PLANE[k]) return KIND_PLANE[k];
    if (/\banother plane\b|\bother planes?\b|\bplanes? of existence\b|\bextraplanar\b|\botherworldly\b/.test(t)) return 'anyPlane';
    return null;
  };

  // ---------- indice de dangerosité ----------
  E.crOf = function crOf(s) {
    const m = (s || '').toLowerCase().match(/challenge rating (?:of )?(\d+)(?:\/(\d+))? or lower/);
    if (!m) return null;
    return m[2] ? { a: +m[1], b: +m[2] } : { n: +m[1] };
  };

  // Option « N créatures de FP X ou moins » (sorts conjure)
  E.OPTION_RE = /\b(one|two|three|four|five|six|eight|\d+)\s+(beasts?|fey creatures?|fey|elementals?|celestials?|fiends?|demons?|devils?|creatures?|undead|spirits?)\s+of challenge rating (\d+(?:\/\d+)?) or lower/gi;
  const KIND_WORD = (w) => {
    w = w.toLowerCase();
    if (/beast/.test(w)) return 'beast';
    if (/fey/.test(w)) return 'fey';
    if (/elemental/.test(w)) return 'elemental';
    if (/celestial/.test(w)) return 'celestial';
    if (/fiend|demon|devil/.test(w)) return 'fiend';
    if (/undead/.test(w)) return 'undead';
    if (/spirit/.test(w)) return 'spirit';
    return 'creature';
  };
  E.optionEntity = function optionEntity(m) {
    return { kind: KIND_WORD(m[2]), count: num(m[1]), cr: E.crOf('challenge rating ' + m[3] + ' or lower') };
  };

  // Choix du type de la créature : « celestial, fey, or fiend (your choice) »
  E.kindChoiceOf = function kindChoiceOf(text) {
    const m = (text || '').toLowerCase().match(/\b(celestial|fey|fiend|elemental)s?,\s*(?:an?\s+)?(celestial|fey|fiend|elemental)s?,?\s*or\s*(?:an?\s+)?(celestial|fey|fiend|elemental)s?\b[^.]{0,30}(?:your choice|of your choice|you choose)/);
    return m ? [...new Set([m[1], m[2], m[3]])] : null;
  };
  // Choix d'un élément : « an area of air, earth, fire, or water »
  E.planeChoiceOf = function planeChoiceOf(text) {
    const m = (text || '').toLowerCase().match(/\b(air|earth|fire|water),\s*(air|earth|fire|water),\s*(air|earth|fire|water),?\s*or\s*(air|earth|fire|water)\b/);
    return m ? [m[1], m[2], m[3], m[4]].map((e) => ELEMENT_PLANE[e]) : null;
  };

  // ---------- fiche → entité ----------
  const dice = (a) => (Array.isArray(a) ? { n: a[0], d: a[1] } : a || null);
  function convAttack(a) {
    return {
      kind: a.kind || 'melee',
      range: a.range || null,
      dice: dice(a.dice),
      bonus: a.bonus || 0,
      lvl: !!a.lvl,
      type: a.type || 'damage',
      plus: a.plus ? { dice: dice(a.plus.dice), type: a.plus.type } : null,
    };
  }
  E.fromBlock = function fromBlock(block, formName) {
    const f = (formName && block.forms && block.forms[formName]) || {};
    const g = (k) => (f[k] !== undefined ? f[k] : block[k]);
    return {
      form: formName || null,
      size: g('size') || null,
      plane: g('plane') || null,
      cr: null,
      count: null,
      ac: g('ac') ? Object.assign({}, g('ac')) : null,
      hp: g('hp') ? Object.assign({}, g('hp')) : null,
      speed: g('speed') ? Object.assign({}, g('speed')) : null,
      senses: g('senses') ? Object.assign({}, g('senses')) : null,
      multi: g('multi') || null,
      attacks: (g('attacks') || []).map(convAttack),
      resist: (g('resist') || []).slice(),
      immune: (g('immune') || []).slice(),
      condImmune: (g('condImmune') || []).slice(),
      traits: SC.clone(g('traits') || []),
    };
  };
  E.blockFor = function blockFor(text) {
    const m = (text || '').match(/uses? the ([A-Za-z' ]+?) stat block/i);
    if (!m) return null;
    const blocks = root.SCEAU_STATBLOCKS || {};
    const key = m[1].toLowerCase().trim();
    return blocks[key] ? { key, block: blocks[key] } : null;
  };

  // ---------- bloc de statistiques collé dans un texte (sorts maison) ----------
  // Reconnaît les lignes usuelles : Armor Class, Hit Points, Speed, Senses,
  // attaques « Melee/Ranged … Attack … Hit: XdY + N type damage ».
  E.parseStatText = function parseStatText(text) {
    const t = text || '';
    // fiche écrite en prose : « The golem is a Large construct with AC 15, 40 hit points, and a walking speed of 20 feet »
    const prose = /\b(?:summon|conjure|create|call forth)\b/i.test(t) && /\b(?:AC|Armor Class)\s+\d+/.test(t) && /\b\d+\s+hit points\b/i.test(t);
    if ((!/Armor Class\s+\d+/i.test(t) || !/Hit Points\s+\d+/i.test(t)) && !prose) return null;
    const b = { attacks: [], resist: [], immune: [], condImmune: [] };
    let m;
    if (prose) {
      if ((m = t.match(/\b(?:AC|Armor Class)\s+(\d+)/))) b.ac = { n: +m[1], lvl: false };
      if ((m = t.match(/\b([1-9]\d*)\s+hit points\b/i))) b.hp = { n: +m[1], per: 0 };
      if ((m = t.match(/\b(?:walking )?speed of (\d+) feet/i))) b.speed = { walk: +m[1] };
      for (const k of ['fly', 'swim', 'climb', 'burrow']) {
        const x = t.match(new RegExp(`\\b${k}(?:ing)? speed of (\\d+) feet`, 'i'));
        if (x) b.speed = Object.assign(b.speed || {}, { [k]: +x[1] });
      }
      const EN = ['acid', 'bludgeoning', 'cold', 'fire', 'force', 'lightning', 'necrotic', 'piercing', 'poison', 'psychic', 'radiant', 'slashing', 'thunder'];
      if ((m = t.match(/\bimmune to ([^.]+?) damage/i))) b.immune = EN.filter((e) => new RegExp(`\\b${e}\\b`, 'i').test(m[1]));
      if ((m = t.match(/\bresistan(?:ce|t) to ([^.]+?) damage/i))) b.resist = EN.filter((e) => new RegExp(`\\b${e}\\b`, 'i').test(m[1]));
    }
    if ((m = t.match(/\b(Tiny|Small|Medium|Large|Huge|Gargantuan)\s+(\w+)/))) {
      b.size = { tiny: 'T', small: 'S', medium: 'M', large: 'L', huge: 'H', gargantuan: 'G' }[m[1].toLowerCase()];
      b.type = m[2].toLowerCase().replace(/s$/, '');
    }
    if ((m = t.match(/Armor Class\s+(\d+)(\s*\+\s*(?:the|this) (?:spell's )?level)?/i))) b.ac = { n: +m[1], lvl: !!m[2] };
    if ((m = t.match(/Hit Points\s+(\d+)(?:[^.\n]*?\+\s*(\d+)\s+for each (?:spell )?level)?/i))) b.hp = { n: +m[1], per: m[2] ? +m[2] : 0 };
    if (!prose && (m = t.match(/Speed\s+([^\n]+)/i))) {
      b.speed = {};
      const w = m[1].match(/^(\d+)\s*ft/);
      if (w) b.speed.walk = +w[1];
      for (const k of ['fly', 'swim', 'climb', 'burrow']) { const x = m[1].match(new RegExp(k + '\\s+(\\d+)')); if (x) b.speed[k] = +x[1]; }
    }
    if ((m = t.match(/darkvision\s+(\d+)/i))) b.senses = { darkvision: +m[1] };
    if (/number of attacks equal to half/i.test(t)) b.multi = 'half';
    const at = /(Melee|Ranged)[^\n.]*?Attack[^\n]*?Hit:\s*(\d+)d(\d+)\s*(?:\+\s*(\d+))?\s*(\+\s*the spell's level)?\s*(\w+) damage/gi;
    while ((m = at.exec(t))) b.attacks.push({ kind: m[1].toLowerCase(), dice: [+m[2], +m[3]], bonus: m[4] ? +m[4] : 0, lvl: !!m[5], type: m[6].toLowerCase() });
    return b;
  };

  // l'entité porte-t-elle une fiche chiffrée ?
  E.hasStats = (e) => !!(e && (e.ac || e.hp || (e.attacks && e.attacks.length)));

  if (typeof module !== 'undefined' && module.exports) module.exports = E;
})(typeof window !== 'undefined' ? window : globalThis);

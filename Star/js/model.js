/* Star — modèle : la grammaire d'un sort (l'arbre que la figure dessine).
 *
 * sort = {
 *   level 0-9,
 *   casting   : { unit, n, ritual, trigger },
 *   components: { v, s, m, cost, consumed },
 *   range     : { kind, n },
 *   duration  : { kind, n, concentration },
 *   upcast    : null | 'special'
 *   targets   : { kind, count, upTo, all, filters[], scale, except[], maxSize, maxHp, spread },
 *   area      : null | { shape, size, size2, size3, origin, scale, mobile },
 *   resolution: { kind: none|save|attack|check, ability, attack, adv[], dis[] },
 *   clauses   : [ { verb, objects[], qty, gate, timing, repeatSave, recipient, dur, entity } ]
 * }
 * L'école (school) reste dans les données du sort mais ne fait pas partie de
 * la figure : elle n'entre ni dans le dessin, ni dans la signature.
 */
(function (root) {
  'use strict';
  const SC = root.SC;

  const M = (SC.model = {});

  M.SCHOOLS = ['abjuration', 'conjuration', 'divination', 'enchantment', 'evocation', 'illusion', 'necromancy', 'transmutation'];
  M.CAST_UNITS = ['action', 'bonus', 'reaction', 'minute', 'hour', 'special'];
  M.TRIGGERS = { attacked: 'attack', damaged: 'damage', spell: 'magic', fall: 'fall', death: 'corpse', other: 'special' };
  M.RANGE_KINDS = ['self', 'touch', 'ft', 'mile', 'sight', 'unlimited', 'special'];
  M.DURATION_KINDS = ['instant', 'round', 'minute', 'hour', 'day', 'year', 'dispelled', 'dispelled_trigger', 'special'];
  M.TARGET_KINDS = ['self', 'creature', 'humanoid', 'beast', 'undead', 'plant', 'fiend', 'celestial', 'fey', 'elemental', 'construct', 'dragon', 'giant', 'corpse', 'object', 'weapon', 'ammo', 'door', 'point'];
  M.EXCEPT_KINDS = ['undead', 'construct', 'plant', 'beast', 'humanoid', 'fiend', 'celestial', 'fey', 'elemental', 'dragon', 'giant', 'ooze', 'aberration', 'monstrosity'];
  M.FILTERS = ['eye', 'willing', 'chosen'];
  M.SIZES = ['T', 'S', 'M', 'L', 'H', 'G'];
  M.AREA_SHAPES = ['sphere', 'cube', 'cone', 'line', 'cylinder', 'square', 'wall'];
  M.ORIGINS = ['point', 'self', 'creature'];
  M.RESOLUTIONS = ['none', 'save', 'attack', 'check'];
  M.ABILITIES = ['str', 'dex', 'con', 'int', 'wis', 'cha'];
  M.PLANES = ['material', 'feywild', 'shadowfell', 'planeAir', 'planeEarth', 'planeFire', 'planeWater', 'upper', 'lower', 'ethereal', 'astral', 'farRealm', 'anyPlane'];
  M.VERBS = ['inflict', 'boost', 'impose', 'end', 'resist', 'immune', 'vulnerable', 'advantage', 'disadvantage', 'prevent', 'push', 'pull', 'teleport', 'move', 'summon', 'banish', 'create', 'transform', 'perceive', 'communicate', 'control', 'cast', 'reroll', 'other'];
  // Verbes « hostiles » : par défaut ils ne s'appliquent que si la cible rate
  // son jet (ou si l'attaque touche). Les autres s'appliquent sans condition.
  M.HOSTILE = ['inflict', 'impose', 'vulnerable', 'disadvantage', 'prevent', 'push', 'pull', 'banish', 'control'];
  M.GATES = ['default', 'half', 'success', 'fail', 'always', 'miss'];
  M.TIMINGS = ['cast', 'startTurn', 'endTurn', 'startEach', 'endEach', 'enter', 'trigger', 'action', 'bonus', 'hit', 'hitBy', 'damaged', 'escape', 'endSpell'];
  M.RECIPIENTS = ['target', 'self', 'against', 'crowd'];
  M.QTY_OPS = ['', 'set', 'minus', 'times', 'half', 'upto', 'all'];
  M.QTY_UNITS = ['', 'mile', 'round', 'minute', 'hour', 'day', 'year'];
  M.DUR_UNITS = ['round', 'minute', 'hour', 'day'];
  M.DICE = [4, 6, 8, 10, 12, 20];
  M.SPEEDS = ['walk', 'fly', 'swim', 'climb', 'burrow'];

  M.blank = function blank() {
    return {
      level: 1,
      school: 'evocation',
      casting: { unit: 'action', n: 1, ritual: false, trigger: null },
      components: { v: true, s: true, m: false, cost: 0, consumed: false },
      range: { kind: 'ft', n: 60 },
      duration: { kind: 'instant', n: 1, concentration: false },
      upcast: null,
      targets: { kind: 'creature', count: 1, upTo: false, all: false, filters: [], scale: 0, except: [], maxSize: null, maxHp: null, spread: null },
      area: null,
      resolution: { kind: 'none', ability: null, attack: null, adv: [], dis: [] },
      clauses: [M.blankClause()],
    };
  };
  M.blankClause = function blankClause() {
    return { verb: 'inflict', objects: ['fire'], op: 'and', qty: null, gate: 'default', timing: 'cast', repeatSave: false, recipient: 'target', dur: null, entity: null };
  };
  M.blankEntity = function blankEntity() {
    return { form: null, size: null, plane: null, cr: null, count: null, ac: null, hp: null, speed: null, senses: null, multi: null, attacks: [], resist: [], immune: [], condImmune: [], traits: [] };
  };

  const compact = (o) => {
    if (!o || typeof o !== 'object') return o;
    const r = {};
    for (const [k, v] of Object.entries(o)) {
      if (v === null || v === undefined || v === '' || v === false) continue;
      if (Array.isArray(v) && !v.length) continue;
      r[k] = v;
    }
    return Object.keys(r).length ? r : null;
  };

  // Nettoie un arbre (valeurs par défaut, champs vides retirés) pour que deux
  // figures identiques aient exactement la même signature.
  M.normalize = function normalize(sp) {
    const s = SC.clone(sp);
    const b = M.blank();
    for (const k of ['casting', 'components', 'range', 'duration', 'targets', 'resolution']) s[k] = Object.assign({}, b[k], s[k] || {});
    s.level = Math.max(0, Math.min(9, s.level | 0));
    s.targets.filters = (s.targets.filters || []).slice().sort();
    s.targets.except = (s.targets.except || []).slice().sort();
    s.resolution.adv = (s.resolution.adv || []).slice().sort();
    s.resolution.dis = (s.resolution.dis || []).slice().sort();
    if (s.area) s.area = Object.assign({ origin: 'point', size2: null, size3: null, scale: null, mobile: false }, s.area);
    else s.area = null;
    s.clauses = (s.clauses || []).map((c) => {
      const o = Object.assign(M.blankClause(), c);
      o.objects = (o.objects || []).filter(Boolean);
      if (o.objects.length < 2) o.op = 'and';
      if (o.qty) {
        const q = {};
        for (const [k, v] of Object.entries(o.qty)) {
          if (v === null || v === undefined || v === '' || v === false) continue;
          if (v === 0 && !(k === 'n' && o.qty.op === 'set')) continue;
          q[k] = v;
        }
        o.qty = Object.keys(q).length ? q : null;
      }
      // une durée propre : un nombre, ou des dés (« for 3d6 minutes »)
      o.dur = o.dur && o.dur.dice ? { dice: { n: o.dur.dice.n, d: o.dur.dice.d }, unit: o.dur.unit } : o.dur && o.dur.n ? { n: o.dur.n, unit: o.dur.unit } : null;
      if (o.entity) {
        const e = Object.assign(M.blankEntity(), o.entity);
        for (const k of ['ac', 'hp', 'speed', 'senses', 'cr']) e[k] = compact(e[k]);
        for (const k of ['resist', 'immune', 'condImmune']) e[k] = (e[k] || []).slice().sort();
        e.attacks = (e.attacks || []).map((a) => compact(a)).filter(Boolean);
        o.entity = compact(e);
      }
      return o;
    });
    return s;
  };

  // Signature : tout ce que la figure dessine, et rien d'autre.
  M.signature = function signature(sp) {
    const s = M.normalize(sp);
    delete s.name;
    delete s.meta;
    delete s.school;
    if (s.clauses) for (const c of s.clauses) if (c.entity) delete c.entity.form;
    return SC.stable(s);
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = M;
})(typeof window !== 'undefined' ? window : globalThis);

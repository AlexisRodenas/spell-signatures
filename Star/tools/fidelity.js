// Fidélité : la figure dit-elle ce que dit la description ?
// Compare le texte de chaque sort (sans « At Higher Levels ») à ce qui est
// encodé dans ses versions, et liste ce qui manque :
//   dés       un « NdM » du texte absent de la figure
//   dégâts    un type de dégâts du texte absent
//   états     un état (aveuglé, charmé…) du texte absent
//   pieds     une distance « N feet » du texte absente (zone, portée, quantité)
//   coup      « quand une cible est touchée / la prochaine fois que vous touchez » sans bloc « au coup au but »
//   cible     « vous touchez un objet (carquois, arme…) » alors que la figure vise une créature
// Usage : node tools/fidelity.js [--list] [--only=dés,coup] [--spell="Flame Arrows"]
const SC = require('./load')();
const S = globalThis.SCEAU_SPELLS;
const args = process.argv.slice(2);
const list = args.includes('--list');
const only = (args.find((a) => a.startsWith('--only=')) || '').slice(7).split(',').filter(Boolean);
const one = (args.find((a) => a.startsWith('--spell=')) || '').slice(8);

const EN = ['acid', 'bludgeoning', 'cold', 'fire', 'force', 'lightning', 'necrotic', 'piercing', 'poison', 'psychic', 'radiant', 'slashing', 'thunder'];
const CO = ['blinded', 'charmed', 'deafened', 'frightened', 'grappled', 'incapacitated', 'invisible', 'paralyzed', 'petrified', 'poisoned', 'prone', 'restrained', 'stunned', 'unconscious'];
const CREATURE_WORDS = /^(?:creature|humanoid|beast|undead|ally|allies|target|corpse|dead|willing|living|fiend|celestial|fey|elemental|construct|dragon|giant|plant|monstrosity|ooze|aberration|creatures|humanoids|beasts|one|another|up|any|each|that|you|yourself|him|her|it|them)$/;

function baseText(rec) {
  let t = (rec.description || '').replace(/\r/g, '');
  const hi = t.search(/At Higher Levels\.?/i);
  if (hi >= 0) t = t.slice(0, hi);
  // la montée des sorts mineurs (5e, 11e, 17e niveau) n'est pas dessinée
  return t.replace(/[^.\n]*(?:when you reach 5th level|at 5th level|reach 5th level|(?:5th|11th|17th) level)[^.\n]*\.?/gi, ' ');
}
function encodedText(versions) {
  return versions.map((v) => JSON.stringify(v.ast)).join(' ');
}
function hasWhen(versions, on) {
  let ok = false;
  for (const v of versions) SC.prog.walk(v.ast.program, 'p', (n) => { if (n.t === 'when' && n.on === on) ok = true; });
  return ok;
}
function scopeKinds(versions) {
  const out = new Set();
  for (const v of versions) SC.prog.walk(v.ast.program, 'p', (n) => { if (n.t === 'scope') out.add(n.bind.kind === 'targets' ? n.bind.who : n.bind.kind); });
  return out;
}

const issues = {};
const add = (k, name, detail) => { (issues[k] = issues[k] || []).push({ name, detail }); };
for (const rec of S) {
  if (one && rec.name !== one) continue;
  const t = baseText(rec);
  const tl = t.toLowerCase();
  const { versions } = SC.encodeAll(rec);
  const enc = encodedText(versions);
  // dés
  const dice = [...new Set([...tl.matchAll(/\b(\d+)d(\d+)\b/g)].map((m) => m[1] + 'd' + m[2]))];
  const missD = dice.filter((d) => {
    const [n, f] = d.split('d');
    return !enc.includes(`"n":${n},"d":${f}`) && !enc.includes(`"dice":{"n":${n},"d":${f}`) && !enc.includes(d);
  });
  if (missD.length) add('dés', rec.name, missD.join(', '));
  // types de dégâts
  const en = EN.filter((e) => new RegExp(`\\b${e}\\b[^.]{0,30}damage|damage[^.]{0,12}\\b${e}\\b`).test(tl));
  const missE = en.filter((e) => !enc.includes(`"${e}"`));
  if (missE.length) add('dégâts', rec.name, missE.join(', '));
  // états
  const co = CO.filter((c) => new RegExp(`\\b${c}\\b`).test(tl));
  const missC = co.filter((c) => !enc.includes(`"${c}"`));
  if (missC.length) add('états', rec.name, missC.join(', '));
  // distances
  const ft = [...new Set([...tl.matchAll(/\b(\d+)[- ](?:foot|feet)\b/g)].map((m) => +m[1]))];
  const missF = ft.filter((n) => !new RegExp(`:${n}[,}]`).test(enc));
  if (missF.length) add('pieds', rec.name, missF.join(', '));
  // déclencheur « au coup au but »
  const HIT = /\b(?:when|whenever|each time|the (?:next|first) time)\b[^.]{0,60}?\b(?:is hit|are hit|you hit|hits?)\b(?! points?| dice)/;
  if (HIT.test(tl) && !hasWhen(versions, 'hit') && !hasWhen(versions, 'hitBy')) add('coup', rec.name, tl.match(HIT)[0]);
  // cible : un objet touché
  const tm = tl.match(/\byou touch (?:a|an|one|the|up to \w+) ((?:[a-z-]+ ?){1,4})/);
  if (tm && !tm[1].trim().split(' ').some((w) => CREATURE_WORDS.test(w)) && !/\bpoint\b|\bability\b/.test(tm[1])) {
    const kinds = scopeKinds(versions);
    if (![...kinds].some((k) => ['object', 'weapon', 'ammo', 'self'].includes(k))) add('cible', rec.name, tm[0] + ' → ' + [...kinds].join('/'));
  }
}
const keys = Object.keys(issues).filter((k) => !only.length || only.includes(k));
let total = new Set();
for (const k of keys) for (const i of issues[k]) total.add(i.name);
console.log(`Sorts : ${S.length} — sorts avec au moins un manque : ${total.size}`);
for (const k of keys) {
  console.log(`  ${k.padEnd(8)} ${String(issues[k].length).padStart(4)} sorts`);
  if (list) for (const i of issues[k]) console.log(`      ${i.name} : ${i.detail}`);
}

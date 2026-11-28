// Banc d'essai : des sorts maison (tools/custom_spells.js) passent par le même
// chemin que le formulaire « Sort depuis un texte ». Pour chacun :
//   - ce que la lecture de sa figure doit dire (attendus) : trouvé ou manquant ;
//   - pas de repli « effet particulier » ;
//   - pas de chevauchement dans la figure ;
//   - pas d'ambiguïté : sa figure n'est celle d'aucun autre sort (maison ou officiel).
// Usage : node tools/custom_test.js [--read] [nom]
const SC = require('./load')();
const CUSTOM = require('./custom_spells');
const args = process.argv.slice(2);
const showRead = args.includes('--read');
const only = args.filter((a) => !a.startsWith('--'));

const readingOf = (ast) => {
  const d = SC.describe(ast);
  return d.sections.map((s) => s.lines.map((l) => '  '.repeat(l.depth || 0) + l.text).join('\n')).join('\n');
};

// figures des sorts officiels (dessin SVG)
const sigs = new Map();
for (const r of globalThis.SCEAU_SPELLS) for (const v of SC.encodeAll(r).versions) sigs.set(SC.renderSVG(v.ast, {}), r.name);

let ok = 0;
let total = 0;
const bad = [];
for (const { rec, expect } of CUSTOM) {
  if (only.length && !only.some((o) => rec.name.toLowerCase().includes(o.toLowerCase()))) continue;
  const { versions } = SC.encodeAll(rec);
  const text = versions.map((v) => readingOf(v.ast)).join('\n');
  const miss = Object.entries(expect).filter(([, re]) => !re.test(text)).map(([k]) => k);
  const problems = [];
  for (const v of versions) {
    if (v.ast.program.t === 'effect' && v.ast.program.verb === 'other') problems.push('effet particulier (repli)');
    const ov = SC.overlaps(SC.layout(v.ast));
    if (ov.length) problems.push(`${ov.length} chevauchement(s)`);
    const sig = SC.renderSVG(v.ast, {});
    if (sigs.has(sig) && sigs.get(sig) !== rec.name) problems.push(`même figure que « ${sigs.get(sig)} »`);
    sigs.set(sig, rec.name);
  }
  const n = Object.keys(expect).length;
  total += n;
  ok += n - miss.length;
  console.log(`${miss.length || problems.length ? '✗' : '✓'} ${rec.name} — ${n - miss.length}/${n} idées lues${versions.length > 1 ? ` (${versions.length} versions)` : ''}`);
  for (const k of miss) console.log(`     manque : ${k}`);
  for (const p of problems) console.log(`     problème : ${p}`);
  if (showRead) console.log(text.split('\n').map((l) => '       | ' + l).join('\n'));
  if (miss.length || problems.length) bad.push(rec.name);
}
console.log(`\nIdées lues : ${ok}/${total} — sorts complets : ${CUSTOM.length - bad.length}/${CUSTOM.length}`);

// Mutations : on change UN détail du texte ; la figure doit changer (sinon ce détail n'est pas dessiné)
const ABIL = ['Strength', 'Dexterity', 'Constitution', 'Intelligence', 'Wisdom', 'Charisma'];
const EN = ['acid', 'cold', 'fire', 'force', 'lightning', 'necrotic', 'poison', 'psychic', 'radiant', 'thunder', 'bludgeoning', 'piercing', 'slashing'];
const CO = ['blinded', 'charmed', 'deafened', 'frightened', 'paralyzed', 'poisoned', 'prone', 'restrained', 'stunned'];
const MUT = [
  ['dé', /\b(\d+)d(\d+)\b/, (m) => `${+m[1] + 1}d${m[2]}`],
  ['type de dégâts', new RegExp(`\\b(${EN.join('|')})( damage)`), (m) => `${EN[(EN.indexOf(m[1]) + 3) % EN.length]}${m[2]}`],
  ['caractéristique du jet', new RegExp(`\\b(${ABIL.join('|')})( saving throw| check)`), (m) => `${ABIL[(ABIL.indexOf(m[1]) + 2) % 6]}${m[2]}`],
  ['distance', /\b(\d+) feet\b/, (m) => `${+m[1] + 5} feet`],
  ['état', new RegExp(`\\b(${CO.join('|')})\\b`), (m) => CO[(CO.indexOf(m[1]) + 4) % CO.length]],
];
let mutOk = 0;
let mutTot = 0;
const blind = [];
for (const { rec } of CUSTOM) {
  if (only.length && !only.some((o) => rec.name.toLowerCase().includes(o.toLowerCase()))) continue;
  const fig = (r) => SC.encodeAll(r).versions.map((v) => SC.renderSVG(v.ast, {})).join('|');
  const ref = fig(rec);
  for (const [what, re, f] of MUT) {
    const m = rec.description.match(re);
    if (!m) continue;
    const desc = rec.description.slice(0, m.index) + f(m) + rec.description.slice(m.index + m[0].length);
    // la caractéristique du jet est aussi dans la fiche
    const r2 = Object.assign({}, rec, { description: desc });
    if (what === 'caractéristique du jet' && rec.save) r2.save = f(m).slice(0, 3).toUpperCase();
    mutTot++;
    if (fig(r2) !== ref) mutOk++;
    else blind.push(`${rec.name} : ${what} « ${m[0]} » → « ${f(m)} »`);
  }
}
console.log(`Mutations vues par la figure : ${mutOk}/${mutTot}`);
for (const b of blind) console.log('   pas vu : ' + b);

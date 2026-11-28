// Sorts de test (../data/test_spells.json) : des sorts originaux, un par mécanique.
// Sur les données publiées (SRD + sorts de test), chaque sort de test doit :
//   - être compris sans repli « effet particulier » ;
//   - n'avoir aucun chevauchement dans sa figure (chiffres cisterciens et arabes) ;
//   - avoir une figure qu'aucun autre sort ne partage ;
//   - pour une invocation, trouver sa fiche (data/statblocks.js).
// Usage : node tools/test_spells.js [--read] [nom]     (code de sortie 1 en cas d'échec)
process.env.SCEAU_PUBLIC = '1';
const SC = require('./load')();
const args = process.argv.slice(2);
const showRead = args.includes('--read');
const only = args.filter((a) => !a.startsWith('--')).map((a) => a.toLowerCase());

const ALL = globalThis.SCEAU_SPELLS;
const TESTS = ALL.filter((r) => r.source === 'Sort de test');
const readingOf = (ast) => SC.describe(ast).sections
  .map((s) => s.lines.map((l) => '  '.repeat(l.depth || 0) + l.text).join('\n')).join('\n');

// figures de tous les sorts publiés, pour repérer les ambiguïtés
const owners = new Map();
for (const r of ALL) {
  for (const v of SC.encodeAll(r).versions) {
    const sig = SC.renderSVG(v.ast, {});
    if (!owners.has(sig)) owners.set(sig, new Set());
    owners.get(sig).add(r.name);
  }
}

let failed = 0;
for (const rec of TESTS) {
  if (only.length && !only.some((o) => rec.name.toLowerCase().includes(o))) continue;
  const problems = [];
  let versions = [];
  try {
    ({ versions } = SC.encodeAll(rec));
  } catch (e) {
    problems.push(`erreur d'encodage : ${e.message}`);
  }
  if (!versions.length && !problems.length) problems.push('aucune figure');
  const texts = [];
  for (const v of versions) {
    const who = v.label ? ` [${v.label}]` : '';
    if (v.ast.program.t === 'effect' && v.ast.program.verb === 'other') problems.push(`repli « effet particulier »${who}`);
    for (const numerals of ['cistercian', 'arabic']) {
      const ov = SC.overlaps(SC.layout(v.ast, { numerals }));
      if (ov.length) problems.push(`${ov.length} chevauchement(s) en ${numerals}${who}`);
    }
    const svg = SC.renderSVG(v.ast, {});
    if (!svg || svg.length < 200) problems.push(`dessin vide${who}`);
    const others = [...(owners.get(svg) || [])].filter((n) => n !== rec.name);
    if (others.length) problems.push(`même figure que « ${others.join(', ')} »${who}`);
    texts.push((v.label ? `— ${v.label}\n` : '') + readingOf(v.ast));
  }
  const m = rec.description.match(/uses? the ([A-Za-z' ]+?) stat block/i);
  if (m && !globalThis.SCEAU_STATBLOCKS[m[1].toLowerCase()]) problems.push(`fiche « ${m[1]} » absente de data/statblocks.js`);

  console.log(`${problems.length ? '✗' : '✓'} ${rec.name} (niveau ${rec.level})${versions.length > 1 ? ` — ${versions.length} versions` : ''}`);
  for (const p of problems) console.log(`     problème : ${p}`);
  if (showRead) console.log(texts.join('\n').split('\n').map((l) => '       | ' + l).join('\n'));
  if (problems.length) failed++;
}
console.log(`\nSorts de test : ${TESTS.length - failed}/${TESTS.length} sans problème (${ALL.length} sorts publiés au total)`);
process.exitCode = failed ? 1 : 0;

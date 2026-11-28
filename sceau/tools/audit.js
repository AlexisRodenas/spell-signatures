// Audit du langage sur tous les sorts et toutes leurs versions :
//  - chevauchements de glyphes (doit être 0)
//  - plus petit glyphe affiché (lisibilité)
//  - figures identiques pour deux sorts différents (ambiguïté)
//  - sorts encodés par repli (effet particulier)
// Usage : node tools/audit.js [--verbose]
const SC = require('./load')();
const S = globalThis.SCEAU_SPELLS;
const verbose = process.argv.includes('--verbose');
let overlapFigs = 0, minH = Infinity, minWho = '', nVersions = 0, multi = 0;
const fallback = [];
const sigs = new Map();
for (const r of S) {
  const { versions } = SC.encodeAll(r);
  nVersions += versions.length;
  if (versions.length > 1) multi++;
  for (const v of versions) {
    const who = r.name + (v.label ? ' [' + v.label + ']' : '');
    for (const mode of ['cistercian', 'arabic']) {
      const scene = SC.layout(v.ast, { numerals: mode });
      const ov = SC.overlaps(scene);
      if (ov.length) { overlapFigs++; if (verbose) console.log('CHEVAUCHEMENT', mode, who, ov.slice(0, 3).map(([a, b]) => `${a.ref}:${a.id || a.n} / ${b.ref}:${b.id || b.n}`).join(' | ')); }
      for (const t of scene.tokens) if (t.h < minH) { minH = t.h; minWho = `${who} (${t.ref})`; }
    }
    const sig = SC.prog.signature(v.ast);
    if (!sigs.has(sig)) sigs.set(sig, []);
    sigs.get(sig).push({ spell: r.name, who });
    if (v.ast.program.t === "effect" && v.ast.program.verb === "other") fallback.push(who);
  }
}
// une ambiguïté = même figure pour deux SORTS différents
const coll = [...sigs.values()].filter((v) => new Set(v.map((x) => x.spell)).size > 1);
const same = [...sigs.values()].filter((v) => v.length > 1 && new Set(v.map((x) => x.spell)).size === 1);
console.log(`Sorts : ${S.length} — figures (versions comprises) : ${nVersions} — sorts à plusieurs versions : ${multi}`);
console.log(`Figures avec chevauchement : ${overlapFigs}`);
console.log(`Plus petit glyphe : ${minH.toFixed(1)} px sur 1000 (${minWho})`);
console.log(`Figures partagées par des sorts différents : ${coll.length} groupes`);
for (const g of coll) console.log('   = ' + g.map((x) => x.who).join(' / '));
console.log(`Versions identiques d'un même sort : ${same.length}${verbose && same.length ? '\n   ' + same.map((g) => g.map((x) => x.who).join(' / ')).join('\n   ') : ''}`);
console.log(`Versions en « effet particulier » seul : ${fallback.length}${verbose ? ' : ' + fallback.join(', ') : ''}`);
// répartition de la taille des plus petits glyphes par figure
{
  const mins = [];
  for (const r of S) for (const v of SC.encodeAll(r).versions) {
    const sc = SC.layout(v.ast);
    mins.push({ h: Math.min(...sc.tokens.map((t) => t.h)), who: r.name + (v.label ? ' [' + v.label + ']' : '') });
  }
  mins.sort((a, b) => a.h - b.h);
  const q = (f) => mins[Math.floor(f * (mins.length - 1))].h.toFixed(1);
  console.log(`Plus petit glyphe par figure — médiane ${q(0.5)} px, 10 % des figures sous ${q(0.1)} px`);
  if (verbose) console.log('   les plus denses : ' + mins.slice(0, 8).map((m) => `${m.who} (${m.h.toFixed(1)})`).join(', '));
}

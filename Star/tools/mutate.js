// Ambiguïté : on change UN détail du texte d'un sort (un dé, un type de dégâts,
// la caractéristique du jet, une distance, un état) ; si la figure ne change pas,
// ce détail n'est pas dessiné (deux sorts différents auraient la même figure).
// Usage : node tools/mutate.js [--list] [--only=dé,distance]
const SC = require('./load')();
const args = process.argv.slice(2);
const list = args.includes('--list');
const only = (args.find((a) => a.startsWith('--only=')) || '').slice(7).split(',').filter(Boolean);
const ABIL = ['Strength', 'Dexterity', 'Constitution', 'Intelligence', 'Wisdom', 'Charisma'];
const EN = ['acid', 'cold', 'fire', 'force', 'lightning', 'necrotic', 'poison', 'psychic', 'radiant', 'thunder', 'bludgeoning', 'piercing', 'slashing'];
const CO = ['blinded', 'charmed', 'deafened', 'frightened', 'paralyzed', 'poisoned', 'prone', 'restrained', 'stunned'];
const MUT = [
  ['dé', /\b(\d+)d(\d+)\b/g, (m) => `${+m[1] + 1}d${m[2]}`],
  ['dégâts', new RegExp(`\\b(${EN.join('|')})( damage)`, 'g'), (m) => `${EN[(EN.indexOf(m[1]) + 3) % EN.length]}${m[2]}`],
  ['jet', new RegExp(`\\b(${ABIL.join('|')})( saving throw)`, 'g'), (m) => `${ABIL[(ABIL.indexOf(m[1]) + 2) % 6]}${m[2]}`],
  ['distance', /\b(\d+) feet\b/g, (m) => `${+m[1] + 5} feet`],
  ['état', new RegExp(`\\b(${CO.join('|')})\\b`, 'g'), (m) => CO[(CO.indexOf(m[1]) + 4) % CO.length]],
];
const fig = (r) => SC.encodeAll(r).versions.map((v) => SC.renderSVG(v.ast, {})).join('|');
const stat = {};
const blind = [];
for (const rec of globalThis.SCEAU_SPELLS) {
  const full = rec.description || '';
  const hi = full.search(/At Higher Levels/i);
  const body0 = hi >= 0 ? full.slice(0, hi) : full;
  // la montée des sorts mineurs (5e, 11e, 17e niveau) n'est pas dessinée : on n'y touche pas
  const skip = [...body0.matchAll(/[^.\n]*(?:when you reach|certain levels|(?:5th|11th|17th) level)[^.\n]*\.?/gi)].map((m) => [m.index, m.index + m[0].length]);
  const body = body0;
  const inSkip = (i) => skip.some(([a, b]) => i >= a && i < b);
  const ref = fig(rec);
  for (const [what, re, f] of MUT) {
    if (only.length && !only.includes(what)) continue;
    // chaque occurrence distincte, une à la fois (les 3 premières)
    const ms = [...body.matchAll(re)].filter((m) => !inSkip(m.index)).slice(0, 3);
    for (const m of ms) {
      const desc = body.slice(0, m.index) + f(m) + body.slice(m.index + m[0].length) + (hi >= 0 ? full.slice(hi) : '');
      const r2 = Object.assign({}, rec, { description: desc });
      if (what === 'jet' && rec.save && rec.save.toLowerCase() === m[1].slice(0, 3).toLowerCase()) r2.save = f(m).slice(0, 3).toUpperCase();
      const s = (stat[what] = stat[what] || { ok: 0, n: 0 });
      s.n++;
      if (fig(r2) !== ref) s.ok++;
      else blind.push({ what, name: rec.name, from: m[0], ctx: body.slice(Math.max(0, m.index - 50), m.index + m[0].length + 30).replace(/\s+/g, ' ') });
    }
  }
}
let ok = 0, n = 0;
for (const [k, s] of Object.entries(stat)) { ok += s.ok; n += s.n; console.log(`  ${k.padEnd(9)} ${s.ok}/${s.n} vus`); }
console.log(`Détails vus par la figure : ${ok}/${n} — pas vus : ${n - ok} (${new Set(blind.map((b) => b.name)).size} sorts)`);
if (list) for (const b of blind) console.log(`   ${b.what.padEnd(9)} ${b.name} : « …${b.ctx}… »`);
